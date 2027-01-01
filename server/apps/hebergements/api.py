import uuid
from collections.abc import Iterable
from datetime import date, timedelta

from django.db.models import Count, Max, Q
from django.utils import timezone

from . import collections, disponibilites, suivis
from .collections import Collection as Collection
from .deposit import settings as deposit_settings
from . import occupations
from .occupations import FournisseurReservations as FournisseurReservations
from . import types_logement
from .models import BrouillonAnnonceModel, HebergementModel, TypeLogementModel
from .serializers import HebergementSerializer


def est_publiee(hebergement_id: uuid.UUID) -> bool:
    return HebergementModel.objects.publiees().filter(pk=hebergement_id).exists()


def existe(hebergement_id: uuid.UUID) -> bool:
    return HebergementModel.objects.filter(pk=hebergement_id).exists()


def cartes(hebergement_ids: Iterable[uuid.UUID], request=None, publiees_seulement: bool = True) -> dict[uuid.UUID, dict]:
    qs = HebergementModel.objects.publiees() if publiees_seulement else HebergementModel.tous.all()
    annonces = qs.filter(pk__in=list(hebergement_ids))
    donnees = HebergementSerializer(annonces, many=True, context={'request': request}).data
    return {uuid.UUID(carte['id']): carte for carte in donnees}


# Codes of the listing types (Kwa-Ba taxonomy)
TYPES = [code for code, _ in HebergementModel.TYPE_CHOICES]


def resumes(hebergement_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict]:
    ids = list(hebergement_ids)
    publiees = set(HebergementModel.objects.publiees().filter(pk__in=ids).values_list('pk', flat=True))
    return {h.id: {
        'id': h.id, 'name': h.name, 'host_id': h.host_id, 'city': h.city, 'location': h.location, 'type': h.type,
        'image_url': h.image_url, 'price_per_night': h.price_per_night, 'max_guests': h.max_guests, 'rating': h.rating,
        'review_count': h.review_count, 'publiee': h.id in publiees,
    } for h in HebergementModel.tous.filter(pk__in=ids)}


def est_disponible(hebergement_id: uuid.UUID, debut: date, fin: date) -> bool:
    return disponibilites.est_disponible(hebergement_id, debut, fin)


def rechercher(ville: str, voyageurs: int | None = None, prix_max_nuit: int | None = None, type_: str | None = None,
               limite: int = 20) -> list[dict]:
    qs = HebergementModel.objects.publiees().filter(Q(city__icontains=ville) | Q(location__icontains=ville))
    if voyageurs:
        qs = qs.filter(max_guests__gte=voyageurs)
    if prix_max_nuit:
        qs = qs.filter(price_per_night__lte=prix_max_nuit)
    if type_:
        qs = qs.filter(type=type_)
    return [{
        'id': h.id, 'name': h.name, 'type': h.type, 'city': h.city, 'location': h.location,
        'description': h.description, 'image_url': h.image_url, 'price_per_night': h.price_per_night,
        'rating': h.rating, 'review_count': h.review_count, 'max_guests': h.max_guests, 'amenities': h.amenities,
        'frais_menage': h.frais_menage,
    } for h in qs.order_by('-rating', 'price_per_night')[:limite]]


def ids_par_nom(texte: str) -> set[uuid.UUID]:
    return set(HebergementModel.tous.filter(name__icontains=texte).values_list('pk', flat=True))


def mettre_a_jour_note(hebergement_id: uuid.UUID, note: float, nombre_avis: int) -> None:
    HebergementModel.tous.filter(pk=hebergement_id).update(rating=round(note, 2), review_count=nombre_avis)


def _fiche(h: HebergementModel) -> dict:
    return {
        'id': h.id, 'name': h.name, 'type': h.type, 'type_libelle': h.get_type_display(), 'city': h.city,
        'location': h.location, 'description': h.description, 'price_per_night': h.price_per_night,
        'max_guests': h.max_guests, 'amenities': h.amenities, 'image_url': h.image_url, 'images': h.images,
        'legendes_photos': h.legendes_photos or {},
        'created_at': h.created_at, 'host_id': h.host_id, 'statut_verification': h.statut_verification,
        'politique_annulation': h.politique_annulation, 'arrivee_a_partir': h.arrivee_a_partir,
        'depart_avant': h.depart_avant, 'point_repere': h.point_repere,
        'petit_dejeuner': h.petit_dejeuner, 'petit_dejeuner_prix': h.petit_dejeuner_prix,
        'deposit': deposit_settings(h), 'frais_menage': h.frais_menage,
    }


