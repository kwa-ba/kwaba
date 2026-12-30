"""Orders of tickets paid online (ADR-092): the product registered in paiements, its start, its refunds."""
import logging
from dataclasses import dataclass

from apps.billetterie.domain import orders
from apps.billetterie.domain.entities import CANCELLED
from apps.billetterie.domain.orders import Order
from apps.paiements import api as paiements

from .container import event_service, order_service

logger = logging.getLogger(__name__)

TYPE = 'billet'
TOO_LATE = "Paiement reçu après le délai, places déjà reprises"
TWICE = "Paiement reçu en double"
STATES = {'en_attente': 'waiting', 'reussi': 'paid', 'echoue': 'failed', 'annule': 'failed'}


@dataclass(frozen=True)
class Buyer:
    """The payer as the payments see them: someone without an account."""
    first_name: str = ''
    last_name: str = ''
    email: str = ''
    phone: str = ''
    language: str = 'fr'
    pk: None = None

    def get_full_name(self) -> str:
        return f'{self.first_name} {self.last_name}'.strip()


def reference(order_id) -> str:
    return f'BIL-{str(order_id)[:6].upper()}'


def _buyer(order: Order) -> Buyer:
    first, _, last = order.name.partition(' ')
    return Buyer(first, last, order.email, order.phone, order.language)


def _describe(order_id) -> dict:
    order = order_service().of_id(order_id)
    if order is None:
        # Unpaid, erased after two days with the details of its buyer: its payments stay listed
        return {'payeur': Buyer(), 'reference': reference(order_id), 'libelle': 'Billets (commande effacée)', 'moyen': ''}
    event = event_service().get(order.event_id)
    return {'payeur': _buyer(order), 'reference': reference(order.id), 'moyen': '',
            'libelle': f"{order.quantity} billet{'s' if order.quantity > 1 else ''} pour {event.title}"}


def _received(payment) -> None:
    """In the transaction of the payment: the tickets are created with it, or the money goes back."""
    order = order_service().of_id(payment.billet_id)
    order = order and order_service().confirm(order.token, payment.transaction_id)
    if order is None:
        paiements.rembourser(payment, payment.montant, TOO_LATE)
    elif order.payment_reference != payment.transaction_id:
        # Compared under the lock of the event: of two payments that succeed together, only one buys the order
        paiements.rembourser(payment, payment.montant, TWICE)
    elif order.status == orders.REFUND_DUE:
        paiements.rembourser(payment, payment.montant, TOO_LATE)


def start(token: str, method: str) -> str | None:
    """Address of the payment page; None if the order does not exist. Raises OrderRefused, PaiementErreur."""
    order = order_service().payable(token)
    if order is None:
        return None
    # A first payment may have just succeeded, its notification still on its way
    if paiements.synchroniser_dernier_paiement(TYPE, order.id):
        order = order_service().payable(token)
    return paiements.creer_paiement(
        type_objet=TYPE, objet_id=order.id, montant=order.total, moyen=method, voyageur=_buyer(order),
        pay_before=order.expires_at, description=f"Kwa-Ba {reference(order.id)}, {_describe(order.id)['libelle']}",
        url_retour=paiements.return_address(f"{'/en' if order.language == 'en' else ''}/evenements/commande/{order.token}"))


def check(token: str) -> Order | None:
    """Back from the payment page: the last payment is read again at its provider."""
    order = order_service().get(token)
    if order and paiements.synchroniser_dernier_paiement(TYPE, order.id):
        order = order_service().get(token)
    return order


def state(order: Order) -> dict:
    """{payment: waiting, paid, failed or None; refund: waiting, sent or None}"""
    if not order.total:
        return {'payment': None, 'refund': None}
    found = paiements.etats_paiement(TYPE, [order.id])[order.id]
    refund = found['remboursement'] if order.status == orders.REFUND_DUE else None
    return {'payment': STATES.get(found['paiement']),
            'refund': refund and ('sent' if refund['statut'] == 'envoye' else 'waiting')}


def _reason(order: Order) -> str:
    if order.refund_asked_at:
        return "Changement de jour : remboursement demandé par l'acheteur"
    return 'Événement annulé' if event_service().get(order.event_id).status == CANCELLED else TOO_LATE


def refund_due() -> int:
    """Pass of the worker: gives back the money of the orders to refund. Repeated: nothing more leaves."""
    waiting = {order.id: order for order in order_service().to_refund()}
    refunded = 0
    for order_id in paiements.unrefunded(TYPE, waiting):
        try:
            refunded += paiements.refund_in_full(TYPE, order_id, _reason(waiting[order_id]))
        except Exception:
            logger.exception('Remboursement de la commande %s impossible (nouvel essai à la prochaine passe)', order_id)
    return refunded


# No commission is decided yet for the tickets: the money is counted as collected, never as a revenue
PRODUCT = paiements.ProduitPaye(type=TYPE, decrire=_describe, paiement_recu=_received, revenu=lambda ids: {},
                                payer_has_account=False)
