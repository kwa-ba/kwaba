"""Life cycle of a booking's money, one file per use case (ADR-075).

The providers are behind the contracts of `ports`, registered in `providers`: nothing here names one.

    "pending" booking (dates held 30 min)
        → successful payment → "confirmed" booking + payout scheduled (arrival + 24 h)
        → the worker (manage.py traiter_paiements) sends the payout to the host when due
    cancellation → refund of the traveller according to the scale, payout reduced or cancelled

Golden rule: never trust the browser nor the content of a webhook. The status of a
transaction is always read again at the provider before acting.
"""
