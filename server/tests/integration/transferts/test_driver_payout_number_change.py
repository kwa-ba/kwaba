"""Change of a driver's payout number (ADR-088): the same delay as the hosts' and the owners' (ADR-056)."""
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.locations import paiement as rental_payments, services as rentals
from apps.locations.models import (
    LieuRemiseModel, LocationModel, PartenaireLocationModel, VersementChauffeurLocationModel,
)
from apps.paiements import api as paiements_api
from apps.paiements import payout_changes
from apps.paiements.models import PayoutAccountChangeModel
from apps.transferts import paiement, services
from apps.transferts.models import (
    AeroportModel, ChauffeurModel, TransfertModel, VersementChauffeurModel, VersementProprietaireTransfertModel,
)

SPACE = '/api/v1/transferts/espace-chauffeur/'
NEW_NUMBER = {'operateur_versement': 'moov_tg', 'numero_versement': '99887766'}


@pytest.fixture
def account(make_user):
    return make_user(first_name='Kodjo', last_name='Mensah')


@pytest.fixture
def driver(account):
    return ChauffeurModel.objects.create(
        prenom='Kodjo', nom='Mensah', telephone='+22890000001', categorie='berline', pays_versement='TG',
        operateur_versement='togocel', numero_versement='90000001', titulaire_mobile_money='Kodjo Mensah', actif=True,
        photo_validee=True, compte_id=account.pk)


@pytest.fixture
def ride(make_user, driver):
    return TransfertModel.objects.create(
        voyageur_id=make_user().pk, aeroport=AeroportModel.objects.get(pk='LFW'),
        arrivee=timezone.now() - timedelta(hours=5), numero_vol='AF1', passagers=1, bagages=1, categorie='berline',
        destination='Lomé', telephone='+22890000000', prix=10000, commission=1500, statut='termine', chauffeur=driver)


@pytest.fixture
def payout(ride, driver):
    return VersementChauffeurModel.objects.create(transfert=ride, chauffeur=driver, montant_brut=8500, commission=0,
                                                  montant=8500, date_prevue=timezone.now())


@pytest.fixture
def sent(monkeypatch):
    """Payouts handed to the provider, by number."""
    numbers = []
    monkeypatch.setattr(paiements_api, 'fedapay_actif', lambda: True)
    monkeypatch.setattr(paiements_api, 'envoyer_payout', lambda v, **kw: numbers.append(kw['numero']) or 1)
    return numbers


@pytest.fixture
def change(account, client_for, password):
    """Asks for the new number, confirmed with the password."""
    return lambda **fields: client_for(account).patch(SPACE, {**NEW_NUMBER, 'password': password, **fields}, format='json')


def test_a_new_number_asks_for_the_password(account, driver, client_for):
    answer = client_for(account).patch(SPACE, {**NEW_NUMBER, 'quartier': 'Agoè'}, format='json')

    assert (answer.status_code, answer.data['method']) == (403, 'password')
    driver.refresh_from_db()
    assert (driver.numero_versement, driver.quartier) == ('90000001', '')


def test_the_other_fields_apply_at_once(account, driver, client_for):
    assert client_for(account).patch(SPACE, {'quartier': 'Agoè'}, format='json').status_code == 200
    driver.refresh_from_db()
    assert driver.quartier == 'Agoè'


def test_a_confirmed_number_waits_and_is_announced(account, driver, change, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        answer = change(quartier='Agoè')

    assert answer.status_code == 202
    assert answer.data['chauffeur']['changement_en_attente']['numero_masque'] == '99 •••• 66'
    driver.refresh_from_db()
    assert (driver.numero_versement, driver.quartier) == ('90000001', 'Agoè')
    assert any('99 •••• 66' in m.body for m in mail.outbox if m.to == [account.email])


def test_the_payout_waits_then_goes_to_the_new_number(payout, change, sent):
    change()

    services.envoyer_versements_chauffeurs()
    assert sent == []
    payout.refresh_from_db()
    assert 'Changement de numéro en attente' in payout.derniere_erreur
    assert 'Changement de numéro en attente' in paiement.PRODUIT_PAYE.payable(payout.pk).blocked  # by hand too
    [row] = paiement.PRODUIT_PAYE.a_verser()
    assert row['changement_numero_le'] is not None and row['titulaire_different'] is False

    PayoutAccountChangeModel.objects.update(effective_at=timezone.now() - timedelta(seconds=1))
    payout_changes.apply_due_changes()
    services.envoyer_versements_chauffeurs()
    assert sent == ['99887766']


def test_the_payout_of_a_rental_waits_too(driver, change, sent, make_user):
    lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')
    start = timezone.now() - timedelta(days=3)
    rental = LocationModel.objects.create(
        voyageur_id=make_user().pk, formule='chauffeur_seul', lieu_prise=lieu, lieu_retour=lieu, debut=start,
        fin=start + timedelta(days=1), passagers=1, telephone='+22890000000', precisions='-', jours=1, prix_jour=7000,
        frais_lieux=0, prix=7000, commission=1000, statut='terminee', chauffeur_partenaire_id=driver.pk)
    payout = VersementChauffeurLocationModel.objects.create(
        location=rental, chauffeur_id=driver.pk, montant_brut=6000, commission=0, montant=6000,
        date_prevue=timezone.now())
    change()

    rentals.envoyer_versements_partenaires()

    assert sent == []
    assert 'Changement de numéro en attente' in rental_payments.PRODUIT_PAYE.payable(payout.pk).blocked


def test_the_part_of_the_owner_waits_for_their_own_change(ride, make_user, sent):
    yao = make_user()
    owner = PartenaireLocationModel.objects.create(
        nom='Yao', contact='Yao', telephone='+22890112233', compte_id=yao.pk, pays_versement='TG',
        operateur_versement='togocel', numero_versement='90112233', titulaire_mobile_money='Yao')
    payout = VersementProprietaireTransfertModel.objects.create(
        transfert=ride, proprietaire_id=owner.pk, montant_brut=5000, commission=0, montant=5000,
        date_prevue=timezone.now())
    current = paiements_api.PayoutAccount('TG', 'togocel', '90112233', 'Yao')
    paiements_api.request_payout_change('loueur', yao.pk, yao.pk, current,
                                        paiements_api.PayoutAccount('TG', 'moov_tg', '99887766', 'Yao'))

    services.envoyer_versements_proprietaires()

    assert sent == []
    assert 'Changement de numéro en attente' in paiement.PRODUIT_PAYE.payable(payout.pk).blocked
