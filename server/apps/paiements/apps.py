from django.apps import AppConfig


class PaiementsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.paiements'
    label = 'paiements'
    verbose_name = 'Paiements'

    def ready(self):
        from apps.finance.api import declarer_operation
        from apps.users.api import register_account_deletion

        from . import account_deletion
        from . import checks  # noqa: F401  (paiements.E001 to E006: payment settings that would stop a deployment)
        from .application.host_payouts import autoriser_versement
        from .application.providers import register
        from .infrastructure.providers.fedapay.adapter import FEDAPAY
        from .infrastructure.providers.paypal.adapter import PAYPAL
        from .infrastructure.providers.semoa.adapter import SEMOA

        # When several active providers collect the same method, the first one does (ADR-084)
        for provider in (SEMOA, FEDAPAY, PAYPAL):
            register(provider)

        # A payout to a host from the threshold waits for two people (GL-10)
        declarer_operation('versement_hote', "Versement à l'hôte", autoriser_versement)
        # Account deletion (ADR-039)
        register_account_deletion('paiements', blockers=account_deletion.blockers, erase=account_deletion.erase)
        # Change of payout number (ADR-056): hosts are paid here, and "it was not me" freezes any waiting change
        from apps.users.api import register_compromise_handler

        from . import host_payout_profile, payout_changes
        payout_changes.register_payout_beneficiary(host_payout_profile.HOST, host_payout_profile.save_host_account)
        register_compromise_handler('paiements', payout_changes.freeze_account_changes)
