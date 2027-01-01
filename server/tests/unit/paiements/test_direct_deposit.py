"""Amount of the deposit handed directly to the host (ADR-095, ADR-096)."""
from dataclasses import replace

import pytest

from apps.paiements.direct_deposit import DirectDepositScale, amount

SCALE = DirectDepositScale(rate_proposed=10, rate_max=40, minimum=5_000, rounding=500, ceiling_nights=1, ceiling=50_000,
                           return_hours=48, host_claim_hours=48, customer_reply_hours=72, contest_days=7)


@pytest.mark.parametrize('nights_price, nights, rate, expected', [
    (60_000, 3, 10, 6_000),
    (77_777, 3, 10, 7_500),
    (60_000, 3, 40, 20_000),
    (100_000, 3, 40, 33_000),
    (600_000, 4, 40, 50_000),
    (45_000, 3, 10, 0),
    (4_000, 1, 40, 0),
], ids=['rate', 'rounded-down', 'capped-by-one-night', 'rounded-after-the-cap', 'absolute-ceiling', 'below-minimum',
        'night-below-minimum'])
def test_amount(nights_price, nights, rate, expected):
    assert amount(nights_price, nights, rate, SCALE) == expected


def test_the_cap_in_nights_can_be_lifted():
    assert amount(60_000, 3, 40, replace(SCALE, ceiling_nights=0)) == 24_000
