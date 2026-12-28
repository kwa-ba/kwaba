"""seed_finance_demo: months of stays through the real flows for the preprod, the ledger sound afterwards, and refused
on the production domain."""
from io import StringIO
from unittest import mock

import pytest
import requests
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.finance import api as finance
from apps.finance.models import MouvementModel
from apps.paiements.models import PaiementModel, VersementModel
from tests.fake_semoa import SETTINGS as SEMOA_SETTINGS


@pytest.fixture(autouse=True)
def _paypal_eteint(_paypal_au_grand_livre):
    """The ledger as at launch: PayPal off (finance 0006), FedaPay the only money account to reconcile."""
    from apps.finance.models import CompteArgentModel, MoyenPaiementModel

    CompteArgentModel.objects.filter(code='PAYPAL').update(actif=False)
    MoyenPaiementModel.objects.filter(code='PAYPAL').update(actif=False)


@pytest.fixture(autouse=True)
def _reglages(settings):
    settings.FEDAPAY = {'SECRET_KEY': '', 'ENV': 'sandbox', 'WEBHOOK_SECRET': 'whsec_test', 'EXPIRATION_MINUTES': 30}
    settings.FRONTEND_URL = 'https://preprod.kwa-ba.com'


def test_months_of_stays_go_through_the_real_flows_and_leave_sound_books(settings, monkeypatch):
    # Semoa switched on, as in the preprod: the demo never calls its sandbox
    settings.SEMOA = SEMOA_SETTINGS
    monkeypatch.setattr(requests, 'request', mock.Mock(side_effect=AssertionError('network call')))
    sortie = StringIO()
    call_command('seed_finance_demo', mois=2, par_jour=2, graine=7, stdout=sortie)

    assert not PaiementModel.objects.filter(prestataire='semoa').exists()
    assert 'lignes ajoutées au grand livre' in sortie.getvalue()
    payes = PaiementModel.objects.filter(statut='reussi', transaction_id__startswith='demo-')
    assert payes.count() >= 20
    # The lines fall in their months: at least two accounting months
    assert MouvementModel.objects.values('periode').distinct().count() >= 2
    # Arrivals recorded (commission becomes revenue) and payouts sent to the host (T09)
    assert MouvementModel.objects.filter(nature_id__in=['R02', 'R03']).exists()
    assert VersementModel.objects.filter(statut='envoye').exists()
    assert MouvementModel.objects.filter(nature_id='T09').exists()
    # Every finished day reconciled with FedaPay (GL-12), green, the real fees written (D01): every invariant holds,
    # I5 (a reconciled day with a zero gap, every day) included
    assert 'Journées en écart' not in sortie.getvalue(), sortie.getvalue()
    assert MouvementModel.objects.filter(nature_id='D01').exists()
    # Expenses with their evidence (GL-15): written, or waiting for a second person from 50 000 F
    from apps.finance.models import DepenseModel
    assert DepenseModel.objects.filter(statut='ecrite').exists()
    assert DepenseModel.objects.filter(statut='en_attente', montant__gte=50_000).exists()
    # The associates' parts of the capital, the allocations to the guarantee fund and a loss it covers (GL-16, GL-17)
    from apps.finance.models import SinistreModel
    assert sum(a['capital_souscrit'] for a in finance.associes()) == 500_000
    assert MouvementModel.objects.filter(nature_id='G01', compte_argent_id='GARANTIE').exists()
    assert SinistreModel.objects.filter(statut='impute').exists()
    anomalies = {i['invariant']: i['anomalies'] for i in finance.controle_invariants()}
    assert anomalies == {k: 0 for k in anomalies}
    aujourdhui = timezone.localdate()
    assert finance.balance(aujourdhui.replace(month=1, day=1), aujourdhui)['equilibree']


def test_it_is_refused_in_production(settings):
    settings.FRONTEND_URL = 'https://kwa-ba.com'
    with pytest.raises(CommandError, match='production'):
        call_command('seed_finance_demo', mois=1, stdout=StringIO())


def test_the_demo_expenses_alone_each_with_its_evidence():
    sortie = StringIO()
    call_command('seed_finance_demo', mois=1, depenses_seulement=True, graine=3, stdout=sortie)

    from apps.documents.models import JustificatifCautionModel
    from apps.finance.models import DepenseModel
    # Five expenses of the month, and the D04 loss of last month (no revenue yet: the fund has nothing to cover it)
    assert DepenseModel.objects.count() == 6
    assert JustificatifCautionModel.objects.filter(objet_type='depense').count() == 6
    assert 'Fonds de garantie' in sortie.getvalue()
    assert not PaiementModel.objects.exists()
