"""ADR-081: tickets in Apple Wallet and Google Wallet."""
import hashlib
import json
import subprocess
from base64 import b64encode
from datetime import timedelta
from io import BytesIO
from urllib.parse import urlsplit
from zipfile import ZipFile

import jwt
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie.infrastructure import wallets
from apps.billetterie.models import EventModel, EventMomentModel, PassModel, TicketCategoryModel

API = '/api/v1/billetterie/'
KEY = rsa.generate_private_key(65537, 2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())


def certificate() -> bytes:
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'Essai')])
    now = timezone.now()
    return (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(KEY.public_key())
            .serial_number(1).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1))
            .sign(KEY, hashes.SHA256()).public_bytes(serialization.Encoding.PEM))


CERTIFICATE = certificate()


@pytest.fixture
def keys(settings):
    account = {'client_email': 'billets@kwa-ba-wallet.iam.gserviceaccount.com', 'private_key': PEM.decode()}
    settings.WALLET = {
        'APPLE_PASS_TYPE': 'pass.com.exemple', 'APPLE_TEAM': 'ABCDE12345', 'APPLE_CERTIFICATE': b64encode(CERTIFICATE).decode(),
        'APPLE_KEY': b64encode(PEM).decode(), 'APPLE_WWDR': b64encode(CERTIFICATE).decode(),
        'GOOGLE_ISSUER': '3388000000012345678', 'GOOGLE_ACCOUNT': b64encode(json.dumps(account).encode()).decode()}
    return settings


@pytest.fixture
def ticket(db):
    start = timezone.now() + timedelta(days=3)
    event = EventModel.objects.create(kind='public', title='Soirée', status='published')
    moment = EventMomentModel.objects.create(event=event, name='Soirée', starts_at=start, place='Lomé', capacity=300,
                                             ends_at=start + timedelta(hours=6))
    category = TicketCategoryModel.objects.create(moment=moment, name='VIP', price=0, quantity=50, places=2)
    order = APIClient().post(f'{API}orders/', {'category_id': str(category.pk), 'quantity': 1}, format='json').data
    APIClient().patch(f"{API}orders/{order['token']}/", {'name': 'Ama Koffi', 'phone': '+22890123456', 'email': 'ama@exemple.com'}, format='json')
    return PassModel.objects.get()


def ask(ticket, wallet, lang='fr'):
    return APIClient().get(f'{API}tickets/{ticket.token}/wallet/{wallet}/', {'lang': lang})


def offered(ticket):
    return APIClient().get(f'{API}tickets/{ticket.token}/').data['wallets']


def google_content(answer) -> dict:
    return jwt.decode(answer['Location'].removeprefix(wallets.SAVE), KEY.public_key(), algorithms=['RS256'], audience='google')


def test_a_wallet_is_offered_only_with_all_its_keys(ticket, keys):
    assert offered(ticket) == ['apple', 'google']
    keys.WALLET = {**keys.WALLET, 'APPLE_WWDR': ''}
    assert offered(ticket) == ['google']
    assert ask(ticket, 'apple').status_code == 404
    assert ask(ticket, 'autre').status_code == 404


def test_the_apple_pass_is_complete_and_signed(ticket, keys, tmp_path):
    answer = ask(ticket, 'apple')
    assert answer['Content-Type'] == 'application/vnd.apple.pkpass'
    assert 'no-store' in answer['Cache-Control']
    with ZipFile(BytesIO(answer.content)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(files['manifest.json'])
    assert manifest == {n: hashlib.sha1(c).hexdigest() for n, c in files.items() if n not in ('manifest.json', 'signature')}
    assert {'icon.png', 'icon@2x.png', 'pass.json'} <= set(manifest)
    content = json.loads(files['pass.json'])
    assert content['serialNumber'] == ticket.number
    assert content['barcodes'][0]['message'].endswith(f'/e/{ticket.code}')
    # The secret link of the ticket is not in the pass
    assert ticket.token not in files['pass.json'].decode()
    for name, value in (('manifest', files['manifest.json']), ('signature', files['signature']), ('ca', CERTIFICATE)):
        (tmp_path / name).write_bytes(value)
    checked = subprocess.run(['openssl', 'smime', '-verify', '-inform', 'DER', '-in', 'signature', '-content', 'manifest',
                              '-CAfile', 'ca', '-purpose', 'any'], cwd=tmp_path, capture_output=True, check=False)
    assert checked.returncode == 0, checked.stderr


def test_the_google_link_carries_the_ticket(ticket, keys):
    answer = ask(ticket, 'google', 'en')
    assert answer.status_code == 302
    assert urlsplit(answer['Location']).netloc == 'pay.google.com'
    content = google_content(answer)
    [found], [event] = content['payload']['eventTicketObjects'], content['payload']['eventTicketClasses']
    assert (content['typ'], found['classId'], found['ticketNumber']) == ('savetowallet', event['id'], ticket.number)
    assert found['barcode']['value'].endswith(f'/e/{ticket.code}')
    assert event['eventName']['defaultValue'] == {'language': 'en', 'value': 'Soirée'}
    # Google keeps the first version it saw of an id
    EventMomentModel.objects.update(place='Kpalimé')
    assert google_content(ask(ticket, 'google'))['payload']['eventTicketObjects'][0]['id'] != found['id']


def test_the_google_link_stays_short_with_the_longest_texts(ticket, keys):
    EventModel.objects.update(title='É' * 120)
    EventMomentModel.objects.update(place='è' * 200)
    PassModel.objects.update(holder='ï' * 80, label='ô' * 24)
    keys.FRONTEND_URL = 'https://preprod.kwa-ba.com'
    assert len(ask(ticket, 'google')['Location']) - len(wallets.SAVE) <= wallets.TOKEN_MAX


def test_usual_texts_are_not_cut(ticket, keys):
    keys.FRONTEND_URL = 'https://preprod.kwa-ba.com'
    EventModel.objects.update(title='Concert au bord du lac de Togoville')
    EventMomentModel.objects.update(place="Plage d'Avépozo, Lomé")
    content = google_content(ask(ticket, 'google'))['payload']
    assert content['eventTicketClasses'][0]['eventName']['defaultValue']['value'] == 'Concert au bord du lac de Togoville'
    assert content['eventTicketClasses'][0]['venue']['name']['defaultValue']['value'] == "Plage d'Avépozo, Lomé"


@pytest.mark.parametrize('change', [
    lambda t: PassModel.objects.update(cancelled=True),
    lambda t: EventModel.objects.update(status='cancelled'),
    # An invitation stays on the phone that answered
    lambda t: EventModel.objects.update(kind='private'),
    lambda t: EventMomentModel.objects.update(starts_at=timezone.now() - timedelta(hours=9), ends_at=timezone.now() - timedelta(hours=1)),
])
def test_a_ticket_that_no_longer_opens_is_not_kept(ticket, keys, change):
    change(ticket)
    assert offered(ticket) == []
    assert ask(ticket, 'apple').status_code == ask(ticket, 'google').status_code == 404
