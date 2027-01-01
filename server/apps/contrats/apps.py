from django.apps import AppConfig


class ContratsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.contrats'
    verbose_name = 'Contrats et signature électronique'

    def ready(self):
        from apps.users.api import register_account_deletion

        from . import account_deletion

        # Account deletion (ADR-039)
        register_account_deletion('contrats', erase=account_deletion.erase)
