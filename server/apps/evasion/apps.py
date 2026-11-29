from django.apps import AppConfig


class EvasionConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.evasion'
    label = 'evasion'

    def ready(self):
        from apps.hebergements.api import Collection, register_collection

        from . import api, collection

        # Seaside collection of the listing search: GET /api/v1/hebergements/?collection=seaside
        register_collection(collection.NAME, Collection(is_open=api.is_active, listing_ids=collection.listing_ids))
