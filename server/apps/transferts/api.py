from datetime import datetime
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from . import driver_payout_account, services, tarifs, trips
from .models import AeroportModel, ChauffeurModel, TransfertModel


def aeroports_ouverts() -> list[dict]:
    return [{'code': a.code, 'nom': a.nom, 'ville': a.ville} for a in AeroportModel.objects.filter(actif=True, reservation_ouverte=True)]


def devis(code_aeroport: str, arrivee_naive: datetime, passagers: int, bagages: int) -> dict | None:
    aeroport = AeroportModel.objects.filter(pk=code_aeroport, actif=True, reservation_ouverte=True).first()
    if not aeroport:
        return None
    arrivee = services.heure_locale(aeroport, arrivee_naive)
    return {
        'aeroport': {'code': aeroport.code, 'nom': aeroport.nom, 'ville': aeroport.ville},
        'options': services.devis(aeroport, arrivee, passagers, bagages),
        'trop_tard': arrivee - timezone.now() < tarifs.DELAI_MIN_RESERVATION,
    }


def _partie(c: ChauffeurModel) -> dict:
    return {'id': c.pk, 'nom': f"{c.prenom} {c.nom}", 'email': c.email, 'telephone': c.telephone,
            'details': f"chauffeur, véhicule {c.vehicule} immatriculé {c.immatriculation},"}


def chauffeur(chauffeur_id) -> dict | None:
    try:
        c = ChauffeurModel.objects.filter(pk=int(chauffeur_id)).first()
    except (TypeError, ValueError):
        return None
    return _partie(c) if c else None


def chauffeurs(q: str = '', limite: int = 30) -> list[dict]:
    qs = ChauffeurModel.objects.filter(actif=True)
    if q:
        qs = qs.filter(Q(nom__icontains=q) | Q(prenom__icontains=q))
    return [_partie(c) for c in qs.order_by('prenom')[:limite]]


def commission_chauffeur() -> Decimal:
    return tarifs.commission_chauffeur()


def _fiche(c: ChauffeurModel) -> dict:
    return {'id': c.pk, 'prenom': c.prenom, 'nom': c.nom, 'telephone': c.telephone, 'email': c.email,
            'excellence': c.excellence, 'actif': c.actif, 'pays_versement': c.pays_versement,
            'operateur_versement': c.operateur_versement, 'numero_versement': c.numero_versement,
            'niveau': c.niveau, 'niveau_libelle': c.get_niveau_display(), 'photo_validee': c.photo_validee,
            'photo': c.photo.url if c.photo and c.photo_validee else None, 'date_naissance': c.date_naissance,
            'vehicule_id': c.vehicule_id, 'titulaire_mobile_money': c.titulaire_mobile_money}


def holds_driver_payout(versement, chauffeur_id) -> bool:
    """A rental's payout to a driver whose new number waits for its delay (ADR-088): not sent yet."""
    return driver_payout_account.holds_payout(versement, chauffeur_id)


def driver_payout_waiting_message(chauffeur_id) -> str:
    return driver_payout_account.waiting_message(chauffeur_id)


def fiche_chauffeur(chauffeur_id) -> dict | None:
    """A partner driver (rentals with a driver), active or not; None if unknown or invalid id."""
    try:
        c = ChauffeurModel.objects.filter(pk=int(chauffeur_id)).first()
    except (TypeError, ValueError):
        return None
    return _fiche(c) if c else None


def fiches_chauffeurs(chauffeur_ids) -> dict[int, dict]:
    return {c.pk: _fiche(c) for c in ChauffeurModel.objects.filter(pk__in=[i for i in chauffeur_ids if i])}


def chauffeurs_actifs() -> list[dict]:
    """Drivers who can be assigned a mission: active and published by the mobility workflow (T-H7)."""
    from apps.mobilite import api as mobilite  # local import: mobilite reads the drivers of this module

    return [_fiche(c) for c in ChauffeurModel.objects.filter(actif=True).exclude(pk__in=mobilite.hors_ligne('chauffeur'))
            .order_by('prenom')]


