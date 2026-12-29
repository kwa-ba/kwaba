"""Django checks (`manage.py check`, and every `migrate`, hence every deployment): outside development, a booking is
never confirmed without the money (recette of 19 November 2026, DEV-L3; decision D1, ADR-033). PAIEMENT_HORS_LIGNE
confirms a booking without any payment when no provider is configured: useful in development, it would give stays away
for free on kwa-ba.com, and the preprod goes through the FedaPay sandbox, so the deployment stops."""
from django.conf import settings
from django.core import checks

from apps.paiements.infrastructure.providers.semoa.http_client import missing_settings
from config.environment import is_production

SEMOA_MODES = ('off', 'sandbox', 'live')


@checks.register()
def aucune_confirmation_sans_paiement_en_production(app_configs=None, **kwargs):
    if not settings.DEBUG and settings.PAIEMENT_HORS_LIGNE:
        return [checks.Error(
            'PAIEMENT_HORS_LIGNE est actif hors développement : une réservation serait confirmée sans paiement.',
            id='paiements.E001',
            hint='Retirer PAIEMENT_HORS_LIGNE du fichier .env (sa valeur par défaut y est False). La préprod passe par '
                 'la sandbox FedaPay (ADR-033).')]
    return []


@checks.register()
def semoa_mode_matches_the_installation(app_configs=None, **kwargs):
    """The same image runs everywhere: only the settings keep the sandbox out of the production, and real payments out
    of the tests (ADR-084)."""
    mode, url = settings.SEMOA['MODE'], settings.SEMOA['API_URL']
    if mode == 'off':
        return []
    if mode not in SEMOA_MODES:
        return [checks.Error(f"SEMOA_MODE vaut « {mode} » : off, sandbox ou live attendu.", id='paiements.E002')]
    errors = []
    if missing := missing_settings():
        names = ', '.join(f'SEMOA_{name}' for name in missing)
        errors.append(checks.Error(f'SEMOA_MODE={mode}, mais il manque : {names}.', id='paiements.E003'))
    if mode == 'sandbox' and is_production():
        errors.append(checks.Error('SEMOA_MODE=sandbox en production : des paiements fictifs confirmeraient de vraies '
                                   'réservations.', id='paiements.E004'))
    if mode == 'live' and not is_production():
        errors.append(checks.Error('SEMOA_MODE=live hors production : un test débiterait de vrais clients.',
                                   id='paiements.E005'))
    if url and (not url.startswith('https://') or ('sandbox' in url) != (mode == 'sandbox')):
        errors.append(checks.Error(f'SEMOA_API_URL ne correspond pas à SEMOA_MODE={mode} : adresse https attendue, '
                                   'avec « sandbox » en sandbox seulement.', id='paiements.E006'))
    return errors


@checks.register()
def provider_environments_match_the_installation(app_configs=None, **kwargs):
    """FedaPay and PayPal, like Semoa: an unknown value would silently mean sandbox, and a sandbox left on at the
    opening would confirm real bookings with fictitious payments."""
    errors = []
    for name, provider, key in (('FEDAPAY', settings.FEDAPAY, 'SECRET_KEY'), ('PAYPAL', settings.PAYPAL, 'CLIENT_ID')):
        environment = provider['ENV']
        if environment not in ('sandbox', 'live'):
            errors.append(checks.Error(f'{name}_ENV vaut « {environment} » : sandbox ou live attendu.',
                                       id='paiements.E007'))
        elif not provider[key]:
            continue
        elif environment == 'sandbox' and is_production() and not settings.PRELANCEMENT:
            errors.append(checks.Error(f'{name}_ENV=sandbox en production ouverte : des paiements fictifs '
                                       'confirmeraient de vraies réservations.', id='paiements.E008'))
        elif environment == 'live' and not is_production():
            errors.append(checks.Error(f'{name}_ENV=live hors production : un test débiterait de vrais clients.',
                                       id='paiements.E009'))
    return errors
