"""Car rentals as a product paid online (registered in paiements at start-up)."""
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import formats

from django.db.models import Q

from apps.paiements.api import (
    DuePayout, PayoutAccount, ProduitPaye, Relance, VersementErreur, ligne_a_verser, remettre_en_route,
)
from apps.transferts import api as transferts

from . import owner_payout_account, services
from .models import LocationModel, VersementChauffeurLocationModel, VersementPartenaireModel
from shared.language.api import t

FUSEAU = ZoneInfo('Africa/Lome')
RENTAL_NOT_FINISHED = "La location n'est pas terminée, sa fin reste à confirmer, ou sa caution n'est pas encore réglée."


def _decrire(loc) -> dict:
    return {'voyageur': loc.voyageur, 'montant': loc.prix, 'url': f"{settings.FRONTEND_URL}/location/{loc.id}",
            'quoi': t('locations.reminder_what', name=_name(loc),
                      start=formats.date_format(loc.debut.astimezone(FUSEAU), 'j F'),
                      end=formats.date_format(loc.fin.astimezone(FUSEAU), 'j F Y'))}


def _name(loc) -> str:
    """The category, or the formula "driver for your vehicle" in the active language."""
    return loc.categorie.nom if loc.categorie_id else t('locations.formula_chauffeur_seul')


def _decrire_paiement(location_id) -> dict | None:
    loc = LocationModel.objects.filter(pk=location_id).select_related('categorie', 'lieu_prise').first()
    if not loc:
        return None
    return {'payeur': loc.voyageur, 'reference': loc.reference, 'libelle': f"Location {loc.libelle}, {loc.lieu_prise.ville}",
            'moyen': loc.moyen}


def _a_regarder(qs, debut, fin):
    """Payouts sent in [debut, fin), or not sent yet (due)."""
    return qs.filter(Q(envoye_le__gte=debut, envoye_le__lt=fin) | Q(statut__in=('planifie', 'en_cours', 'echoue')))


def _versements_periode(debut, fin) -> list[dict]:
    lignes = [{
        'categorie': 'Propriétaire de véhicule', 'beneficiaire': str(v.partenaire), 'objet': v.location.reference,
        'montant': v.montant, 'commission': v.commission, 'statut': v.statut, 'date_prevue': v.date_prevue,
        'envoye_le': v.envoye_le,
    } for v in _a_regarder(VersementPartenaireModel.objects.select_related('partenaire', 'location'), debut, fin)]
    lignes += [{
        'categorie': 'Chauffeur (location)', 'beneficiaire': f"Chauffeur {v.chauffeur_id}", 'objet': v.location.reference,
        'montant': v.montant, 'commission': v.commission, 'statut': v.statut, 'date_prevue': v.date_prevue,
        'envoye_le': v.envoye_le,
    } for v in _a_regarder(VersementChauffeurLocationModel.objects.select_related('location'), debut, fin)]
    return lignes


A_VERSER = ('planifie', 'en_cours', 'echoue')


def _a_verser(statut=None) -> list[dict]:
    """Payouts of the vehicle owners and of the rental drivers still to send, or of the state given (GL-11)."""
    def filtre(qs):
        return qs.filter(statut=statut) if statut else qs.filter(statut__in=A_VERSER)

    proprietaires = list(filtre(VersementPartenaireModel.objects.select_related('partenaire', 'location'))[:500])
    # ADR-056: a holder whose name differs, a new number waiting for its delay
    alertes = owner_payout_account.back_office_flags({v.partenaire for v in proprietaires})
    lignes = [{**ligne_a_verser(v, categorie='Propriétaire de véhicule', beneficiaire=str(v.partenaire),
                                objet=v.location.reference), **alertes[v.partenaire_id]}
              for v in proprietaires]
    lignes += [ligne_a_verser(v, categorie='Chauffeur (location)', beneficiaire=f'Chauffeur {v.chauffeur_id}',
                              objet=v.location.reference)
               for v in filtre(VersementChauffeurLocationModel.objects.select_related('location'))[:500]]
    return lignes


def _relancer(versement_id) -> None:
    for modele in (VersementPartenaireModel, VersementChauffeurLocationModel):
        v = modele.objects.select_for_update().filter(pk=versement_id).first()
        if v is not None:
            remettre_en_route(v)
            return
    raise VersementErreur('Versement introuvable.')


def _payable(payout_id) -> DuePayout | None:
    """A payout the team makes by hand (ADR-086): the owner's, or the driver's of the same rental."""
    owner_line = VersementPartenaireModel.objects.select_for_update().filter(pk=payout_id).first()
    if owner_line is not None:
        finished = services.payable_owner_payouts().filter(pk=owner_line.pk).exists()
        return DuePayout(owner_line, owner_payout_account.account_of(owner_line.partenaire),
                         owner_payout_account.waiting_message(owner_line.partenaire) if finished else RENTAL_NOT_FINISHED)
    driver_line = VersementChauffeurLocationModel.objects.select_for_update().filter(pk=payout_id).first()
    if driver_line is None:
        return None
    finished = services.payable_driver_payouts().filter(pk=driver_line.pk).exists()
    return DuePayout(driver_line, _driver_account(driver_line.chauffeur_id),
                     transferts.driver_payout_waiting_message(driver_line.chauffeur_id) if finished
                     else RENTAL_NOT_FINISHED)


def _driver_account(driver_id) -> PayoutAccount | None:
    c = transferts.fiche_chauffeur(driver_id)
    return PayoutAccount(pays=c['pays_versement'], operateur=c['operateur_versement'], numero=c['numero_versement'],
                         titulaire=f"{c['prenom']} {c['nom']}") if c else None


PRODUIT_PAYE = ProduitPaye(
    type='location',
    a_verser=_a_verser,
    relancer=_relancer,
    payable=_payable,
    # The owner's commission and Kwa-Ba's share of the driver's days
    revenu=lambda ids: {pk: commission + part for pk, commission, part in LocationModel.objects.filter(pk__in=list(ids))
                        .values_list('pk', 'commission', 'part_kwaba_chauffeur')},
    versements_periode=_versements_periode,
    decrire=_decrire_paiement,
    paiement_recu=services.paiement_recu,
    passe=services.passe,
    versements=lambda payout_id: list(VersementPartenaireModel.objects.filter(payout_id=payout_id, statut='en_cours')),
    relance=Relance(
        requete=lambda: LocationModel.objects.select_related('categorie'), champ_statut='statut',
        en_attente='en_attente_paiement', annule='annulee', champ_annule_par='annulee_par', decrire=_decrire,
    ),
)