def fiche(hebergement_id: uuid.UUID, archivees: bool = False) -> dict | None:
    """`archivees`: also an archived listing (history of a booking)."""
    qs = HebergementModel.tous if archivees else HebergementModel.objects
    h = qs.filter(pk=hebergement_id).first()
    return _fiche(h) if h else None


def annonces_en_attente(hote_ids: Iterable[uuid.UUID], ville: str = '') -> list[dict]:
    qs = HebergementModel.objects.filter(statut_verification='en_attente', host_id__in=list(hote_ids))
    if ville:
        qs = qs.filter(city__icontains=ville)
    # With the exact position: the agent goes there
    return [{**_fiche(h), 'latitude': h.latitude, 'longitude': h.longitude} for h in qs.order_by('created_at')]


def villes_des_annonces() -> list[dict]:
    """Cities as hosts typed them on their listings (free text), with how many wait for their visit: what field agents
    may cover. Archived listings aside."""
    groupes = (HebergementModel.objects.values('city')
               .annotate(total=Count('id'), en_attente=Count('id', filter=Q(statut_verification='en_attente')))
               .order_by('city'))
    return [{'ville': g['city'].strip(), 'total': g['total'], 'en_attente': g['en_attente']}
            for g in groupes if g['city'].strip()]


def points_repere(hebergement_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, str]:
    """Landmarks of these listings, for the travellers whose booking is paid."""
    return dict(HebergementModel.tous.filter(pk__in=list(hebergement_ids)).values_list('pk', 'point_repere'))


def nb_annonces_non_verifiees(hote_id: uuid.UUID) -> int:
    return HebergementModel.objects.filter(host_id=hote_id).exclude(statut_verification='verifiee').count()


