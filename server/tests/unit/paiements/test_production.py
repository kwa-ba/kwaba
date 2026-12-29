"""Recette DEV-L3, decision D1 (ADR-033): the payment simulation (PAIEMENT_HORS_LIGNE) is only for development."""
import pytest

from apps.paiements.checks import (
    aucune_confirmation_sans_paiement_en_production, provider_environments_match_the_installation,
    semoa_mode_matches_the_installation,
)
from config.settings import _env_bool
from tests.fake_semoa import SETTINGS as SEMOA_SETTINGS


def test_the_simulation_is_off_by_default_outside_development(monkeypatch):
    monkeypatch.delenv('PAIEMENT_HORS_LIGNE', raising=False)
    # settings.py: PAIEMENT_HORS_LIGNE = _env_bool('PAIEMENT_HORS_LIGNE', str(DEBUG))
    assert _env_bool('PAIEMENT_HORS_LIGNE', str(False)) is False
    assert _env_bool('PAIEMENT_HORS_LIGNE', str(True)) is True


def test_the_deployment_stops_if_it_is_on_outside_development(settings):
    settings.DEBUG, settings.PAIEMENT_HORS_LIGNE = False, True
    assert [e.id for e in aucune_confirmation_sans_paiement_en_production()] == ['paiements.E001']

    settings.PAIEMENT_HORS_LIGNE = False
    assert aucune_confirmation_sans_paiement_en_production() == []


def test_the_preprod_no_longer_simulates_payments(settings):
    """Decision D1 (ADR-033): the preprod goes through the FedaPay sandbox, like the production."""
    settings.DEBUG, settings.PAIEMENT_HORS_LIGNE = False, True
    settings.FRONTEND_URL = 'https://preprod.kwa-ba.com'
    assert [e.id for e in aucune_confirmation_sans_paiement_en_production()] == ['paiements.E001']


def test_development_may_simulate_payments(settings):
    settings.DEBUG, settings.PAIEMENT_HORS_LIGNE = True, True
    assert aucune_confirmation_sans_paiement_en_production() == []


# --- Semoa: the same image everywhere, only the settings differ (ADR-084) ------------------------------------------------

PREPROD, PRODUCTION = 'https://preprod.kwa-ba.com', 'https://kwa-ba.com'
LIVE = {**SEMOA_SETTINGS, 'MODE': 'live', 'API_URL': 'https://api.semoa.test/v3'}


@pytest.mark.parametrize('site, semoa, errors', [
    (PRODUCTION, dict.fromkeys(SEMOA_SETTINGS, '') | {'MODE': 'off'}, []),
    (PREPROD, SEMOA_SETTINGS, []),
    (PRODUCTION, LIVE, []),
    (PREPROD, {**SEMOA_SETTINGS, 'MODE': 'true'}, ['paiements.E002']),
    (PREPROD, {**SEMOA_SETTINGS, 'PASSWORD': '', 'API_URL': ''}, ['paiements.E003']),
    (PRODUCTION, SEMOA_SETTINGS, ['paiements.E004']),
    (PREPROD, LIVE, ['paiements.E005']),
    (PREPROD, {**SEMOA_SETTINGS, 'API_URL': LIVE['API_URL']}, ['paiements.E006']),
    (PRODUCTION, {**LIVE, 'API_URL': SEMOA_SETTINGS['API_URL']}, ['paiements.E006']),
    (PREPROD, {**SEMOA_SETTINGS, 'API_URL': 'http://api.semoa.test/sandbox-v3'}, ['paiements.E006'])])
def test_a_semoa_mode_that_does_not_fit_the_installation_stops_the_deployment(settings, site, semoa, errors):
    settings.FRONTEND_URL, settings.SEMOA = site, semoa
    assert [e.id for e in semoa_mode_matches_the_installation()] == errors


def test_the_missing_settings_are_named(settings):
    settings.FRONTEND_URL, settings.SEMOA = PREPROD, {**SEMOA_SETTINGS, 'PASSWORD': '', 'API_KEY': ''}
    assert 'SEMOA_PASSWORD, SEMOA_API_KEY' in semoa_mode_matches_the_installation()[0].msg


# --- FedaPay and PayPal ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('site, prelaunch, environment, key, errors', [
    (PRODUCTION, True, 'sandbox', 'key', []),  # before the opening, nothing is sold
    (PRODUCTION, False, 'sandbox', 'key', ['paiements.E008'] * 2),
    (PRODUCTION, False, 'sandbox', '', []),  # provider not configured
    (PRODUCTION, False, 'live', 'key', []),
    (PREPROD, False, 'sandbox', 'key', []),
    (PREPROD, False, 'live', 'key', ['paiements.E009'] * 2),
    (PREPROD, False, 'Live', '', ['paiements.E007'] * 2)])
def test_a_provider_environment_that_does_not_fit_stops_the_deployment(settings, site, prelaunch, environment, key,
                                                                       errors):
    settings.FRONTEND_URL, settings.PRELANCEMENT = site, prelaunch
    settings.FEDAPAY = {**settings.FEDAPAY, 'ENV': environment, 'SECRET_KEY': key}
    settings.PAYPAL = {**settings.PAYPAL, 'ENV': environment, 'CLIENT_ID': key}
    assert [e.id for e in provider_environments_match_the_installation()] == errors
