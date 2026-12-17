from django.apps import AppConfig


class LocationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.locations'
    label = 'locations'
    verbose_name = 'Location de voitures'

    def ready(self):
        from apps.documents.api import enregistrer
        from apps.legal.api import TERMS_OF_SALE, declare_cited_article
        from apps.paiements.api import enregistrer_produit, register_payout_beneficiary
        from apps.users.api import register_account_deletion

        from . import account_deletion, owner_payout_account
        from .cautions import CGV_CAUTION
        from .documents import PRODUIT
        from .paiement import PRODUIT_PAYE

        enregistrer(PRODUIT)
        # A new payout number of an owner, once its delay is over (ADR-056)
        register_payout_beneficiary(owner_payout_account.OWNER, owner_payout_account.apply_owner_account)
        enregistrer_produit(PRODUIT_PAYE)
        # Account deletion (ADR-039)
        register_account_deletion('locations', blockers=account_deletion.blockers, erase=account_deletion.erase)
        # Written on every deposit withholding: a version of the terms of sale without it is refused (ADR-067)
        declare_cited_article(TERMS_OF_SALE, CGV_CAUTION, 'retenue sur la caution d\'une location')
