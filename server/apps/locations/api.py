from django.utils import timezone
from .models import ParametresLocationModel, PartenaireLocationModel


def _partie(p: PartenaireLocationModel) -> dict:
    return {'id': p.pk, 'nom': p.nom, 'email': p.email, 'telephone': p.telephone,
            'details': f"représenté par {p.contact}," if p.contact else ''}


def loueur(loueur_id) -> dict | None:
    try:
        p = PartenaireLocationModel.objects.filter(pk=int(loueur_id)).first()
    except (TypeError, ValueError):
        return None
    return _partie(p) if p else None


def loueurs(q: str = '', limite: int = 30) -> list[dict]:
    qs = PartenaireLocationModel.objects.filter(actif=True)
    if q:
        qs = qs.filter(nom__icontains=q)
    return [_partie(p) for p in qs.order_by('nom')[:limite]]


def parametres_contrat() -> dict | None:
    from . import services  # local import: the services import other modules api

    p = ParametresLocationModel.objects.first()
    if not p:
        return None
    return {'commission_pourcent': services.commission_vehicule(), 'delai_min_jours': p.delai_min_jours,
            'restitution_caution_heures': p.restitution_caution_heures}


def missions_chauffeur(chauffeur_ids, depuis) -> dict[int, int]:
    """Finished rentals with a driver since `depuis`, by partner driver: their rides counted by the level review of the
    drivers (module transferts)."""
    from django.db.models import Count

    from .models import LocationModel

    return dict(LocationModel.objects.filter(chauffeur_partenaire_id__in=list(chauffeur_ids), statut='terminee',
                                             fin__gte=depuis)
                .values('chauffeur_partenaire_id').annotate(n=Count('id')).values_list('chauffeur_partenaire_id', 'n'))


# --- Shared mobility registry (harmonisation of 26 November 2026, T-H2 and T-H3) -------------------------------------

def proprietaire_du_compte(compte_id) -> int | None:
    """The owner record of a Kwa-Ba account, or None (an account may also be a driver: the roles add up)."""
    if not compte_id:
        return None
    return PartenaireLocationModel.objects.filter(compte_id=compte_id).values_list('pk', flat=True).first()


def _vehicule(v) -> dict:
    p = v.proprietaire
    return {'id': v.pk, 'nom': v.nom, 'gamme': v.gamme, 'immatriculation': v.immatriculation, 'places': v.places,
            'bagages': v.bagages, 'actif': v.actif, 'proprietaire_id': v.proprietaire_id,
            'proprietaire_nom': p.nom if p else '', 'proprietaire_compte_id': p.compte_id if p else None,
            'assurance_fin': v.assurance_fin, 'visite_technique_fin': v.visite_technique_fin,
            'angles': sorted({p.angle for p in v.photos.all() if p.angle}), 'nb_photos': len(v.photos.all()),
            'prix_jour': v.prix_jour, 'sans_chauffeur': v.sans_chauffeur, 'avec_chauffeur': v.avec_chauffeur,
            'franchise': v.franchise, 'assurance_autre_conducteur': v.assurance_autre_conducteur,
            'visite_technique_rdv': v.visite_technique_rdv,
            'assurance_chauffeur_passagers': v.assurance_chauffeur_passagers}


def vehicule(vehicule_id) -> dict | None:
    """A vehicle record (rented and/or driven for the transfers), or None."""
    from .models import CategorieVehiculeModel

    try:
        v = CategorieVehiculeModel.objects.select_related('proprietaire').filter(pk=int(vehicule_id)).first()
    except (TypeError, ValueError):
        return None
    return _vehicule(v) if v else None


def vehicules_avec_proprietaire() -> list[dict]:
    """Every vehicle that has an owner (the choice of a driver's vehicle in the back-office)."""
    from .models import CategorieVehiculeModel

    return [_vehicule(v) for v in CategorieVehiculeModel.objects.select_related('proprietaire')
            .filter(proprietaire__isnull=False).order_by('proprietaire__nom', 'nom')]


