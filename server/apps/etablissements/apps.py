from django.apps import AppConfig


class EtablissementsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.etablissements'
    label = 'etablissements'
    verbose_name = 'Établissements'

    def ready(self):
        from apps.hebergements.api import enregistrer_delegation
        from apps.users.api import register_account_deletion

        from . import services

        register_account_deletion('etablissements', erase=services.effacer_compte)
        # The team acts on the holder's listings as its role allows (ADR-051, lot 1b)
        enregistrer_delegation(services.delegation)
