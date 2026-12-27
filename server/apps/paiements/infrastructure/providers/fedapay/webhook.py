"""Events FedaPay sends. Only the id they carry is used: the object is read again at FedaPay."""
from apps.paiements.application.webhook import collection_changed, payout_changed

from .adapter import FEDAPAY


def handle_event(event: dict) -> None:
    name = str(event.get('name', ''))
    object_id = str((event.get('entity') or {}).get('id', ''))
    if not object_id:
        return
    if name.startswith('transaction.'):
        collection_changed(FEDAPAY.name, object_id)
    elif name.startswith('payout.'):
        payout_changed(FEDAPAY.name, object_id)
