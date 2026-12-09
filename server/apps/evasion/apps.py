from django.apps import AppConfig


class EvasionConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.evasion'
    label = 'evasion'

    def ready(self):
        from apps.evasion import api
        from apps.evasion.infrastructure import listing_changes, visit_checks
        from apps.evasion.infrastructure.search import evasion_collection, seaside_collection
        from apps.hebergements.api import Collection, register_collection

        # Seaside collection of the listing search: GET /api/v1/hebergements/?collection=seaside
        register_collection(seaside_collection.NAME,
                            Collection(is_open=api.is_active, listing_ids=seaside_collection.listing_ids))
        # Every collection, its zones and its filterable fields (ADR-061)
        register_collection(evasion_collection.NAME,
                            Collection(is_open=api.is_active, listing_ids=evasion_collection.listing_ids))
        # The agent checks the offers at the visit (ADR-060); a changed listing puts its offers to review
        visit_checks.register()
        listing_changes.register()
