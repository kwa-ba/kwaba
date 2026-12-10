from django.apps import AppConfig


class TerrainConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.terrain'
    label = 'terrain'
    verbose_name = 'Espace agent de terrain'

    def ready(self):
        from apps.agenda.api import register_task

        from .rappels import rappel_du_matin

        # Morning reminder of the agents, run by the agenda worker
        register_task(rappel_du_matin)