def nb_annonces_par_hote(hote_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
    return dict(HebergementModel.objects.filter(host_id__in=list(hote_ids)).values('host_id')
                .annotate(n=Count('id')).values_list('host_id', 'n'))


def verrouiller_fiche(hebergement_id: uuid.UUID) -> dict | None:
    h = HebergementModel.objects.select_for_update().filter(pk=hebergement_id).first()
    return _fiche(h) if h else None


def enregistrer_verification(hebergement_id: uuid.UUID, verifiee: bool, motif: str = '') -> None:
    maintenant = timezone.now()
    if verifiee:
        # The visit has seen every photo: nothing is left to check from a distance
        HebergementModel.objects.filter(pk=hebergement_id).update(
            statut_verification='verifiee', verifiee_le=maintenant, motif_refus='', photos_a_controler=None,
            updated_at=maintenant)
    else:
        HebergementModel.objects.filter(pk=hebergement_id).update(
            statut_verification='refusee', motif_refus=motif, updated_at=maintenant)


def enregistrer_suivi(suivi) -> None:
    """`suivi(listing_id)` is called after each save of a listing, once committed (ADR-060)."""
    suivis.enregistrer(suivi)


def register_collection(name: str, collection: Collection) -> None:
    """A collection of the listing search (?collection=<name>, ADR-049)."""
    collections.register(name, collection)


def enregistrer_delegation(verificateur) -> None:
    """The establishment space registers who may act on a host's listings besides the host (ADR-051)."""
    from . import delegation

    delegation.enregistrer(verificateur)


def enregistrer_reservations(fournisseur: FournisseurReservations) -> None:
    occupations.enregistrer(fournisseur)


def ids_annonces_de(hote_id) -> set[uuid.UUID]:
    """The host's listings, archived ones included (their bookings stay in the history)."""
    return set(HebergementModel.tous.filter(host_id=hote_id).values_list('pk', flat=True))


def annonces_etablissement(hote_id) -> list[dict]:
    """The host's listings that make an establishment (hotel rooms, residences, hostels), archived ones apart, with
    their active unit types: the establishment space is built on them (apps.etablissements, ADR-051)."""
    annonces = list(HebergementModel.tous.filter(host_id=hote_id, archivee_le__isnull=True,
                                                 type__in=HebergementModel.ETABLISSEMENTS)
                    .prefetch_related('types').order_by('name'))
    publiees = set(HebergementModel.objects.publiees().filter(pk__in=[h.pk for h in annonces])
                   .values_list('pk', flat=True))
    return [{'id': h.id, 'name': h.name, 'type': h.type, 'city': h.city, 'publiee': h.id in publiees,
             'types': [_fiche_type(t) for t in h.types.all() if t.actif]} for h in annonces]


def unites_libres(hebergement_ids: Iterable[uuid.UUID], nuit: date) -> list[dict]:
    """For each active unit type of these listings: its quantity and the units still bookable that night (paid or
    waiting bookings and closures counted)."""
    from .stock import Occupation

    types = list(TypeLogementModel.objects.filter(hebergement_id__in=list(hebergement_ids), actif=True)
                 .order_by('hebergement_id', 'ordre', 'prix_nuit'))
    occupation = Occupation(types, nuit, nuit + timedelta(days=1))
    return [{**_fiche_type(t), 'libres': occupation.restantes_nuit(t.id, nuit)} for t in types]


def occupation_par_nuit(hebergement_ids: Iterable[uuid.UUID], debut: date, fin: date) -> list[dict]:
    """For each night of [debut, fin): the active units of these listings and how many are still bookable (one read
    of the stock for the whole period)."""
    from .stock import Occupation, nuits

    types = list(TypeLogementModel.objects.filter(hebergement_id__in=list(hebergement_ids), actif=True))
    occupation = Occupation(types, debut, fin)
    total = sum(t.quantite for t in types)
    return [{'nuit': nuit, 'unites': total, 'libres': sum(occupation.restantes_nuit(t.id, nuit) for t in types)}
            for nuit in nuits(debut, fin)]


def etat_ical(type_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict]:
    """Calendar synchronisation of these unit types (ADR-051, lot 4): export address made or not, external calendars,
    those in error, last reading."""
    lignes = (TypeLogementModel.objects.filter(pk__in=list(type_ids))
              .annotate(sources=Count('calendriers_externes'),
                        erreurs=Count('calendriers_externes', filter=Q(calendriers_externes__dernier_statut='erreur')),
                        derniere=Max('calendriers_externes__derniere_synchro'))
              .values('pk', 'ical_jeton', 'sources', 'erreurs', 'derniere'))
    return {ligne['pk']: {'export': bool(ligne['ical_jeton']), 'sources': ligne['sources'], 'erreurs': ligne['erreurs'],
                          'derniere_synchro': ligne['derniere']} for ligne in lignes}


def ids_hotes_avec_annonce() -> set[uuid.UUID]:
    return set(HebergementModel.tous.values_list('host_id', flat=True).distinct())


def ids_hotes_avec_annonce_validee() -> set[uuid.UUID]:
    return set(HebergementModel.tous.filter(statut_verification='verifiee').values_list('host_id', flat=True).distinct())


def annonces_verifiees_par_hote() -> dict[uuid.UUID, int]:
    """Number of verified listings (not hidden by the host, not archived) of each host."""
    return dict(HebergementModel.objects.filter(statut_verification='verifiee', is_available=True)
                .order_by().values_list('host_id').annotate(n=Count('pk')))


def ids_hotes_avec_brouillon() -> set[uuid.UUID]:
    return set(BrouillonAnnonceModel.objects.values_list('host_id', flat=True).distinct())


def hotes_des_annonces(hebergement_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
    return dict(HebergementModel.tous.filter(pk__in=list(hebergement_ids)).values_list('pk', 'host_id'))


def _fiche_type(t: TypeLogementModel) -> dict:
    return {'id': t.id, 'hebergement_id': t.hebergement_id, 'nom': t.nom, 'capacite': t.capacite,
            'prix_nuit': t.prix_nuit, 'quantite': t.quantite, 'actif': t.actif}


def fiche_type(type_logement_id) -> dict | None:
    t = TypeLogementModel.objects.filter(pk=type_logement_id).first()
    return _fiche_type(t) if t else None


def prix_sejour(type_logement_id, debut: date, fin: date) -> dict:
    """Price of one unit of the type over [debut, fin) with its prices by period (ADR-051, lot 2): `prix_moyen` is what
    the payments module receives as the price per night (it gives the sum of the nights back), `sejour_min` the minimum
    stay for this arrival day."""
    from . import tarifs_periode

    prix = tarifs_periode.prix_sejour(TypeLogementModel.objects.get(pk=type_logement_id), debut, fin)
    return {'prix_moyen': prix.prix_moyen, 'total': prix.total, 'sejour_min': prix.sejour_min,
            'trop_court': prix.trop_court}


def type_par_defaut(hebergement_id) -> dict:
    """The unit type booked when none is chosen (created if missing)."""
    return fiche_type(types_logement.type_par_defaut_id(hebergement_id))


def noms_types(type_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, str]:
    return dict(TypeLogementModel.objects.filter(pk__in=[i for i in type_ids if i]).values_list('pk', 'nom'))


def verrouiller_types(type_ids) -> None:
    disponibilites.verrouiller_types(type_ids)


def verrouiller(hebergement_id) -> None:
    disponibilites.verrouiller(hebergement_id)


def conflit(hebergement_id, debut: date, fin: date, exclure=None, type_logement_id=None, nb: int = 1) -> str | None:
    """Why `nb` units of the type (default type if none) cannot be booked over the period, or None."""
    type_logement = TypeLogementModel.objects.get(pk=type_logement_id) if type_logement_id else None
    return disponibilites.conflit(hebergement_id, debut, fin, exclure=exclure, type_logement=type_logement, nb=nb)


def signaler_liberation(hebergement_id, debut=None, fin=None) -> None:
    """Dates freed (cancellation, expiry): the availability alerts on them are checked at the next pass."""
    from .alertes import signaler_liberation as signaler

    signaler(hebergement_id, debut, fin)


def passe_ical() -> dict:
    """Reads the external calendars (iCal) not read for 30 minutes: their nights become closures (ADR-051, lot 4)."""
    from .ical import passe

    return passe()


def passe_alertes() -> dict:
    """Checks the availability alerts flagged since the last pass and sends the emails."""
    from .alertes import passe

    return passe()


def statistiques() -> dict:
    """Listings for the back-office dashboard: total, on the public site, verified, waiting for an agent's visit."""
    counts = HebergementModel.objects.aggregate(
        total=Count('id'),
        verifiees=Count('id', filter=Q(statut_verification='verifiee')),
        # Waiting for an agent's visit (refused listings wait for the host, not for an agent)
        en_attente=Count('id', filter=Q(statut_verification='en_attente')),
    )
    return {**counts, 'visibles': HebergementModel.objects.publiees().count()}


# --- Photos added after the visit, checked by an agent from a distance ------------------------------------------

def photos_ajoutees() -> list[dict]:
    """Verified listings with photos added since the visit, oldest change first."""
    qs = (HebergementModel.objects.filter(statut_verification='verifiee', photos_a_controler__isnull=False)
          .order_by('updated_at'))
    return [{**_fiche(h), 'photos_a_controler': h.photos_a_controler, 'mis_a_jour_le': h.updated_at} for h in qs]


def controler_photos(hebergement_id: uuid.UUID, retirer: list[str]) -> dict | None:
    """The agent has checked the added photos: `retirer` leave the listing, the others stay. To call in a transaction.
    The listing as it is now, None if it has no photo to check anymore."""
    h = HebergementModel.objects.select_for_update().filter(pk=hebergement_id, photos_a_controler__isnull=False).first()
    if not h:
        return None
    retirer = [u for u in retirer if u in h.photos_a_controler]
    h.images = [u for u in h.images or [] if u not in retirer]
    h.legendes_photos = {u: piece for u, piece in (h.legendes_photos or {}).items() if u not in retirer} or None
    if h.image_url in retirer:
        h.image_url = h.images[0] if h.images else ''
    h.photos_a_controler = None
    h.save(update_fields=['images', 'legendes_photos', 'image_url', 'photos_a_controler', 'updated_at'])
    return {**_fiche(h), 'retirees': retirer}


def enregistrer_position(hebergement_id: uuid.UUID, latitude, longitude) -> tuple | None:
    """Position measured on site by the field agent: it replaces the point placed by the host (the agent is the
    reference). The previous point, None if there was none. To call in a transaction."""
    h = HebergementModel.objects.select_for_update().get(pk=hebergement_id)
    avant = (h.latitude, h.longitude) if h.latitude is not None and h.longitude is not None else None
    h.latitude, h.longitude, h.position_relevee_le = latitude, longitude, timezone.now()
    h.save(update_fields=['latitude', 'longitude', 'position_relevee_le', 'updated_at'])
    return avant


def annonces_pour_position(texte: str = '', a_relever: bool = True, hote_ids: Iterable[uuid.UUID] = (),
                           limite: int = 50) -> list[dict]:
    """Verified listings whose position an agent can correct: by default those still at the host's point."""
    qs = HebergementModel.objects.filter(statut_verification='verifiee')
    if a_relever:
        qs = qs.filter(position_relevee_le__isnull=True)
    if texte:
        qs = qs.filter(Q(name__icontains=texte) | Q(city__icontains=texte) | Q(location__icontains=texte)
                       | Q(host_id__in=list(hote_ids)))
    return [{**_fiche(h), 'latitude': h.latitude, 'longitude': h.longitude, 'position_relevee_le': h.position_relevee_le}
            for h in qs.order_by('city', 'name')[:limite]]


def nb_positions_a_relever() -> int:
    return HebergementModel.objects.filter(statut_verification='verifiee', position_relevee_le__isnull=True).count()