def creer_vehicule_de_chauffeur(*, compte_id, nom_proprietaire: str, telephone: str, email: str, pays_versement: str,
                                operateur_versement: str, numero_versement: str, gamme: str, nom_vehicule: str,
                                immatriculation: str, places: int, bagages: int) -> dict:
    """A driver owns the car they drive (T-H2): their owner record (created once, same account) and the vehicle record,
    not offered in rental until the team completes and activates it. Returns the vehicle."""
    from django.db import transaction

    from apps.mobilite import api as mobilite

    from .models import CategorieVehiculeModel

    with transaction.atomic():
        proprietaire = (PartenaireLocationModel.objects.filter(compte_id=compte_id).first() if compte_id else None)
        if proprietaire is None:
            proprietaire = PartenaireLocationModel.objects.create(
                nom=nom_proprietaire, contact=nom_proprietaire, telephone=telephone, email=email, compte_id=compte_id,
                pays_versement=pays_versement, operateur_versement=operateur_versement,
                numero_versement=numero_versement, actif=False)
            mobilite.inscrire('proprietaire', proprietaire.pk)
        plaque = mobilite.plaque(immatriculation)
        existant = next((v for v in CategorieVehiculeModel.objects.filter(proprietaire=proprietaire)
                         if plaque and mobilite.plaque(v.immatriculation) == plaque), None)
        if existant is None:
            existant = CategorieVehiculeModel.objects.create(
                nom=nom_vehicule[:80], gamme=mobilite.normaliser(gamme), exemple_modele=nom_vehicule[:120],
                places=places, bagages=bagages, boite='manuelle', immatriculation=immatriculation, proprietaire=proprietaire,
                sans_chauffeur=False, avec_chauffeur=False, actif=False)
            mobilite.inscrire('vehicule', existant.pk)
    return vehicule(existant.pk)


ECHEANCES = {'assurance': 'assurance_fin', 'visite_technique': 'visite_technique_fin'}


def suivre_echeance(vehicule_id, type_document: str, valide_jusqu_au) -> None:
    """A checked insurance or roadworthiness test gives the vehicle its validity date (the catalogue withdraws a vehicle
    whose papers have expired)."""
    from .models import CategorieVehiculeModel

    champ = ECHEANCES.get(type_document)
    if champ:
        CategorieVehiculeModel.objects.filter(pk=vehicule_id).update(**{champ: valide_jusqu_au})


def proprietaire(proprietaire_id) -> dict | None:
    """An owner record for the mobility records (its kind: an individual or a company)."""
    try:
        p = PartenaireLocationModel.objects.filter(pk=int(proprietaire_id)).first()
    except (TypeError, ValueError):
        return None
    return {**_partie(p), 'type_partenaire': p.type_partenaire, 'compte_id': p.compte_id, 'actif': p.actif,
            'contact': p.contact, 'representant': p.representant,
            'titulaire_mobile_money': p.titulaire_mobile_money} if p else None


def activer_vehicule(vehicule_id, actif: bool) -> None:
    """Published or suspended by the mobility workflow (T-H7). Published, a vehicle is offered in rental only with a
    price and a formula; otherwise it serves the transfers of its driver."""
    from .models import CategorieVehiculeModel

    v = CategorieVehiculeModel.objects.filter(pk=vehicule_id).first()
    if v is None:
        return
    v.actif = actif and bool(v.prix_jour) and (v.sans_chauffeur or v.avec_chauffeur)
    v.save(update_fields=['actif', 'caution'])


def activer_proprietaire(proprietaire_id, actif: bool) -> None:
    PartenaireLocationModel.objects.filter(pk=proprietaire_id).update(actif=actif)


def vehicules_du_proprietaire(proprietaire_id) -> list[int]:
    from .models import CategorieVehiculeModel

    return list(CategorieVehiculeModel.objects.filter(proprietaire_id=proprietaire_id).values_list('pk', flat=True))


def holds_owner_payout(versement, proprietaire_id) -> bool:
    """An owner's part of a transfer, while their new number waits for its delay (ADR-088): not sent yet."""
    from . import owner_payout_account

    return owner_payout_account.holds_transfer_payout(versement, proprietaire_id)


def owner_payout_waiting_message(proprietaire_id) -> str:
    from . import owner_payout_account

    return owner_payout_account.waiting_message_of(proprietaire_id)


def versement_proprietaire(proprietaire_id) -> dict | None:
    """The Mobile Money account an owner is paid on (their part of a transfer driven with their vehicle, T-H14)."""
    p = PartenaireLocationModel.objects.filter(pk=proprietaire_id).first()
    if p is None:
        return None
    return {'pays': p.pays_versement, 'operateur': p.operateur_versement, 'numero': p.numero_versement,
            'email': p.email, 'titulaire': p.titulaire_mobile_money or p.nom}


