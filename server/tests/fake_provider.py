"""A payment provider that moves no money, to test the payments without FedaPay nor PayPal (ADR-075). It lives in the
tests, so it never reaches production. A test tells it how to behave, then looks at what it was asked."""
from apps.paiements.application.ports import (
    CollectionState, CollectionStatus, ProviderError, StartedCollection, TransferState, TransferStatus,
)
from apps.paiements.application.providers import Configuration, Provider

NAME = 'fake'


class FakeCollection:
    def __init__(self):
        self.active = True
        self.unreachable = False
        self.state = CollectionState(CollectionStatus.WAITING)
        self.requests = []

    def is_active(self):
        return self.active

    def start(self, request):
        self._answer()
        self.requests.append(request)
        return StartedCollection(f'C{len(self.requests)}', f'https://pay.test/C{len(self.requests)}')

    def read(self, transaction_id, *, amount, amount_eur):
        self._answer()
        return self.state

    def _answer(self):
        if self.unreachable:
            raise ProviderError('unreachable')


class FakePayouts:
    """Keeps each payout with its status, so that a test counts how many times money really left."""

    def __init__(self):
        self.active = True
        self.payouts = {}
        self.lost_answers = 0  # next starts that take place but whose answer never comes back

    def is_active(self):
        return self.active

    def create(self, *, amount, operator, beneficiary):
        payout_id = f'P{len(self.payouts) + 1}'
        self.payouts[payout_id] = {'status': TransferStatus.NOT_STARTED, 'amount': amount, 'operator': operator,
                                   'number': beneficiary.number}
        return payout_id

    def start(self, payout_id):
        self.payouts[payout_id]['status'] = TransferStatus.IN_PROGRESS
        if self.lost_answers:
            self.lost_answers -= 1
            raise ProviderError('timeout')

    def read(self, payout_id):
        return TransferState(self.payouts[payout_id]['status'], payout_id)

    def settle(self, payout_id, status):
        self.payouts[payout_id]['status'] = status

    @property
    def sent_amounts(self):
        """Amounts that left, or are leaving."""
        return [p['amount'] for p in self.payouts.values()
                if p['status'] in (TransferStatus.IN_PROGRESS, TransferStatus.SENT)]


class FakeRefunds:
    def __init__(self):
        self.active = True
        self.status = TransferStatus.IN_PROGRESS
        self.requests = {}

    def is_active(self):
        return self.active

    def refund(self, request):
        self.requests[request.refund_id] = request
        return TransferState(self.status, f'R{len(self.requests)}')

    def read(self, refund_id):
        return TransferState(self.status, refund_id)


def fake_provider(*, name=NAME, refunds_by_itself=False, refunds_by_hand=False, default_payouts=True):
    return Provider(name=name, label=name.capitalize(), methods=('mobile_money',), collection=FakeCollection(),
                    configuration=lambda: Configuration('sandbox'),
                    payouts=FakePayouts(), refunds=FakeRefunds() if refunds_by_itself else None,
                    refunds_by_hand=refunds_by_hand, default_payouts=default_payouts)
