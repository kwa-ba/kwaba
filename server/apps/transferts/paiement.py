"""Airport transfers as a product paid online (registered in paiements at start-up)."""
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import formats

from django.db.models import Q

from apps.paiements.api import (
    DuePayout, PayoutAccount, ProduitPaye, Relance, VersementErreur, ligne_a_verser, remettre_en_route,
)

from . import driver_payout_account, services, trips
from .models import TransfertModel, VersementChauffeurModel, VersementProprietaireTransfertModel
from shared.language.api import t

FUSEAU = ZoneInfo('Africa/Lome')
RIDE_NOT_FINISHED = "La course n'est pas terminée, ou sa fin reste à confirmer."


def _decrire(transfert) -> dict:
    return {'voyageur': transfert.voyageur, 'montant': transfert.prix,
            'url': f"{settings.FRONTEND_URL}/transfert/{transfert.id}",
            'quoi': t('transferts.return_reminder_what' if trips.is_event_return(transfert) else 'transferts.reminder_what',
                      city=transfert.aeroport.ville,
                      date=formats.date_format(transfert.arrivee.astimezone(FUSEAU), 'j F Y'))}


def _decrire_paiement(transfert_id) -> dict | None:
    t = TransfertModel.objects.filter(pk=transfert_id).select_related('aeroport').first()
    if not t:
        return None
    return {'payeur': t.voyageur, 'reference': t.reference, 'libelle': trips.payment_label(t),
            'moyen': t.moyen}


def _a_regarder(qs, debut, fin):
    """Payouts sent in [debut, fin), or not sent yet (due)."""
    return qs.filter(Q(envoye_le__gte=debut, envoye_le__lt=fin) | Q(statut__in=('planifie', 'en_cours', 'echoue')))


def _proprietaire(proprietaire_id) -> str:
    from apps.locations import api as locations  # local import: the owners are in the module locations

    return (locations.proprietaire(proprietaire_id) or {}).get('nom') or f'Propriétaire {proprietaire_id}'


def _versements_periode(debut, fin) -> list[dict]:
    chauffeurs = [{
        'categorie': 'Chauffeur (transfert)', 'beneficiaire': str(v.chauffeur), 'objet': v.transfert.reference,
        'montant': v.montant, 'commission': v.commission, 'statut': v.statut, 'date_prevue': v.date_prevue,
        'envoye_le': v.envoye_le,
    } for v in _a_regarder(VersementChauffeurModel.objects.select_related('chauffeur', 'transfert'), debut, fin)]
    # The owner's part of a transfer driven with their vehicle (T-H14), a line of its own
    proprietaires = [{
        'categorie': 'Propriétaire (transfert)', 'beneficiaire': _proprietaire(v.proprietaire_id),
        'objet': v.transfert.reference, 'montant': v.montant, 'commission': v.commission, 'statut': v.statut,
        'date_prevue': v.date_prevue, 'envoye_le': v.envoye_le,
    } for v in _a_regarder(VersementProprietaireTransfertModel.objects.select_related('transfert'), debut, fin)]
    return chauffeurs + proprietaires


A_VERSER = ('planifie', 'en_cours', 'echoue')


def _a_verser(statut=None) -> list[dict]:
    """Drivers' payouts still to send, or of the state given (GL-11)."""
    qs = VersementChauffeurModel.objects.select_related('chauffeur', 'transfert')
    qs = qs.filter(statut=statut) if statut else qs.filter(statut__in=A_VERSER)
    proprietaires = VersementProprietaireTransfertModel.objects.select_related('transfert')
    proprietaires = proprietaires.filter(statut=statut) if statut else proprietaires.filter(statut__in=A_VERSER)
    payouts = list(qs[:500])
    flags = driver_payout_account.back_office_flags({v.chauffeur for v in payouts})
    return ([{**ligne_a_verser(v, categorie='Chauffeur (transfert)', beneficiaire=str(v.chauffeur),
                               objet=v.transfert.reference), **flags[v.chauffeur_id]} for v in payouts]
            + [ligne_a_verser(v, categorie='Propriétaire (transfert)', beneficiaire=_proprietaire(v.proprietaire_id),
                              objet=v.transfert.reference) for v in proprietaires[:500]])


def _relancer(versement_id) -> None:
    v = (VersementChauffeurModel.objects.select_for_update().filter(pk=versement_id).first()
         or VersementProprietaireTransfertModel.objects.select_for_update().filter(pk=versement_id).first())
    if v is None:
        raise VersementErreur('Versement introuvable.')
    remettre_en_route(v)


def _payable(payout_id) -> DuePayout | None:
    """A payout the team makes by hand (ADR-086): the driver's, or the owner's part of the same transfer."""
    for model, account_of, waiting_message in (
            (VersementChauffeurModel, _driver_account, _driver_waits),
            (VersementProprietaireTransfertModel, _owner_account, _owner_waits)):
        line = model.objects.select_for_update().filter(pk=payout_id).first()
        if line is not None:
            due = model.objects.filter(services.payable(), pk=line.pk).exists()
            return DuePayout(line, account_of(line), waiting_message(line) if due else RIDE_NOT_FINISHED)
    return None


def _driver_waits(line: VersementChauffeurModel) -> str:
    return driver_payout_account.waiting_message(line.chauffeur_id)


def _owner_waits(line: VersementProprietaireTransfertModel) -> str:
    from apps.locations import api as locations  # local import: the owners are in the module locations

    return locations.owner_payout_waiting_message(line.proprietaire_id)


def _driver_account(line: VersementChauffeurModel) -> PayoutAccount:
    c = line.chauffeur
    return PayoutAccount(pays=c.pays_versement, operateur=c.operateur_versement, numero=c.numero_versement,
                         titulaire=f'{c.prenom} {c.nom}')


def _owner_account(line: VersementProprietaireTransfertModel) -> PayoutAccount | None:
    from apps.locations import api as locations  # local import: the owners are in the module locations

    account = locations.versement_proprietaire(line.proprietaire_id)
    return PayoutAccount(**{name: account[name] for name in ('pays', 'operateur', 'numero', 'titulaire')}) if account else None


PRODUIT_PAYE = ProduitPaye(
    type='transfert',
    a_verser=_a_verser,
    relancer=_relancer,
    payable=_payable,
    revenu=lambda ids: dict(TransfertModel.objects.filter(pk__in=list(ids)).values_list('pk', 'commission')),
    versements_periode=_versements_periode,
    decrire=_decrire_paiement,
    paiement_recu=services.paiement_recu,
    passe=services.passe,
    versements=lambda payout_id: [*VersementChauffeurModel.objects.filter(payout_id=payout_id, statut='en_cours'),
                                  *VersementProprietaireTransfertModel.objects.filter(payout_id=payout_id, statut='en_cours')],
    relance=Relance(
        requete=lambda: TransfertModel.objects.select_related('aeroport'), champ_statut='statut',
        en_attente='en_attente_paiement', annule='annule', champ_annule_par='annule_par', decrire=_decrire,
    ),
)