def chauffeurs_des_transferts_termines(voyageur_id) -> set[int]:
    return set(TransfertModel.objects.filter(voyageur_id=voyageur_id, statut='termine', chauffeur_id__isnull=False)
               .values_list('chauffeur_id', flat=True))


class NoteRefusee(ValueError):
    """A rating of a driver that cannot be saved (already given, a note out of 1 to 5), in French."""


def noter_chauffeur(*, chauffeur_id, objet_type: str, objet_id, voyageur_id, note: int, ponctualite: int,
                    conduite: int, amabilite: int, commentaire: str = '') -> None:
    """The traveller's rating of the driver of a ride of another module (a rental with a driver): the caller checks
    the ride is the traveller's and finished. Raises NoteRefusee."""
    from . import niveaux

    try:
        niveaux.noter(chauffeur_id=chauffeur_id, objet_type=objet_type, objet_id=objet_id, voyageur_id=voyageur_id,
                      note=note, ponctualite=ponctualite, conduite=conduite, amabilite=amabilite,
                      commentaire=commentaire)
    except niveaux.NiveauErreur as exc:
        raise NoteRefusee(str(exc)) from exc


def avis_donne(objet_type: str, objet_id) -> bool:
    from .models import AvisChauffeurModel

    return AvisChauffeurModel.objects.filter(objet_type=objet_type, objet_id=objet_id).exists()


# --- Shared mobility registry (harmonisation of 26 November 2026, T-H2) ---------------------------------------------

def chauffeur_du_compte(compte_id) -> int | None:
    """The driver record of a Kwa-Ba account, or None (an account may also be an owner: the roles add up)."""
    if not compte_id:
        return None
    return ChauffeurModel.objects.filter(compte_id=compte_id).values_list('pk', flat=True).first()


def chauffeurs_du_vehicule(vehicule_id) -> list[dict]:
    """The drivers who drive this vehicle record (module locations)."""
    return [_partie(c) for c in ChauffeurModel.objects.filter(vehicule_id=vehicule_id).order_by('prenom')]


def activer_chauffeur(chauffeur_id, actif: bool) -> None:
    """Published or suspended by the mobility workflow (T-H7)."""
    ChauffeurModel.objects.filter(pk=chauffeur_id).update(actif=actif)


def reservations_mobilite(*, q: str = '', limite: int = 200) -> list[dict]:
    """The transfers for the single list of the mobility bookings (T-H11)."""
    from apps.users import api as users  # local import: users is read at the call only

    qs = TransfertModel.objects.select_related('aeroport', 'chauffeur').order_by('-arrivee')
    if q:
        filtre = Q(voyageur_id__in=users.ids_par_recherche(q)) | Q(telephone__icontains=q) | Q(numero_vol__icontains=q)
        if len(q.split('-')[-1]) >= 4:
            filtre |= Q(id__istartswith=q.split('-')[-1])
        qs = qs.filter(filtre)
    lignes = []
    for t in users.attacher(qs[:limite], 'voyageur'):
        c = t.chauffeur
        lignes.append({
            'produit': 'transfert', 'id': str(t.id), 'reference': t.reference, 'statut_stocke': t.statut,
            'debut': t.arrivee, 'fin': None, 'lieu': trips.pickup(t), 'quoi': tarifs.nom(t.categorie),
            'voyageur': t.voyageur.get_full_name() if t.voyageur else '', 'montant': t.prix,
            'chauffeur': f'{c.prenom} {c.nom}' if c else '', 'proprietaire_id': t.proprietaire_id,
        })
    return lignes


def aeroport(code: str) -> dict | None:
    a = AeroportModel.objects.filter(pk=(code or '').upper()).first()
    return {'code': a.code, 'nom': a.nom, 'ville': a.ville, 'pays': a.pays, 'fuseau': a.fuseau, 'actif': a.actif,
            'reservation_ouverte': a.reservation_ouverte} if a else None


