from django.apps import AppConfig


class EtablissementsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.etablissements'
    label = 'etablissements'
    verbose_name = 'Établissements'

    def ready(self):
        from apps.users.api import register_account_deletion

        from . import services

        register_account_deletion('etablissements', erase=services.effacer_compte)
