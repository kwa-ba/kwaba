import re

import pytest
from django.core import mail

from apps.hebergements.models import TypeLogementModel

BASE = '/api/v1/etablissements/'


def url(etablissement_id, suite: str = '') -> str:
    return f'{BASE}{etablissement_id}/{suite}'


@pytest.fixture
def titulaire(make_user):
    return make_user(role='hote', email='hotel@test.kwaba', first_name='Afi', last_name='Mensah')


@pytest.fixture
def hotel(titulaire, make_hebergement):
    """A published hotel with one room type of 5 identical rooms."""
    annonce = make_hebergement(host=titulaire, name='Hôtel du Lac', type='chambre_hotel')
    TypeLogementModel.objects.filter(hebergement_id=annonce.id).update(nom='Double', quantite=5)
    return annonce


@pytest.fixture
def etablissement(client_for, titulaire, hotel):
    reponse = client_for(titulaire).post(BASE, {'nom': 'Hôtel du Lac'}, format='json')
    assert reponse.status_code == 201, reponse.data
    return reponse.data


@pytest.fixture
def lien_invitation():
    """Token of the last invitation emailed to this address."""
    def _lire(email):
        for message in reversed(mail.outbox):
            if email.lower() in [d.lower() for d in message.to]:
                trouve = re.search(r'/pro/invitation/(\S+)', message.body)
                if trouve:
                    return trouve.group(1)
        raise AssertionError(f'Aucune invitation envoyée à {email}')

    return _lire


@pytest.fixture
def membre(client_for, titulaire, etablissement, make_user, lien_invitation, django_capture_on_commit_callbacks):
    """An account invited with a role, having accepted: membre('reception') returns the account."""
    def _make(role):
        compte = make_user(email=f'{role}@test.kwaba')
        with django_capture_on_commit_callbacks(execute=True):
            invite = client_for(titulaire).post(url(etablissement['id'], 'membres/'),
                                                {'email': compte.email, 'role': role}, format='json')
        assert invite.status_code == 201, invite.data
        accepte = client_for(compte).post(f'{BASE}invitations/{lien_invitation(compte.email)}/')
        assert accepte.status_code == 200, accepte.data
        return compte

    return _make
