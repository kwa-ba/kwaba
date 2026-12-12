import re
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.hebergements.models import HebergementModel
from apps.reservations.models import ReservationModel
from shared.notifications.infrastructure.messaging.EmailRequestBus import EmailRequestBus
from apps.users.infrastructure.messaging.RabbitMQEventBus import RabbitMQEventBus
from apps.users.infrastructure.persistence.models import UserModel
from tests.integration.sessions import session_token

PASSWORD = 'Kwaba-Test-2026!'


@pytest.fixture(autouse=True)
def _db_and_fast_hasher(db, settings):
    # All integration tests have access to the database; a fast hasher saves ~0.3 s per password
    settings.PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']


@pytest.fixture(autouse=True)
def _paiement_hors_ligne(settings):
    # Without FedaPay configured, tests book without payment (like in development); see test_paiement_obligatoire
    settings.PAIEMENT_HORS_LIGNE = True


@pytest.fixture(autouse=True)
def _paypal_au_grand_livre(db):
    # PayPal is off at launch: its account and method are inactive in the ledger (finance 0006). The tests of its
    # flows switch it on, like its keys; tests/integration/finance checks the refusal when it is off
    from apps.finance.models import CompteArgentModel, MoyenPaiementModel

    CompteArgentModel.objects.filter(code='PAYPAL').update(actif=True)
    MoyenPaiementModel.objects.filter(code='PAYPAL').update(actif=True)


@pytest.fixture(autouse=True)
def _site_ouvert(settings):
    # Site open by default, whatever a local server/.env says; pre-launch tests turn it on themselves
    settings.PRELANCEMENT = False


@pytest.fixture(autouse=True)
def _broker_down(monkeypatch):
    """Without RabbitMQ, FallbackEventBus sends the email directly (mail.outbox).

    Real exchanges with the broker are tested in tests/broker.
    """
    def refuse_connection(self, *args):
        raise ConnectionError('RabbitMQ indisponible (tests d\'intégration)')

    monkeypatch.setattr(RabbitMQEventBus, 'publish', refuse_connection)
    monkeypatch.setattr(EmailRequestBus, '_publish', refuse_connection)


@pytest.fixture
def password():
    return PASSWORD


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_user():
    counter = iter(range(1, 10_000))

    def _make(role='voyageur', is_verified=True, **fields):
        n = next(counter)
        fields.setdefault('email', f'{role}{n}@test.kwaba')
        fields.setdefault('first_name', 'Test')
        fields.setdefault('last_name', f'{role.capitalize()} {n}')
        if role == 'hote':
            # Phone required to publish a listing (the agent calls the host for the visit)
            fields.setdefault('phone', f'+22991{n:06d}')
        return UserModel.objects.create_user(password=PASSWORD, role=role, is_verified=is_verified, **fields)

    return _make


@pytest.fixture
def code_envoye():
    """Last 6-digit code emailed to this address (the database only keeps its fingerprint)."""
    def _lire(email):
        for message in reversed(mail.outbox):
            if email.lower() in [d.lower() for d in message.to]:
                trouve = re.search(r'\b(\d{6})\b', message.body)
                if trouve:
                    return trouve.group(1)
        raise AssertionError(f'Aucun code envoyé à {email}')

    return _lire


@pytest.fixture
def delete_account(client_for, code_envoye):
    """The account deletes itself (ADR-039): asks for the emailed code, then sends it. Returns the last response:
    409 from the code request when the deletion is refused, the DELETE's response otherwise."""
    def _delete(user):
        client = client_for(user)
        sent = client.post('/api/v1/users/me/deletion-code/')
        if sent.status_code != 204:
            return sent
        return client.delete('/api/v1/users/me/', {'code': code_envoye(user.email)}, format='json')

    return _delete


@pytest.fixture(autouse=True)
def tarifs_relus():
    """The rates kept in memory by a previous test (rolled back since) are read again."""
    from apps.paiements import tarifs

    tarifs.oublier()
    yield
    tarifs.oublier()


@pytest.fixture
def make_hebergement(make_user):
    def _make(host=None, **fields):
        fields.setdefault('name', 'Villa test')
        fields.setdefault('city', 'Lomé')
        fields.setdefault('price_per_night', 25000)
        # Listing already verified by an agent (published); the verification tests pass statut_verification
        fields.setdefault('statut_verification', 'verifiee')
        # Its default unit type (quantity 1) comes with it: apps.hebergements.signals
        return HebergementModel.objects.create(host_id=(host or make_user(role='hote')).pk, **fields)

    return _make


@pytest.fixture
def raw_client():
    """Client that returns the 500 response instead of raising the view's exception ("never 500" tests)."""
    client = APIClient()
    client.raise_request_exception = False
    return client


@pytest.fixture
def client_for():
    """A separate authenticated client per user. An admin has given the second factor: the tests of its refusal
    use unverified_client_for."""
    def _login_as(user):
        client = APIClient()
        client.force_authenticate(user=user, token=session_token(user, verified=True))
        return client

    return _login_as


@pytest.fixture
def unverified_client_for():
    """Authenticated client whose token carries no second factor verification."""
    def _login_as(user):
        client = APIClient()
        client.force_authenticate(user=user, token=session_token(user, verified=False))
        return client

    return _login_as


@pytest.fixture
def make_reservation(make_user):
    """Booking written directly in the database (including in the past, impossible through the API)."""
    def _make(hebergement, guest=None, starts_in=10, nights=3, status='confirmed'):
        check_in = timezone.localdate() + timedelta(days=starts_in)
        return ReservationModel.objects.create(
            hebergement_id=hebergement.id, guest_id=(guest or make_user()).pk, check_in=check_in,
            check_out=check_in + timedelta(days=nights), total_price=0, status=status,
        )

    return _make


@pytest.fixture
def partenaires_publies():
    """The mobility partners registered before the verification workflow (the vehicles seeded by the migrations) are
    published: for the tests that are not about the workflow (lot 3 of the mobility harmonisation)."""
    from apps.mobilite.models import VerificationPartenaireModel

    VerificationPartenaireModel.objects.update(statut='publie')

