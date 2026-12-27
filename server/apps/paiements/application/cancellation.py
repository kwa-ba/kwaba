"""Money of a cancelled stay: the traveller's refund and what becomes of the host's payout."""
from apps.paiements import grand_livre, tarifs, versements
from apps.paiements.application.refunds import rembourser
from apps.paiements.models import PaiementModel, VersementModel


def annuler_paiement_reservation(reservation, par: str) -> int:
    """Money of a cancelled stay: the traveller's refund according to the scale, the host's payout reduced or
    cancelled. `par`: voyageur, hote or plateforme. Returns the amount refunded (0 if never paid)."""
    paiement = PaiementModel.objects.filter(reservation_id=reservation.id, statut='reussi').order_by('cree_le').first()
    if not paiement:
        return 0
    montants = tarifs.montants_de(reservation)
    if par == 'voyageur':
        bareme = tarifs.bareme_voyageur(montants, reservation)
        motif = "Annulation par le voyageur"
    else:
        bareme = tarifs.full_refund(montants)
        motif = "Annulation par l'hôte" if par == 'hote' else "Annulation par Kwa-Ba"

    versement = VersementModel.objects.select_for_update().filter(reservation_id=reservation.id).first()
    if versement and versement.statut in ('planifie', 'echoue'):
        # What it withheld for an older recovery goes back to it, withheld again on the payout that really leaves
        versements.liberer_retenues(versement)
        if bareme.nuits_retenues:
            versement.montant_brut = bareme.nuits_retenues
            versement.commission = bareme.commission_hote
            versement.montant = bareme.montant_hote
            versement.statut = 'planifie'
        else:
            versement.statut = 'annule'
        versement.save()
    elif versement and versement.statut in ('en_cours', 'envoye'):
        # Paid (or being paid) before the cancellation: the host's next payouts give it back (GL-23, FF-04)
        versements.ouvrir_recuperation(versement, bareme.montant_hote if bareme.nuits_retenues else 0,
                                       motif=f"{motif} après le versement ({reservation.reference})")

    # Ledger: what is given back leaves the host's money and the fees, then is owed to the traveller (rembourser)
    grand_livre.annulation_sejour(reservation, paiement, bareme,
                                  commission_constatee=bool(getattr(reservation, 'commission_constatee_le', None)))
    rembourser(paiement, bareme.rembourse_voyageur, motif)
    return bareme.rembourse_voyageur
