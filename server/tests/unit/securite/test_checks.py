"""The deployment stops if a security setting is off on the real site."""
import pytest

from shared.securite.checks import limits_are_on_in_production


@pytest.mark.parametrize('site, active, errors', [
    ('https://kwa-ba.com', True, []),
    ('https://kwa-ba.com', False, ['securite.E001']),
    ('https://preprod.kwa-ba.com', False, [])])  # load test
def test_the_limits_stay_on_in_production(settings, site, active, errors):
    settings.FRONTEND_URL, settings.LIMITES_ACTIVES = site, active
    assert [e.id for e in limits_are_on_in_production()] == errors
