"""ADR-064: what keeps a pending listing out of the visit queue (refused application, identity; no longer the agreement
since 18 December 2026), told to the host and to the team, and an admin who creates a listing can sign the agreement
and book the visit."""
import uuid
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.contrats.models import ContratModel
from apps.documents.models import ParametresSocieteModel
from apps.verifications.models import PieceIdentiteModel

BLOCKER = '/api/v1/verifications/visit/blocker/'
VISITS = '/api/v1/verifications/visites/'
ADMIN_LISTINGS = '/api/v1/admin/hebergements/'


@pytest.fixture
def registered_company():
    """RCCM and NIF filled in: the host agreement is required before the listing goes online."""
    return ParametresSocieteModel.objects.update_or_create(pk=1, defaults={
        'raison_sociale': 'Kwaba SAS', 'forme_juridique': 'SAS', 'adresse': 'Lomé',
        'rccm': 'TG-LOM-2026-B-1', 'nif': '1000123456'})[0]


def _identity(host, status):
    PieceIdentiteModel.objects.create(hote_id=host.pk, type_piece='cni', statut=status)


def _signed_agreement(host):
    ContratModel.objects.create(
        reference=f'CT-T-{uuid.uuid4().hex[:6]}', type='hote', titre='Contrat hôte', corps='Texte', version_modele=1,
        statut='signe', hote_id=host.pk, partie_nom=host.get_full_name(), partie_email=host.email,
        kwaba_signataire='Kwaba SAS', jeton_hash=uuid.uuid4().hex, expire_le=timezone.now() + timedelta(days=30),
        signe_le=timezone.now())


@pytest.fixture
def pending(make_hebergement, make_user):
    """A listing waiting for its visit, of a host with no identity document yet."""
    return make_hebergement(host=make_user(role='hote'), statut_verification='en_attente', city='Aného')


def _blocker(client_for, listing):
    from apps.users.api import compte

    return client_for(compte(listing.host_id)).get(BLOCKER).data['blocker']


@pytest.mark.parametrize(('status', 'blocker'), [
    (None, 'identite_absente'), ('soumise', 'identite_en_controle'), ('refusee', 'identite_refusee')])
def test_the_host_is_told_what_their_identity_document_still_needs(client_for, pending, status, blocker):
    if status:
        _identity(pending.host, status)

    assert _blocker(client_for, pending) == blocker


def test_a_verified_host_is_visited_before_signing_the_agreement(client_for, make_user, pending, registered_company):
    """18 December 2026: the agreement keeps a validated listing offline, it no longer holds back its visit."""
    _identity(pending.host, 'verifiee')

    assert _blocker(client_for, pending) is None
    agent = client_for(make_user(role='agent'))
    assert [v['id'] for v in agent.get(VISITS).data['results']] == [str(pending.id)]


def test_nothing_blocks_a_host_ready_for_the_visit_and_the_agents_see_the_listing(client_for, make_user, pending,
                                                                                 registered_company):
    _identity(pending.host, 'verifiee')
    _signed_agreement(pending.host)

    assert _blocker(client_for, pending) is None
    agent = client_for(make_user(role='agent'))
    assert [v['id'] for v in agent.get(VISITS).data['results']] == [str(pending.id)]


def test_a_refused_application_comes_first(client_for, pending):
    get_user_model().objects.filter(pk=pending.host_id).update(candidature_hote='refusee')

    assert _blocker(client_for, pending) == 'candidature_refusee'


def test_the_back_office_shows_why_a_pending_listing_is_not_visited(client_for, make_user, make_hebergement, pending,
                                                                   registered_company):
    _identity(pending.host, 'soumise')
    verified = make_hebergement(name='Déjà vérifiée')

    results = {h['id']: h for h in client_for(make_user(role='admin')).get(ADMIN_LISTINGS).data['results']}

    assert results[str(pending.id)]['visit_blocker'] == 'identite_en_controle'
    assert results[str(verified.id)]['visit_blocker'] is None


def test_an_admin_who_creates_a_listing_can_sign_the_agreement_and_book_the_visit(client_for, make_user,
                                                                                  registered_company):
    admin = client_for(make_user(role='admin'))

    assert admin.get('/api/v1/contrats/hote/').status_code == 200
    assert admin.get('/api/v1/verifications/visit/').status_code == 200
    assert admin.get(BLOCKER).status_code == 200
