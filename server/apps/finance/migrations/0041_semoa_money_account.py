# Money account of Semoa, the main payment provider (ADR-084). Created INACTIVE: an account in use must be reconciled every
# day, so a super administrator opens it in the back-office when Semoa is switched on. Number 554 by analogy with
# FedaPay, to be confirmed by the chartered accountant before the production.
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0040_event_return_guarantee'),
    ]

    operations = [
        migrations.RunSQL(
            "INSERT INTO finance_compte_argent (code, libelle, type, compte_syscohada, actif) "
            "VALUES ('SEMOA', 'Compte marchand Semoa', 'prestataire_paiement', '554', false)",
            "DELETE FROM finance_compte_argent WHERE code = 'SEMOA'",
        ),
    ]