def reservations_mobilite(*, q: str = '', limite: int = 200) -> list[dict]:
    """The rentals for the single list of the mobility bookings (T-H11)."""
    from django.db.models import Q

    from apps.transferts import api as transferts
    from apps.users import api as users  # local import: users is read at the call only

    from .models import LocationModel

    qs = LocationModel.objects.select_related('categorie', 'lieu_prise', 'partenaire').order_by('-debut')
    if q:
        filtre = (Q(voyageur_id__in=users.ids_par_recherche(q)) | Q(telephone__icontains=q)
                  | Q(conducteur__icontains=q))
        if len(q.split('-')[-1]) >= 4:
            filtre |= Q(id__istartswith=q.split('-')[-1])
        qs = qs.filter(filtre)
    locations = users.attacher(qs[:limite], 'voyageur')
    chauffeurs = transferts.fiches_chauffeurs({x.chauffeur_partenaire_id for x in locations if x.chauffeur_partenaire_id})
    lignes = []
    for x in locations:
        c = chauffeurs.get(x.chauffeur_partenaire_id)
        lignes.append({
            'produit': 'location', 'id': str(x.id), 'reference': x.reference, 'statut_stocke': x.statut,
            'debut': x.debut, 'fin': x.fin, 'lieu': x.lieu_prise.nom, 'quoi': x.libelle,
            'voyageur': x.voyageur.get_full_name() if x.voyageur else '', 'montant': x.prix,
            'chauffeur': f"{c['prenom']} {c['nom']}" if c else '', 'proprietaire_id': x.partenaire_id,
        })
    return lignes


def suivre_aeroport(code: str, *, nom: str, ville: str, fuseau: str) -> None:
    """The airport was renamed or moved: its handover place follows (single referential of the places, T-H8)."""
    from .models import FUSEAUX, LieuRemiseModel

    champs = {'nom': nom, 'ville': ville}
    if fuseau in dict(FUSEAUX):
        champs['fuseau'] = fuseau
    LieuRemiseModel.objects.filter(aeroport_code=code).update(**champs)


def lieux_de_remise() -> list[dict]:
    from .models import LieuRemiseModel

    return [{'id': x.pk, 'nom': x.nom, 'ville': x.ville, 'fuseau': x.fuseau, 'frais': x.frais, 'actif': x.actif,
             'aeroport_code': x.aeroport_code} for x in LieuRemiseModel.objects.order_by('ville', 'ordre', 'nom')]


def missions_du_chauffeur(chauffeur_id) -> list[dict]:
    """The rentals with a driver of a partner driver, for their space (T-H12)."""
    from apps.mobilite import api as mobilite

    from .models import LocationModel

    return [{'produit': 'location', 'id': str(x.id), 'reference': x.reference, 'debut': x.debut, 'lieu': x.lieu_prise.nom,
             'a_terminer': x.statut == 'partenaire_assigne' and x.debut <= timezone.now(),
             'quoi': x.libelle, 'statut': mobilite.LIBELLES_CYCLE[mobilite.statut_unifie(x.statut, x.debut, x.fin)],
             'montant': x.montant_chauffeur}
            for x in LocationModel.objects.filter(chauffeur_partenaire_id=chauffeur_id).select_related(
                'lieu_prise', 'categorie').order_by('-debut')[:50]]


def versements_du_chauffeur(chauffeur_id) -> list[dict]:
    from .models import VersementChauffeurLocationModel

    return [{'objet': v.location.reference, 'montant': v.montant, 'statut': v.get_statut_display(),
             'date': v.envoye_le or v.date_prevue}
            for v in VersementChauffeurLocationModel.objects.filter(chauffeur_id=chauffeur_id).exclude(statut='annule')
            .select_related('location').order_by('-date_prevue')[:50]]


def conditions_partenaires() -> dict:
    """What the owners and the drivers earn, as the « Devenir partenaire » page shows it: read from Finance →
    Paramètres at each call, so the page follows a change of rate without a deployment."""
    from . import services

    jour = services.chauffeur_jour()
    return {
        'commission': float(services.commission_vehicule()),
        'commission_fondateur': float(services.commission_fondateur()),
        'commission_fidele': float(services.commission_fidele()),
        'locations_fidele': services.LOCATIONS_FIDELE,
        'chauffeur_jour': jour - services.part_kwaba_jour(),
        'chauffeur_jour_excellence': jour - services.part_kwaba_jour(reduite=True),
    }


def terminer_par_chauffeur(location_id, chauffeur_id, code) -> bool:
    """F-12: the partner driver of a rental enters its mission end code. False if it is not their mission; raises
    ValueError with the message to show."""
    from . import services
    from .models import LocationModel

    location = LocationModel.objects.filter(pk=location_id, chauffeur_partenaire_id=chauffeur_id).first()
    if location is None:
        return False
    try:
        services.terminer(location, code)
    except services.LocationErreur as exc:
        raise ValueError(str(exc)) from exc
    return True


