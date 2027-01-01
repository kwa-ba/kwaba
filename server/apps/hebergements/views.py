import unicodedata
import uuid
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Count, Min, Q
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly, IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle

from .alertes import signaler_liberation
from .archivage import ArchivageImpossible, archiver
from .deposit import settings as deposit_settings
from . import collections, delegation, stock, tarifs_periode
from .disponibilites import a_des_reservations, periodes_indisponibles, verrouiller, verrouiller_types
from .models import BlocageModel, BrouillonAnnonceModel, HebergementModel, HebergementPhotoModel, TypeLogementModel
from .occupations import reservations
from shared.activity import api as activity
from shared.securite import fraude
from shared.securite.permissions import sees_unpublished_listings
from shared.media.photos import InvalidPhoto, normalize_photo

from . import types_logement
from .serializers import (
    BlocageSerializer, HebergementSerializer, HebergementCreateSerializer, RechercheSerializer, TypeLogementSerializer,
)
from apps.contrats import api as contrats
from apps.paiements import api as paiements
from apps.favoris import api as favoris
from apps.users import api as users
from apps.verifications import api as verifications
from config.site import module_actif
from shared.language.api import t

MAX_FENETRE_JOURS = 548  # 18 months of calendar per request
MAX_NUITS = 90  # same limit as a booking
MAX_RESULTATS = 200
# Search with dates: listings whose availability is computed before sorting (available ones first)
MAX_CANDIDATS = 600
# Unit types of one establishment (a hotel's room types)
MAX_TYPES = 30


def _tracer_equipe(request, hebergement, quoi: str) -> None:
    """A team member acted on the host's listing (ADR-051): kept in the activity journal."""
    if delegation.par_equipe(request.user, hebergement):
        activity.record('annonce_modifiee_par_equipe', request, actor=request.user, annonce_id=str(hebergement.id),
                        annonce=hebergement.name, hote_id=str(hebergement.host_id), quoi=quoi)


def _context(request, proprietaire=False):
    """Adds the signed-in user's favourite ids to compute is_favorite.

    `proprietaire`: the host also sees the reason of a verification refusal.
    """
    contexte = {'request': request, 'proprietaire': proprietaire}
    if request.user and request.user.is_authenticated:
        contexte['favorite_ids'] = favoris.ids_favoris(request.user.id)
    return contexte



def _photos_ajoutees(hebergement, avant: dict, changes: set) -> list | None:
    """The photos added to a verified listing, when nothing else the agent checked moved: the address, the city
    and every photo the agent saw are still there (reordering them, changing the cover is fine). None otherwise."""
    if changes - {'images', 'image_url'}:
        return None
    vues = [u for u in avant['images'] or [] if u not in (avant['photos_a_controler'] or [])]
    images = hebergement.images or []
    if not set(vues) <= set(images):
        return None  # a photo the agent saw was removed or replaced: what they checked changed
    return [u for u in images if u not in vues]


def _remettre_en_verification(hebergement, avant: dict) -> bool:
    """After a change by the host: a refused listing goes back into verification, and a verified listing too
    if what the agent checked (address, city, photos) changed. Returns True if it is put back.

    Photos only added to a verified listing do not take it offline: an agent checks them afterwards."""
    if hebergement.statut_verification == 'en_attente':
        return False
    # First position of an older listing: nothing the agent saw has moved
    premiere_position = avant['latitude'] is None
    changes = {champ for champ in hebergement.CHAMPS_VERIFIES if avant[champ] != getattr(hebergement, champ)
               and not (premiere_position and champ in ('latitude', 'longitude'))}
    if hebergement.statut_verification == 'verifiee':
        if not changes:
            return False
        ajoutees = _photos_ajoutees(hebergement, avant, changes)
        if ajoutees is not None:
            nouvelles = [u for u in ajoutees if u not in (avant['photos_a_controler'] or [])]
            hebergement.photos_a_controler = ajoutees or None
            hebergement.save(update_fields=['photos_a_controler', 'updated_at'])
            if nouvelles:
                verifications.photos_a_controler(hebergement.id, len(nouvelles))
            return False
    deja_verifiee = hebergement.statut_verification == 'verifiee'
    # The new visit checks every photo
    hebergement.statut_verification, hebergement.motif_refus, hebergement.photos_a_controler = 'en_attente', '', None
    hebergement.save(update_fields=['statut_verification', 'motif_refus', 'photos_a_controler', 'updated_at'])
    verifications.visite_a_planifier(hebergement.id, modification=deja_verifiee)
    return True


