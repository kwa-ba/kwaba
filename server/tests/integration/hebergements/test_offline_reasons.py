"""ADR-094: the back-office tells whether a listing is on the public site and, if not, every reason."""
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.contrats.models import ContratModel
from apps.documents.models import ParametresSocieteModel
from apps.hebergements.models import HebergementModel
from apps.hebergements.offline_reasons import offline_reasons
from apps.users.infrastructure.persistence.models import UserModel

ADMIN_LISTINGS = '/api/v1/admin/hebergements/'
DASHBOARD = '/api/v1/admin/stats/'


@pytest.fixture
def registered_company():
    """RCCM and NIF filled in: a listing is public only once its host signed the agreement."""
    ParametresSocieteModel.objects.update_or_create(pk=1, defaults={
        'raison_sociale': 'Kwaba SAS', 'adresse': 'Lomé', 'rccm': 'TG-LOM-2026-B-1', 'nif': '1000123456'})


def _sign_agreement(host_id):
    ContratModel.objects.create(
        reference=f'CT-T-{uuid.uuid4().hex[:6]}', type='hote', titre='Contrat hôte', corps='Texte', version_modele=1,
        statut='signe', hote_id=host_id, partie_nom='Hôte', partie_email='hote@test.kwaba',
        kwaba_signataire='Kwaba SAS', jeton_hash=uuid.uuid4().hex, expire_le=timezone.now() + timedelta(days=30),
        signe_le=timezone.now())


def _assert_reasons(listing, expected):
    """The reasons are the expected ones, and agree with what the public site shows."""
    listing = HebergementModel.tous.get(pk=listing.pk)
    reasons = offline_reasons([listing])[listing.id]
    assert reasons == expected
    assert HebergementModel.objects.publiees().filter(pk=listing.pk).exists() is (reasons == [])


@pytest.mark.parametrize(('fields', 'expected'), [
    ({}, []),
    ({'statut_verification': 'en_attente'}, ['pending_review']),
    ({'statut_verification': 'refusee'}, ['refused']),
    ({'is_available': False}, ['hidden']),
    ({'archivee_le': timezone.now()}, ['archived']),
])
def test_the_state_of_the_listing_keeps_it_offline(make_hebergement, fields, expected):
    _assert_reasons(make_hebergement(**fields), expected)


def test_the_account_of_the_host_keeps_it_offline(make_hebergement):
    listing = make_hebergement()
    UserModel.objects.filter(pk=listing.host_id).update(is_active=False)

    _assert_reasons(listing, ['host_inactive'])


def test_the_prelaunch_keeps_it_offline(make_hebergement, settings):
    settings.PRELANCEMENT = True

    _assert_reasons(make_hebergement(), ['prelaunch'])


def test_the_agreement_keeps_it_offline_until_it_is_signed(make_hebergement, registered_company):
    listing = make_hebergement()
    _assert_reasons(listing, ['agreement_unsigned'])

    _sign_agreement(listing.host_id)
    _assert_reasons(listing, [])


def test_every_reason_is_given_at_once(make_hebergement, registered_company):
    _assert_reasons(make_hebergement(statut_verification='en_attente', is_available=False),
                    ['pending_review', 'agreement_unsigned', 'hidden'])


def test_the_back_office_shows_the_reasons_and_filters_on_the_real_state(client_for, make_user, make_hebergement,
                                                                         registered_company):
    online, unsigned = make_hebergement(name='Online'), make_hebergement(name='Unsigned')
    _sign_agreement(online.host_id)
    admin = client_for(make_user(role='admin'))

    def reasons(**params):
        return {r['name']: r['offline_reasons'] for r in admin.get(ADMIN_LISTINGS, params).data['results']}

    assert unsigned.host_id != online.host_id
    assert reasons() == {'Online': [], 'Unsigned': ['agreement_unsigned']}
    assert reasons(online='true') == {'Online': []}
    assert reasons(online='false') == {'Unsigned': ['agreement_unsigned']}
    assert admin.get(DASHBOARD).data['annonces']['visibles'] == 1


def test_the_agreements_of_a_page_are_read_in_one_query(make_hebergement, registered_company,
                                                        django_assert_num_queries):
    from apps.users.api import attacher

    listings = attacher([make_hebergement() for _ in range(3)], 'host')
    with django_assert_num_queries(2):  # the company's registration, then the agreements
        offline_reasons(listings)
