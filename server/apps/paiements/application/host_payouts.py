"""Payouts of the stays to their hosts: planned when the stay is paid, sent when due."""
from django.utils import timezone

from apps.paiements import host_payout_profile, payout_changes, tarifs, versements
from apps.paiements.application.payment_methods import PaiementErreur, payouts_active
from apps.paiements.application.payout_sending import envoyer_payout, synchroniser_payout
from apps.paiements.models import ProfilVersementModel, VersementModel
from apps.users import api as users

COMPTE_DESACTIVE = "Compte de l'hôte désactivé : versement suspendu tant que le compte n'est pas réactivé."
EN_ATTENTE_VALIDATION = "En attente de la double validation : deux personnes doivent l'accepter (Finance → Validations)."
REFUSE_EN_VALIDATION = "Refusé en double validation : à reprendre avec l'équipe finance."


def planifier_versement_hote(reservation):
    """Payout to the host of a paid stay (arrival + 24 h), from the booking's frozen amounts."""
    montants = tarifs.montants_de(reservation)
    VersementModel.objects.update_or_create(
        reservation_id=reservation.id,
        defaults={
            'hote_id': tarifs._annonce(reservation)['host_id'],
            'montant_brut': montants.prix_nuits + montants.frais_menage,
            'commission': montants.commission_hote,
            'montant': montants.montant_hote,
            'date_prevue': tarifs.date_versement(reservation),
            'statut': 'planifie',
        },
    )


def _versement_autorise(versement) -> bool:
    """A payout from the threshold leaves only once two people have approved it (GL-10); the worker asks for it once
    and waits. Below the threshold, or without a threshold decided, it leaves as before."""
    from apps.finance import api as finance  # local import: finance is read at the worker's pass only

    if not finance.validation_requise(versement.montant):
        return True
    statut = finance.statut_validation('versement_hote', 'versement', versement.pk)
    if statut == 'executee':
        return True
    if statut is None:
        demander_validation(versement, reason="Versement automatique à l'hôte")
    erreur = REFUSE_EN_VALIDATION if statut in ('refusee', 'echouee') else EN_ATTENTE_VALIDATION
    if versement.derniere_erreur != erreur:
        versement.derniere_erreur = erreur
        versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    return False


def demander_validation(versement: VersementModel, *, reason: str, by_id=None) -> None:
    """Asks for the approval of a payout. `by_id`: who asks, whose approval counts; None: the system, then two people
    must approve."""
    from apps.finance import api as finance  # local import: finance is read at the worker's pass only

    nom = versement.hote.get_full_name() if versement.hote else ''
    finance.demander_validation('versement_hote', objet_type='versement', objet_id=versement.pk,
                                montant=versement.montant, motif=f'{reason} {nom}'.strip(), par_id=by_id,
                                donnees={'versement_id': str(versement.pk), 'beneficiaire': nom,
                                         'reservation_id': str(versement.reservation_id)})


def autoriser_versement(donnees: dict) -> str:
    """Approval of a payout by two people: it leaves at the worker's next pass, or the team can pay it by hand."""
    versement = VersementModel.objects.get(pk=donnees['versement_id'])
    if versement.statut not in ('planifie', 'echoue'):
        raise PaiementErreur(f"Ce versement n'est plus à envoyer ({versement.get_statut_display()}).")
    versement.derniere_erreur = ''
    versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    if not payouts_active():
        return f"Versement de {versement.montant} F CFA autorisé : à payer à la main (Finance → Versements)."
    return f"Versement de {versement.montant} F CFA autorisé : il part au prochain passage du worker des paiements."


def envoyer_versements_dus() -> int:
    if not payouts_active():
        return 0  # no provider to send them
    envoyes = 0
    from apps.reservations import api as reservations  # local import: reservations depends on paiements

    dus = users.attacher(VersementModel.objects.filter(statut='planifie', date_prevue__lte=timezone.now()), 'hote')
    confirmees = reservations.ids_confirmees(v.reservation_id for v in dus)
    for versement in [v for v in dus if v.reservation_id in confirmees][:50]:
        if not (versement.hote and versement.hote.is_active):
            # Account closed or banned: the payout waits, and leaves by itself if an administrator reactivates the account
            if versement.derniere_erreur != COMPTE_DESACTIVE:
                versement.derniere_erreur = COMPTE_DESACTIVE
                versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
            continue
        if not _versement_autorise(versement):
            continue
        profil = ProfilVersementModel.objects.filter(hote_id=versement.hote_id).first()
        if not profil:
            if not versement.derniere_erreur:
                versement.derniere_erreur = "L'hôte n'a pas encore indiqué où recevoir son argent."
                versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
            continue
        if payout_changes.holds_payout(versement, host_payout_profile.HOST, versement.hote_id):
            continue
        # What the host still owes on a stay cancelled after its payout is withheld first (GL-23)
        if not versements.retenir(versement):
            continue
        envoyes += envoyer_payout(
            versement, mode=profil.operateur, numero=profil.numero, pays=profil.pays,
            email=versement.hote.email, titulaire=profil.titulaire or versement.hote.get_full_name(),
        )
    return envoyes


def synchroniser_versement(versement: VersementModel):
    synchroniser_payout(versement)