def _signaler_coordonnees(request, serializer, objet_id) -> None:
    """Contact details refused in a listing: attempt reported to the back-office (Anti-fraud)."""
    trouvailles = getattr(serializer, 'trouvailles', None)
    if trouvailles:
        fraude.signaler(request.user.id, 'annonce', objet_id, trouvailles)

def _supprimer_brouillon(request) -> None:
    """The listing was created from this draft (`brouillon`): the draft is no longer needed."""
    try:
        brouillon_id = uuid.UUID(str(request.data.get('brouillon')))
    except ValueError:
        return
    BrouillonAnnonceModel.objects.filter(pk=brouillon_id, host_id=request.user.pk).delete()


class HebergementListView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request):
        recherche = RechercheSerializer.depuis(request.query_params)
        if not recherche.is_valid():
            return Response(recherche.errors, status=status.HTTP_400_BAD_REQUEST)
        filtres = recherche.validated_data

        qs = collections.restrict(HebergementModel.objects.publiees(), request.query_params)

        city = request.query_params.get('city')
        if city:
            qs = qs.filter(Q(city__icontains=city) | Q(location__icontains=city))

        type_ = request.query_params.get('type')
        if type_:
            qs = qs.filter(type=HebergementModel.ANCIENS_TYPES.get(type_, type_))

        espace = request.query_params.get('espace')
        if espace:
            qs = qs.filter(espace=espace)

        if 'price_min' in filtres:
            qs = qs.filter(price_per_night__gte=filtres['price_min'])
        if 'price_max' in filtres:
            qs = qs.filter(price_per_night__lte=filtres['price_max'])

        guests = request.query_params.get('guests')
        if guests and guests.isdigit():
            qs = qs.filter(max_guests__gte=int(guests))
        if request.query_params.get('petit_dejeuner') == 'inclus':
            qs = qs.filter(petit_dejeuner='inclus')
        # Requested amenities (?equipements=piscine,wifi): the listing must have all of them
        equipements = [e.strip() for e in request.query_params.get('equipements', '').split(',') if e.strip()]
        for equipement in equipements[:10]:
            qs = qs.filter(amenities__contains=[equipement])

        search = request.query_params.get('q')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(city__icontains=search) | Q(location__icontains=search))

        sort = request.query_params.get('sort')
        if sort == 'prix_asc':
            qs = qs.order_by('price_per_night')
        elif sort == 'prix_desc':
            qs = qs.order_by('-price_per_night')
        elif sort == 'note':
            qs = qs.order_by('-rating')
        else:
            # Hosts who signed up first come first: promise made to the hosts registered before the opening
            qs = qs.order_by('created_at')

        # At most MAX_RESULTATS listings per request: the list is not paginated, a request must not be able to
        # load (and serialise) the whole database
        limit = request.query_params.get('limit')
        limite = min(int(limit), MAX_RESULTATS) if limit and limit.isdigit() else MAX_RESULTATS

        # With dates, a full listing stays in the results (badge "full on these dates", next available date), after
        # the available ones; ?disponibles=1 keeps only the available ones
        check_in, check_out = filtres.get('check_in'), filtres.get('check_out')
        disponibilites = {}
        if check_in and check_out:
            candidats = list(qs[:MAX_CANDIDATS])
            disponibilites = stock.disponibilites_etablissements([h.id for h in candidats], check_in, check_out)
            libre = lambda h: disponibilites.get(h.id, {}).get('disponible', False)  # noqa: E731
            if filtres.get('disponibles'):
                candidats = [h for h in candidats if libre(h)]
            candidats.sort(key=lambda h: not libre(h))  # stable: the chosen sort is kept within each group
            resultats = candidats[:limite]
        else:
            resultats = qs[:limite]

        donnees = HebergementSerializer(resultats, many=True, context=_context(request)).data
        for ligne in donnees:
            ligne['disponibilite'] = disponibilites.get(uuid.UUID(ligne['id'])) if disponibilites else None
        return Response({'results': donnees, 'count': len(donnees)})

    def post(self, request):
        if not users.peut_gerer_annonces(request.user):
            return Response(
                {'detail': t('hebergements.hosts_only_publish')},
                status=status.HTTP_403_FORBIDDEN,
            )

        # With the wizard, a listing is sent through its checks (brouillons.BrouillonSoumissionView): not around them
        if module_actif('assistant_hote') and request.user.role != 'admin':
            return Response(
                {'detail': t('hebergements.use_the_wizard'), 'code': 'assistant_requis'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if contrats.preinscription_requise(request.user):
            return Response(
                {'detail': t('hebergements.accept_preregistration_first'), 'code': 'preinscription_requise'},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            verifications.verifier_limite_annonces(request.user)
        except verifications.VerificationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        serializer = HebergementCreateSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            _signaler_coordonnees(request, serializer, 'nouvelle')
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        hebergement = serializer.save(host_id=request.user.pk)  # its default unit type: signals.type_par_defaut
        # Visible to travellers only after an agent's visit (offered once the host's identity is verified)
        verifications.visite_a_planifier(hebergement.id)
        _supprimer_brouillon(request)
        return Response(
            HebergementSerializer(hebergement, context=_context(request, proprietaire=True)).data,
            status=status.HTTP_201_CREATED,
        )


class MyHebergementsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = HebergementModel.objects.filter(host_id=request.user.pk)
        serializer = HebergementSerializer(qs, many=True, context=_context(request, proprietaire=True))
        return Response({'results': serializer.data, 'count': len(serializer.data)})


class CityListView(APIView):
    """Popular destinations: cities with their number of available listings."""
    permission_classes = [AllowAny]

    def get(self, request):
        rows = (
            HebergementModel.objects.publiees()
            .values('city')
            .annotate(count=Count('id'), min_price=Min('price_per_night'))
            .order_by('-count', 'city')[:8]
        )
        results = []
        for row in rows:
            cover = (
                HebergementModel.objects.publiees().filter(city=row['city'])
                .exclude(image_url='')
                .order_by('-rating')
                .values_list('image_url', flat=True)
                .first()
            )
            results.append({**row, 'image_url': cover or ''})
        return Response({'results': results})


def _sans_accents(texte):
    """"Lomé" → "lome": travellers often type without accents."""
    decompose = unicodedata.normalize('NFKD', texte.casefold())
    return ''.join(c for c in decompose if not unicodedata.combining(c)).strip()


class SuggestionsView(APIView):
    """Autocompletion of the search bar: cities then listings whose name matches.

    Published cities are few: they are compared in Python, ignoring accents and case
    ("lome" finds "Lomé"), those starting with the input first.
    """
    permission_classes = [AllowAny]
    MAX_VILLES = 5
    MAX_LOGEMENTS = 4

    def get(self, request):
        saisie = request.query_params.get('q', '')[:100]
        cle = _sans_accents(saisie)
        if not cle:
            return Response({'villes': [], 'logements': []})

        publiees = HebergementModel.objects.publiees()
        villes = []
        for ligne in publiees.values('city').annotate(count=Count('id')):
            nom = _sans_accents(ligne['city'])
            if cle in nom:
                villes.append((not nom.startswith(cle), -ligne['count'], ligne['city'], ligne['count']))
        villes.sort()

        logements = (
            publiees.filter(name__icontains=saisie.strip())
            .order_by('-rating', 'name')
            .values('id', 'name', 'city', 'image_url')[:self.MAX_LOGEMENTS]
        )
        return Response({
            'villes': [{'city': ville, 'count': nombre} for _, _, ville, nombre in villes[:self.MAX_VILLES]],
            'logements': list(logements),
        })


class HebergementDetailView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def _get_object(self, pk):
        try:
            return HebergementModel.objects.get(pk=pk)
        except HebergementModel.DoesNotExist:
            return None

    def get(self, request, pk):
        obj = self._get_object(pk)
        proprietaire = obj is not None and delegation.peut_agir(request.user, obj, delegation.ANNONCES)
        # Listing not verified yet (or hidden): visible only to its host and the agents
        if not obj or not (obj.est_publiee or proprietaire or sees_unpublished_listings(request)):
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        # The page shows the unit types (a hotel's rooms) to choose from
        contexte = {**_context(request, proprietaire=proprietaire), 'avec_types': True}
        return Response(HebergementSerializer(obj, context=contexte).data)

    def patch(self, request, pk):
        obj = self._get_object(pk)
        if not obj:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        if not delegation.peut_agir(request.user, obj, delegation.ANNONCES):
            return Response({'detail': t('hebergements.not_allowed')}, status=status.HTTP_403_FORBIDDEN)

        serializer = HebergementCreateSerializer(obj, data=request.data, partial=True)
        if not serializer.is_valid():
            _signaler_coordonnees(request, serializer, obj.pk)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        avant = {champ: getattr(obj, champ) for champ in (*HebergementModel.CHAMPS_VERIFIES, 'photos_a_controler')}
        serializer.save()
        if obj.position_relevee_le and (avant['latitude'], avant['longitude']) != (obj.latitude, obj.longitude):
            # The host moved the point an agent had measured: it is the host's point again (and visited again)
            obj.position_relevee_le = None
            obj.save(update_fields=['position_relevee_le'])
        _remettre_en_verification(obj, avant)
        _tracer_equipe(request, obj, 'annonce')
        return Response(HebergementSerializer(obj, context=_context(request, proprietaire=True)).data)

    def delete(self, request, pk):
        obj = self._get_object(pk)
        if not obj:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        if obj.host_id != request.user.id:
            return Response({'detail': t('hebergements.not_allowed')}, status=status.HTTP_403_FORBIDDEN)
        try:
            archiver(obj)
        except ArchivageImpossible as e:
            return Response({'detail': str(e)}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PhotoUploadView(APIView):
    """POST multipart ("file" field): saves a normalised photo and returns its public URL."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'hebergement_photo_upload'

    def post(self, request):
        if not (users.peut_gerer_annonces(request.user)
                or delegation.agit_pour_un_hote(request.user, delegation.ANNONCES)):
            return Response({'detail': t('hebergements.hosts_only_photos')}, status=status.HTTP_403_FORBIDDEN)

        uploaded = request.FILES.get('file')
        if not uploaded:
            return Response({'file': [t('hebergements.no_file')]}, status=status.HTTP_400_BAD_REQUEST)

        try:
            content, width, height = normalize_photo(uploaded)
        except InvalidPhoto as e:
            return Response({'file': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        photo = HebergementPhotoModel(owner_id=request.user.pk, width=width, height=height)
        photo.image.save('photo.jpg', content, save=False)
        photo.save()
        return Response(_photo_json(request, photo), status=status.HTTP_201_CREATED)


class PhotoDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        photo = HebergementPhotoModel.objects.filter(pk=pk, owner_id=request.user.pk).first()
        if not photo:
            return Response({'detail': t('hebergements.photo_not_found')}, status=status.HTTP_404_NOT_FOUND)
        photo.image.delete(save=False)
        photo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def _photo_json(request, photo):
    return {
        'id': str(photo.id),
        'url': request.build_absolute_uri(photo.image.url),
        'width': photo.width,
        'height': photo.height,
    }


def _uuid(valeur):
    try:
        return uuid.UUID(str(valeur))
    except ValueError:
        return None


def _entier(valeur):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return None


def _parse_date(value, defaut):
    if not value:
        return defaut
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _annonce_consultable(request, pk):
    """The listing, if this visitor can see it: not published yet (in verification, hidden), only its host and the team."""
    hebergement = (HebergementModel.objects.filter(pk=pk)
                   .only('id', 'host_id', 'type', 'deposit_option', 'deposit_rate', 'guarantee_fee').first())
    utilisateur = request.user
    est_hote = hebergement is not None and (delegation.peut_agir(utilisateur, hebergement, delegation.FERMETURES)
                                            or delegation.peut_agir(utilisateur, hebergement, delegation.ANNONCES))
    if not hebergement or not (est_hote or sees_unpublished_listings(request) or HebergementModel.objects.publiees().filter(pk=pk).exists()):
        return None
    return hebergement


class DevisView(APIView):
    """GET ?nuits=&type_logement=&nb_unites=: amounts of a stay with the rates of this host and this visitor. The site shows
    them as they are and sends the total back with the booking, which computes it again."""
    permission_classes = [AllowAny]

    def get(self, request, pk):
        hebergement = _annonce_consultable(request, pk)
        if not hebergement:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        nuits, nb_unites = _entier(request.query_params.get('nuits')), _entier(request.query_params.get('nb_unites', 1))
        if nuits is None or not 1 <= nuits <= MAX_NUITS:
            return Response({'detail': t('hebergements.nights_invalid', max=MAX_NUITS)}, status=status.HTTP_400_BAD_REQUEST)
        type_id = request.query_params.get('type_logement')
        type_logement = TypeLogementModel.objects.filter(
            pk=_uuid(type_id) if type_id else types_logement.type_par_defaut_id(hebergement.id),
            hebergement_id=hebergement.id, actif=True).first()
        if type_logement is None:
            return Response({'detail': t('hebergements.unit_type_unknown')}, status=status.HTTP_400_BAD_REQUEST)
        if nb_unites is None or not 1 <= nb_unites <= type_logement.quantite:
            return Response({'detail': t('hebergements.units_invalid')}, status=status.HTTP_400_BAD_REQUEST)
        # ?debut=: arrival day, for the prices by period and the minimum stay (ADR-051, lot 2). Without it (older
        # clients), the type's own price: the booking computes the real one again.
        prix_par_nuit, sejour_min, trop_court = type_logement.prix_nuit, 1, False
        if request.query_params.get('debut'):
            debut = _parse_date(request.query_params['debut'], None)
            if debut is None:
                return Response({'detail': t('hebergements.period_invalid')}, status=status.HTTP_400_BAD_REQUEST)
            prix = tarifs_periode.prix_sejour(type_logement, debut, debut + timedelta(days=nuits))
            prix_par_nuit, sejour_min, trop_court = prix.prix_moyen, prix.sejour_min, prix.trop_court
        caution = deposit_settings(hebergement)
        montants = paiements.devis_sejour(prix_par_nuit, hebergement.host_id, nuits, voyageur=request.user,
                                          nb_unites=nb_unites, type_annonce=hebergement.type, deposit_settings=caution,
                                          frais_menage_hote=hebergement.frais_menage)
        prevue = paiements.stay_deposit(caution, montants.prix_nuits, nuits, hebergement.host_id)
        return Response({'prix_nuits': montants.prix_nuits, 'frais_service': montants.frais_service,
                         'frais_menage': montants.frais_menage, 'deposit': montants.deposit,
                         'guarantee_fee': montants.guarantee_fee, 'guarantee_cover': prevue.guarantee_cover,
                         # Handed to the host on arrival: shown before the payment, never in the total (ADR-096)
                         'direct_deposit': prevue.direct_deposit,
                         'total': montants.total, 'sejour_min': sejour_min, 'sejour_trop_court': trop_court,
                         'frais_inclus': hebergement.host_id in paiements.hotes_prix_tout_compris([hebergement.host_id])})


class DisponibiliteView(APIView):
    """GET ?debut=&fin=: unavailable periods. The listing's host receives the details (bookings, blocks)."""
    permission_classes = [AllowAny]

    def get(self, request, pk):
        hebergement = _annonce_consultable(request, pk)
        if not hebergement:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        est_hote = delegation.peut_agir(request.user, hebergement, delegation.FERMETURES)

        today = timezone.localdate()
        debut = _parse_date(request.query_params.get('debut'), today)
        fin = _parse_date(request.query_params.get('fin'), today + timedelta(days=365))
        if not debut or not fin or fin <= debut:
            return Response({'detail': t('hebergements.period_invalid')}, status=status.HTTP_400_BAD_REQUEST)
        if (fin - debut).days > MAX_FENETRE_JOURS:
            return Response({'detail': t('hebergements.period_max_days', days=MAX_FENETRE_JOURS)}, status=status.HTTP_400_BAD_REQUEST)

        # ?type_logement=: the full nights of that unit type (otherwise: nights when no type has a unit left)
        type_logement = None
        if request.query_params.get('type_logement'):
            type_logement = TypeLogementModel.objects.filter(
                pk=_uuid(request.query_params['type_logement']), hebergement_id=hebergement.id, actif=True).first()
            if type_logement is None:
                return Response({'detail': t('hebergements.unit_type_unknown')}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'debut': debut,
            'fin': fin,
            'periodes': periodes_indisponibles(hebergement.id, debut, fin, detail=est_hote, type_logement=type_logement),
        })


class BlocageCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        hebergement = HebergementModel.objects.filter(pk=pk).first()
        if not hebergement:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        if not delegation.peut_agir(request.user, hebergement, delegation.FERMETURES):
            return Response({'detail': t('hebergements.not_allowed')}, status=status.HTTP_403_FORBIDDEN)

        serializer = BlocageSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        debut, fin = serializer.validated_data['debut'], serializer.validated_data['fin']
        # Without a unit type, the whole establishment is closed; with one, only that type
        type_logement = serializer.validated_data.get('type_logement')
        if type_logement is not None and type_logement.hebergement_id != hebergement.id:
            return Response({'type_logement': [t('hebergements.type_not_in_listing')]}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # Unit types first, then the establishment: the same order as a booking (its type, then the insert that
            # reads the establishment), so the two never deadlock. A simultaneous booking cannot take these nights.
            verrouiller_types(hebergement.types.values_list('pk', flat=True))
            verrouiller(hebergement.id)
            quantite = serializer.validated_data.get('quantite')
            if quantite:
                # Some rooms only (sold elsewhere): possible next to bookings, within the rooms still free every night
                libres = stock.Occupation([type_logement], debut, fin).restantes(type_logement.id)
                if libres < quantite:
                    return Response({'quantite': [t('hebergements.units_left', count=libres)]},
                                    status=status.HTTP_409_CONFLICT)
                blocage = serializer.save(hebergement=hebergement)
                _tracer_equipe(request, hebergement, 'fermeture')
                return Response(BlocageSerializer(blocage).data, status=status.HTTP_201_CREATED)
            # Nights already booked are not closed: the host must first handle the booking
            if a_des_reservations(hebergement.id, debut, fin, type_logement=type_logement):
                return Response(
                    {'detail': t('hebergements.period_has_booking')},
                    status=status.HTTP_409_CONFLICT,
                )
            deja = BlocageModel.objects.filter(hebergement=hebergement, debut__lt=fin, fin__gt=debut)
            if type_logement is not None:
                deja = deja.filter(Q(type_logement=type_logement) | Q(type_logement__isnull=True))
            if deja.exists():
                return Response({'detail': t('hebergements.dates_partly_closed')}, status=status.HTTP_409_CONFLICT)
            blocage = serializer.save(hebergement=hebergement)
        _tracer_equipe(request, hebergement, 'fermeture')
        return Response(BlocageSerializer(blocage).data, status=status.HTTP_201_CREATED)


class BlocageDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        blocage = BlocageModel.objects.select_related('hebergement').filter(pk=pk).first()
        if not blocage or not delegation.peut_agir(request.user, blocage.hebergement, delegation.FERMETURES):
            return Response({'detail': t('hebergements.block_not_found')}, status=status.HTTP_404_NOT_FOUND)
        if blocage.source_externe_id:
            # It would come back at the next synchronisation: the booking is to be cancelled on the other platform
            return Response({'detail': t('hebergements.block_from_ical')}, status=status.HTTP_409_CONFLICT)
        blocage.delete()
        _tracer_equipe(request, blocage.hebergement, 'reouverture')
        signaler_liberation(blocage.hebergement_id, blocage.debut, blocage.fin)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _type_du_proprietaire(request, pk):
    """The unit type, if the person may change it: its host or a team member allowed to change listings."""
    type_logement = TypeLogementModel.objects.select_related('hebergement').filter(pk=pk).first()
    if type_logement and delegation.peut_agir(request.user, type_logement.hebergement, delegation.ANNONCES):
        return type_logement
    return None


class TypesLogementView(APIView):
    """GET: the unit types of one of my establishments (inactive ones included). POST: add one."""
    permission_classes = [IsAuthenticated]

    def _etablissement(self, request, pk, *actions):
        hebergement = HebergementModel.objects.filter(pk=pk).first()
        if hebergement and any(delegation.peut_agir(request.user, hebergement, a) for a in actions):
            return hebergement
        return None

    def get(self, request, pk):
        hebergement = self._etablissement(request, pk, delegation.ANNONCES, delegation.FERMETURES)
        if not hebergement:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        types = hebergement.types.all()
        return Response({'results': TypeLogementSerializer(types, many=True).data})

    def post(self, request, pk):
        hebergement = self._etablissement(request, pk, delegation.ANNONCES)
        if not hebergement:
            return Response({'detail': t('hebergements.not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = TypeLogementSerializer(data=request.data)
        if not serializer.is_valid():
            _signaler_coordonnees(request, serializer, hebergement.pk)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        if hebergement.types.count() >= MAX_TYPES:
            return Response({'detail': t('hebergements.max_types', count=MAX_TYPES)}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            type_logement = serializer.save(hebergement=hebergement)
            types_logement.recalculer_etablissement(hebergement)
            signaler_liberation(hebergement.id)
        _tracer_equipe(request, hebergement, 'type')
        return Response(TypeLogementSerializer(type_logement).data, status=status.HTTP_201_CREATED)


class TypeLogementDetailView(APIView):
    """PATCH: change a unit type (a lower quantity never overbooks a future night). DELETE: remove it, if it was
    never booked (otherwise deactivate it). An establishment always keeps an active type."""
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        type_logement = _type_du_proprietaire(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = TypeLogementSerializer(type_logement, data=request.data, partial=True)
        if not serializer.is_valid():
            _signaler_coordonnees(request, serializer, type_logement.hebergement_id)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        hebergement = type_logement.hebergement
        with transaction.atomic():
            # Same lock as a booking of this type: the units counted below cannot change meanwhile
            verrouiller_types([type_logement.pk])
            quantite = serializer.validated_data.get('quantite', type_logement.quantite)
            reservees = types_logement.unites_reservees_max(type_logement)
            if quantite < reservees:
                return Response({'quantite': [
                    t('hebergements.quantity_below_booked', count=reservees)]},
                    status=status.HTTP_409_CONFLICT)
            if serializer.validated_data.get('actif') is False and not hebergement.types.filter(actif=True).exclude(pk=pk).exists():
                return Response({'actif': [t('hebergements.keep_one_type')]},
                                status=status.HTTP_400_BAD_REQUEST)
            serializer.save()
            types_logement.recalculer_etablissement(hebergement)
            # More units, or a type offered again
            signaler_liberation(hebergement.id)
        _tracer_equipe(request, hebergement, 'type')
        return Response(TypeLogementSerializer(type_logement).data)

    def delete(self, request, pk):
        type_logement = _type_du_proprietaire(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        hebergement = type_logement.hebergement
        if not hebergement.types.filter(actif=True).exclude(pk=pk).exists():
            return Response({'detail': t('hebergements.keep_one_type')},
                            status=status.HTTP_400_BAD_REQUEST)
        if reservations().type_reserve(type_logement.pk):
            return Response({'detail': t('hebergements.type_has_bookings')}, status=status.HTTP_409_CONFLICT)
        with transaction.atomic():
            type_logement.delete()
        types_logement.recalculer_etablissement(hebergement)
        _tracer_equipe(request, hebergement, 'type')
        return Response(status=status.HTTP_204_NO_CONTENT)