def aeroports() -> list[dict]:
    return [aeroport(code) for code in AeroportModel.objects.order_by('ville').values_list('code', flat=True)]


def versements_du_proprietaire(proprietaire_id) -> list[dict]:
    """The owner's parts of the transfers driven with their vehicles (T-H14), for their space (T-H12)."""
    from .models import VersementProprietaireTransfertModel

    return [{'objet': v.transfert.reference, 'montant': v.montant, 'statut': v.get_statut_display(),
             'date': v.envoye_le or v.date_prevue}
            for v in VersementProprietaireTransfertModel.objects.filter(proprietaire_id=proprietaire_id)
            .exclude(statut='annule').select_related('transfert').order_by('-date_prevue')[:50]]


def marge_proprio() -> float:
    """Band, in % of the Kwa-Ba fare, within which an owner sets their transfer price (T-H25)."""
    return float(tarifs.marge_proprio())


def fins_a_confirmer() -> list[dict]:
    """F-12: rides closed without their mission end code, payouts blocked until an agent confirms (« À traiter »)."""
    return [{'produit': 'transfert', 'id': str(t.id), 'reference': t.reference, 'fin_prevue': t.arrivee,
             'termine_le': t.termine_le, 'quoi': f'{trips.pickup(t)} → {t.destination[:60]}',
             'partenaire': f'{t.chauffeur.prenom} {t.chauffeur.nom} ({t.chauffeur.telephone})' if t.chauffeur else '',
             'telephone_voyageur': t.telephone, 'montant': t.prix, 'litige': t.fin_litige}
            for t in TransfertModel.objects.filter(fin_a_confirmer=True).select_related('aeroport', 'chauffeur')
            .order_by('termine_le')]


# --- Acceptance tests on the preprod (command mobilite creer_donnees_recette) ----------------------------------------

CHAUFFEUR_RECETTE = {'prenom': 'Kossi', 'nom': 'Recette', 'telephone': '+22890009902', 'email': '',
                     'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90009902',
                     'titulaire_mobile_money': 'Kossi Recette', 'contact_urgence_nom': 'Ama Recette',
                     'contact_urgence_telephone': '+22890009903', 'disponibilites': 'Tous les jours, 6 h – 22 h',
                     'quartier': 'Tokoin', 'nationalite': 'Togolaise'}


def chauffeur_recette(*, vehicule_id, gamme: str, compte_id=None) -> dict:
    """The partner driver of the acceptance tests (idempotent, found again by phone): every kind of mission, the
    airport of Lomé, the vehicle record given, photo validated. Their documents and publication are the mobility
    module's. Returns {id, nom, cree}."""
    from datetime import date

    from django.utils import timezone

    c, cree = ChauffeurModel.objects.get_or_create(
        telephone=CHAUFFEUR_RECETTE['telephone'],
        defaults={**CHAUFFEUR_RECETTE, 'categorie': gamme, 'date_naissance': date(1988, 5, 14), 'actif': True,
                  'consentement_donnees_le': timezone.now()})
    champs = {'actif': True, 'photo_validee': True, 'vehicule_id': vehicule_id, 'categorie': gamme,
              'langues': ['fr', 'ee', 'en'], 'types_missions': [m for m, _ in ChauffeurModel.TYPES_MISSIONS]}
    if compte_id and c.compte_id != compte_id and not ChauffeurModel.objects.filter(compte_id=compte_id).exclude(
            pk=c.pk).exists():
        champs['compte_id'] = compte_id
    ChauffeurModel.objects.filter(pk=c.pk).update(**champs)
    if AeroportModel.objects.filter(pk='LFW').exists():
        c.aeroports.add('LFW')
    return {'id': c.pk, 'nom': f'{c.prenom} {c.nom}', 'cree': cree}
