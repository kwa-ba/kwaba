"""Django checks of the security settings: run by `manage.py check` and every `migrate`, hence every deployment."""
from django.conf import settings
from django.core import checks

from config.environment import is_production


@checks.register()
def limits_are_on_in_production(app_configs=None, **kwargs):
    """LIMITES_ACTIVES can only be switched off for a load test, never on the real site."""
    if settings.LIMITES_ACTIVES or not is_production():
        return []
    return [checks.Error('LIMITES_ACTIVES=False en production : connexion, codes et inscriptions sans limite d\'essais.',
                         id='securite.E001', hint='Retirer LIMITES_ACTIVES du fichier .env (True par défaut).')]
