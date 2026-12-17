from django.apps import AppConfig


class LegalConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.legal'
    label = 'legal'
    verbose_name = 'Documents légaux'

    def ready(self):
        from apps.agenda.api import register_task
        from apps.users.api import register_account_deletion

        from . import account_deletion
        from .notices import send_batch

        # Announcements of a change of the terms, sent in batches by the agenda worker
        register_task(send_batch)
        register_account_deletion('legal', erase=account_deletion.erase)