def fins_a_confirmer() -> list[dict]:
    """F-12: rentals closed without their mission end code, payouts blocked until an agent confirms."""
    from .models import LocationModel

    return [{'produit': 'location', 'id': str(x.id), 'reference': x.reference, 'fin_prevue': x.fin,
             'termine_le': x.termine_le, 'quoi': x.libelle,
             'partenaire': x.partenaire.nom if x.partenaire_id else (x.chauffeur_nom or ''),
             'telephone_voyageur': x.telephone, 'montant': x.prix, 'litige': x.fin_litige}
            for x in LocationModel.objects.filter(fin_a_confirmer=True).select_related('partenaire', 'categorie')
            .order_by('termine_le')]


def places_min_publiees(gamme: str) -> int | None:
    """The smallest number of seats among the published vehicles of a range (None if there is none)."""
    from django.db.models import Min

    from .models import CategorieVehiculeModel

    return CategorieVehiculeModel.objects.filter(gamme=gamme, actif=True).aggregate(m=Min('places'))['m']


# --- Acceptance tests on the preprod (command mobilite creer_donnees_recette) ----------------------------------------

PROPRIETAIRE_RECETTE = {'nom': 'Propriétaire recette Kwa-Ba', 'contact': 'Recette Kwa-Ba', 'telephone': '+22890009901',
                        'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90009901',
                        'titulaire_mobile_money': 'Propriétaire recette Kwa-Ba'}
VEHICULES_RECETTE = [
    {'immatriculation': 'TG-0001-RC', 'nom': 'Toyota Yaris (recette)', 'gamme': 'citadine', 'exemple_modele': 'Toyota Yaris',
     'places': 5, 'bagages': 2, 'boite': 'manuelle', 'carburant': 'essence', 'couleur': 'Blanche', 'prix_jour': 20000,
     'caution_jours': 1, 'sans_chauffeur': True, 'avec_chauffeur': True, 'franchise': 100000},
    {'immatriculation': 'TG-0002-RC', 'nom': 'Toyota Corolla (recette)', 'gamme': 'berline', 'exemple_modele': 'Toyota Corolla',
     'places': 5, 'bagages': 3, 'boite': 'automatique', 'carburant': 'essence', 'couleur': 'Grise', 'prix_jour': 30000,
     'caution_jours': 2, 'sans_chauffeur': True, 'avec_chauffeur': True, 'franchise': 150000},
    {'immatriculation': 'TG-0003-RC', 'nom': 'Toyota RAV4 (recette)', 'gamme': 'suv', 'exemple_modele': 'Toyota RAV4',
     'places': 5, 'bagages': 4, 'boite': 'automatique', 'carburant': 'essence', 'couleur': 'Noire', 'prix_jour': 45000,
     'caution_jours': 0, 'sans_chauffeur': False, 'avec_chauffeur': True, 'franchise': None},
    {'immatriculation': 'TG-0004-RC', 'nom': 'Toyota Land Cruiser (recette)', 'gamme': '4x4',
     'exemple_modele': 'Toyota Land Cruiser', 'places': 7, 'bagages': 4, 'boite': 'automatique', 'carburant': 'diesel',
     'couleur': 'Beige', 'prix_jour': 70000, 'caution_jours': 1, 'sans_chauffeur': True, 'avec_chauffeur': True,
     'franchise': 0},
    {'immatriculation': 'TG-0005-RC', 'nom': 'Toyota Hiace (recette)', 'gamme': 'minibus', 'exemple_modele': 'Toyota Hiace',
     'places': 15, 'bagages': 10, 'boite': 'manuelle', 'carburant': 'diesel', 'couleur': 'Blanche', 'prix_jour': 80000,
     'caution_jours': 0, 'sans_chauffeur': False, 'avec_chauffeur': True, 'franchise': None},
]
_ANGLES_RECETTE = [('avant', 'Avant'), ('arriere', 'Arrière'), ('interieur_avant', 'Intérieur'), ('gauche', 'Côté gauche')]
_COULEURS_RECETTE = [(15, 92, 76), (40, 110, 160), (160, 90, 40), (110, 60, 140), (60, 130, 70)]


