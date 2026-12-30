from django.apps import AppConfig


class BilletterieConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.billetterie'
    label = 'billetterie'

    def ready(self):
        from apps.paiements.api import enregistrer_produit

        from .infrastructure.payment import PRODUCT

        enregistrer_produit(PRODUCT)
