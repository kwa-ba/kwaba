"""ADR-083: which hours are the night of a return from an event."""
import pytest

from apps.transferts.night import is_night


@pytest.mark.parametrize('hour, expected', [(21, False), (22, True), (23, True), (0, True), (5, True), (6, False),
                                            (12, False)])
def test_the_night_goes_past_midnight(hour, expected):
    assert is_night(hour, start=22, end=6) is expected


@pytest.mark.parametrize('hour, expected', [(0, False), (1, True), (4, True), (5, False)])
def test_the_night_may_start_after_midnight(hour, expected):
    assert is_night(hour, start=1, end=5) is expected


def test_equal_hours_mean_no_night():
    assert not any(is_night(hour, start=22, end=22) for hour in range(24))