def _photo_recette(titre: str, sous_titre: str, couleur):
    """A plain JPEG with the name of the vehicle and the angle (a test photo, recognisable at once)."""
    from io import BytesIO

    from django.core.files.base import ContentFile
    from PIL import Image, ImageDraw

    img = Image.new('RGB', (1200, 800), couleur)
    dessin = ImageDraw.Draw(img)
    dessin.rectangle((40, 40, 1160, 760), outline=(255, 255, 255), width=6)
    dessin.text((80, 340), titre, fill=(255, 255, 255))
    dessin.text((80, 400), f'{sous_titre} · photo de recette', fill=(230, 230, 230))
    sortie = BytesIO()
    img.save(sortie, format='JPEG', quality=85)
    return ContentFile(sortie.getvalue())


def donnees_recette(*, compte_id=None) -> dict:
    """The rental records of the acceptance tests (idempotent, found again by phone and plate): the rules and a
    handover place if missing, a test owner, five vehicles of the five ranges (documents' dates, 4 photos, plate, price,
    formulas, undertakings, excess for self-drive). Their documents and publication are the mobility module's.
    Returns {'proprietaire': id, 'vehicules': [{id, nom, gamme, places, prix_jour, formules}], 'crees': [...]}."""
    from datetime import timedelta

    from django.utils import timezone

    from .models import CategorieVehiculeModel, LieuRemiseModel, PhotoVehiculeModel

    dans_un_an = timezone.localdate() + timedelta(days=365)
    crees = []
    if ParametresLocationModel.courants() is None:
        ParametresLocationModel.objects.create(
            delai_min_jours=2, duree_max_jours=30, annulation_gratuite_heures=48,
            conditions='Conducteur de 23 ans au moins, permis depuis 2 ans. Carburant rendu au même niveau.')
        crees.append('règles de la location')
    lieu = LieuRemiseModel.objects.filter(actif=True).order_by('ordre', 'pk').first()
    if lieu is None:
        lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome', aeroport_code='LFW')
        crees.append('lieu Aéroport de Lomé')
    p, cree = PartenaireLocationModel.objects.get_or_create(
        telephone=PROPRIETAIRE_RECETTE['telephone'],
        defaults={**PROPRIETAIRE_RECETTE, 'actif': True, 'consentement_donnees_le': timezone.now()})
    if cree:
        crees.append(f'propriétaire « {p.nom} »')
    champs = {'actif': True}
    if compte_id and p.compte_id != compte_id and not PartenaireLocationModel.objects.filter(compte_id=compte_id).exclude(
            pk=p.pk).exists():
        champs['compte_id'] = compte_id
    PartenaireLocationModel.objects.filter(pk=p.pk).update(**champs)
    p.lieux.add(lieu)
    vehicules = []
    for i, fiche in enumerate(VEHICULES_RECETTE):
        donnees = {k: v for k, v in fiche.items() if k != 'immatriculation'}
        v, cree = CategorieVehiculeModel.objects.get_or_create(immatriculation=fiche['immatriculation'],
                                                              defaults={**donnees, 'proprietaire': p})
        if cree:
            crees.append(f'véhicule « {v.nom} »')
        for cle, valeur in {**donnees, 'proprietaire': p, 'assurance_fin': dans_un_an, 'visite_technique_fin': dans_un_an,
                            'actif': True, 'assurance_autre_conducteur': fiche['sans_chauffeur'],
                            'assurance_chauffeur_passagers': True}.items():
            setattr(v, cle, valeur)
        v.save()
        p.categories.add(v)
        presents = set(v.photos.values_list('angle', flat=True))
        for ordre, (angle, libelle) in enumerate(_ANGLES_RECETTE):
            if angle not in presents:
                photo = PhotoVehiculeModel(categorie=v, angle=angle, ordre=ordre)
                photo.image.save(f'recette-{v.pk}-{angle}.jpg', _photo_recette(v.nom, libelle, _COULEURS_RECETTE[i]),
                                 save=False)
                photo.save()
        vehicules.append({'id': v.pk, 'nom': v.nom, 'gamme': v.gamme, 'places': v.places, 'prix_jour': v.prix_jour,
                          'formules': [f for f, ok in (('avec chauffeur', v.avec_chauffeur),
                                                       ('sans chauffeur', v.sans_chauffeur)) if ok]})
    return {'proprietaire': p.pk, 'proprietaire_nom': p.nom, 'vehicules': vehicules, 'crees': crees}


def catalogue_recette(vehicule_ids) -> tuple[int, bool]:
    """How many of these vehicles the travellers are offered, and whether the rental is open."""
    from . import services

    return services.categories_proposees().filter(pk__in=list(vehicule_ids)).count(), services.active()
