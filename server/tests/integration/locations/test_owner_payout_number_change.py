"""Change of a vehicle owner's payout number (ADR-056): the same delay as the hosts', kept under their Kwa-Ba account."""
import datetime

import pytest
from django.core import mail
from django.utils import timezone

from apps.locations import paiement, services
from apps.locations.models import (
    CategorieVehiculeModel, LieuRemiseModel, LocationModel, PartenaireLocationModel, VersementPartenaireModel,
)
from apps.paiements import api as paiements_api
from apps.paiements import payout_changes
from apps.paiements.models import PayoutAccountChangeModel

OWNER_SPACE = '/api/v1/locations/espace-proprietaire/'
NEW_NUMBER = {'operateur_versement': 'moov_tg', 'numero_versement': '99887766'}


@pytest.fixture
def owner(make_user):
    """Yao, owner of a vehicle, paid on his Togocel number."""
    yao = make_user(first_name='Yao', last_name='Mensah')
    lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')
    p = PartenaireLocationModel.objects.create(
        nom='Yao Mensah', contact='Yao', telephone='+22890112233', compte_id=yao.pk, pays_versement='TG',
        operateur_versement='togocel', numero_versement='90112233', titulaire_mobile_money='Yao Mensah')
    p.lieux.add(lieu)
    return yao, p


@pytest.fixture
def sent(monkeypatch):
    """Payouts handed to FedaPay, by number."""
    numbers = []
    monkeypatch.setattr(paiements_api, 'fedapay_actif', lambda: True)
    monkeypatch.setattr(paiements_api, 'envoyer_payout', lambda v, **kw: numbers.append(kw['numero']) or 1)
    return numbers


def _due_payout(make_user, p):
    lieu = p.lieux.get()
    v = CategorieVehiculeModel.objects.create(nom='Yaris', gamme='citadine', places=5, proprietaire=p, prix_jour=20000)
    debut = timezone.now() - datetime.timedelta(days=3)
    loc = LocationModel.objects.create(
        voyageur_id=make_user().pk, categorie=v, formule='avec_chauffeur', lieu_prise=lieu, lieu_retour=lieu,
        debut=debut, fin=debut + datetime.timedelta(days=1), passagers=1, telephone='+22890000000', precisions='-',
        jours=1, prix_jour=20000, frais_lieux=0, prix=20000, commission=3000, statut='terminee', partenaire=p)
    return VersementPartenaireModel.objects.create(location=loc, partenaire=p, montant_brut=20000, commission=3000,
                                                   montant=17000, date_prevue=timezone.now())


def _due():
    PayoutAccountChangeModel.objects.update(effective_at=timezone.now() - datetime.timedelta(seconds=1))
    payout_changes.apply_due_changes()


def test_other_fields_apply_at_once(owner, client_for):
    yao, p = owner

    reponse = client_for(yao).patch(OWNER_SPACE, {'contact': 'Yao M.'}, format='json')

    assert reponse.status_code == 200
    p.refresh_from_db()
    assert p.contact == 'Yao M.'


def test_a_new_number_asks_for_the_password(owner, client_for):
    yao, p = owner

    reponse = client_for(yao).patch(OWNER_SPACE, {**NEW_NUMBER, 'contact': 'Yao M.'}, format='json')

    assert (reponse.status_code, reponse.data['method']) == (403, 'password')
    p.refresh_from_db()
    assert (p.numero_versement, p.contact) == ('90112233', 'Yao')


def test_a_confirmed_number_waits_while_the_rest_applies(owner, client_for, password, django_capture_on_commit_callbacks):
    yao, p = owner

    with django_capture_on_commit_callbacks(execute=True):
        reponse = client_for(yao).patch(OWNER_SPACE, {**NEW_NUMBER, 'contact': 'Yao M.', 'password': password},
                                        format='json')

    assert reponse.status_code == 202
    assert reponse.data['proprietaire']['changement_en_attente']['numero_masque'] == '99 •••• 66'
    p.refresh_from_db()
    assert (p.numero_versement, p.contact) == ('90112233', 'Yao M.')
    assert any('99 •••• 66' in m.body for m in mail.outbox if m.to == [yao.email])


def test_the_payout_waits_for_the_delay_then_goes_to_the_new_number(owner, client_for, password, make_user, sent):
    yao, p = owner
    versement = _due_payout(make_user, p)
    client_for(yao).patch(OWNER_SPACE, {**NEW_NUMBER, 'password': password}, format='json')

    services.envoyer_versements_partenaires()
    assert sent == []
    versement.refresh_from_db()
    assert 'Changement de numéro en attente' in versement.derniere_erreur

    _due()
    services.envoyer_versements_partenaires()
    assert sent == ['99887766']


def test_the_payouts_page_flags_the_owner(owner, client_for, password, make_user):
    yao, p = owner
    PartenaireLocationModel.objects.filter(pk=p.pk).update(titulaire_mobile_money='Kofi Agbo')
    _due_payout(make_user, p)
    client_for(yao).patch(OWNER_SPACE, {**NEW_NUMBER, 'password': password}, format='json')

    [row] = paiement._a_verser()

    assert row['titulaire_different'] is True and row['changement_numero_le'] is not None
