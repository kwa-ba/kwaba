"""A ticket in Apple Wallet or Google Wallet (ADR-081). The pass carries the QR code of the ticket: like a printed
copy, it adds no right, and a cancelled ticket is refused at the entrance."""
import hashlib
import json
from base64 import b64decode
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import Encoding, load_pem_private_key
from cryptography.hazmat.primitives.serialization.pkcs7 import PKCS7Options, PKCS7SignatureBuilder
from django.conf import settings

from apps.billetterie.domain.entities import PUBLIC, PUBLISHED, Event, Moment
from apps.billetterie.domain.entry import Pass
from shared.language.api import current_language, day_and_time, t

APPLE, GOOGLE = 'apple', 'google'
IMAGES = Path(__file__).parent / 'wallet_images'
SAVE = 'https://pay.google.com/gp/v/save/'
# Above it, some browsers cut the address (Google Wallet documentation)
TOKEN_MAX = 1800


def offered() -> list[str]:
    """Wallets whose keys are all configured."""
    found = []
    for wallet in (APPLE, GOOGLE):
        keys = [value for name, value in settings.WALLET.items() if name.startswith(wallet.upper())]
        if all(keys):
            found.append(wallet)
    return found


def can_hold(ticket: Pass, event: Event, moment: Moment, now: datetime) -> bool:
    """Tickets of public events only: an invitation stays on the phone that answered (R25)."""
    return (event.kind == PUBLIC and event.status == PUBLISHED and ticket.order_id is not None
            and not ticket.cancelled and now < moment.ends_at)


def _address(ticket: Pass) -> str:
    # The same as on the site and in the PDF: an ordinary camera opens a page without any name (R24)
    return f'{settings.FRONTEND_URL}/e/{ticket.code}'


def _file(name: str) -> bytes:
    return b64decode(settings.WALLET[name])


def _field(key: str, value: str) -> dict:
    return {'key': key, 'label': t(f'billetterie.wallet_{key}'), 'value': value}


def _apple_content(ticket: Pass, event: Event, moment: Moment) -> dict:
    return {
        'formatVersion': 1, 'passTypeIdentifier': settings.WALLET['APPLE_PASS_TYPE'],
        'teamIdentifier': settings.WALLET['APPLE_TEAM'], 'organizationName': 'Kwa-Ba',
        # The same number: added again after a change, the pass replaces the former one
        'serialNumber': ticket.number, 'description': f'{event.title}, {ticket.number}',
        'relevantDate': moment.starts_at.isoformat(timespec='seconds'),
        'expirationDate': moment.ends_at.isoformat(timespec='seconds'),
        'backgroundColor': 'rgb(14, 77, 71)', 'foregroundColor': 'rgb(255, 255, 255)', 'labelColor': 'rgb(155, 227, 214)',
        'barcodes': [{'format': 'PKBarcodeFormatQR', 'message': _address(ticket), 'messageEncoding': 'iso-8859-1',
                      'altText': ticket.number}],
        'eventTicket': {
            'headerFields': [_field('category', ticket.label)],
            'primaryFields': [_field('event', event.title)],
            'secondaryFields': [_field('date', day_and_time(moment.starts_at)), _field('people', str(ticket.places))],
            'auxiliaryFields': [_field('place', moment.place), _field('holder', ticket.holder)],
            'backFields': [_field('rules', t('billetterie.pdf_once'))],
        },
    }


def apple_pass(ticket: Pass, event: Event, moment: Moment) -> bytes:
    """Signed .pkpass file, in the current language."""
    files = {path.name: path.read_bytes() for path in sorted(IMAGES.glob('*.png'))}
    files['pass.json'] = json.dumps(_apple_content(ticket, event, moment), ensure_ascii=False).encode()
    # SHA-1 is imposed by the format; the signature covers this list
    digests = {name: hashlib.sha1(content, usedforsecurity=False).hexdigest()  # nosemgrep
               for name, content in files.items()}
    files['manifest.json'] = json.dumps(digests).encode()
    files['signature'] = (
        PKCS7SignatureBuilder().set_data(files['manifest.json'])
        .add_signer(x509.load_pem_x509_certificate(_file('APPLE_CERTIFICATE')),
                    load_pem_private_key(_file('APPLE_KEY'), password=None), hashes.SHA256())
        .add_certificate(x509.load_pem_x509_certificate(_file('APPLE_WWDR')))
        .sign(Encoding.DER, [PKCS7Options.DetachedSignature, PKCS7Options.Binary]))
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return output.getvalue()


class _Accents(json.JSONEncoder):
    """« é » as it is, not as « \\u00e9 »: the address has a maximum length."""

    def __init__(self, **options):
        super().__init__(**{**options, 'ensure_ascii': False})


def _cut(text: str, length: int) -> str:
    return text if len(text) <= length else text[:length - 1].rstrip() + '…'


def _google_token(ticket: Pass, event: Event, moment: Moment, account: dict, length: int) -> str:
    issuer = settings.WALLET['GOOGLE_ISSUER']
    # Google keeps what it already knows under an id: another date or place needs another one
    version = hashlib.sha256(f'{moment.id}|{moment.starts_at.isoformat()}|{moment.ends_at.isoformat()}|{moment.place}'.encode()).hexdigest()[:20]
    ticket_class = f'{issuer}.{version}'
    place = _cut(moment.place, length)
    return jwt.encode({
        'iss': account['client_email'], 'aud': 'google', 'typ': 'savetowallet',
        'payload': {
            'eventTicketClasses': [{
                'id': ticket_class, 'issuerName': 'Kwa-Ba', 'reviewStatus': 'UNDER_REVIEW',
                'eventName': {'defaultValue': {'language': current_language(), 'value': _cut(event.title, length)}},
                'venue': {name: {'defaultValue': {'language': current_language(), 'value': place}} for name in ('name', 'address')},
                'dateTime': {'start': moment.starts_at.isoformat(timespec='seconds'), 'end': moment.ends_at.isoformat(timespec='seconds')},
                'hexBackgroundColor': '#0E4D47',
            }],
            'eventTicketObjects': [{
                'id': f'{issuer}.{ticket.number}-{version[:6]}', 'classId': ticket_class, 'state': 'ACTIVE',
                'ticketHolderName': _cut(ticket.holder, length), 'ticketNumber': ticket.number,
                'ticketType': {'defaultValue': {'language': current_language(), 'value': ticket.label}},
                'barcode': {'type': 'QR_CODE', 'value': _address(ticket)},
            }],
        },
    }, account['private_key'], algorithm='RS256', json_encoder=_Accents)


def google_link(ticket: Pass, event: Event, moment: Moment) -> str:
    """Address where Google offers to keep the ticket. Long texts are cut until it is short enough."""
    account = json.loads(_file('GOOGLE_ACCOUNT'))
    for length in (80, 60, 45, 35, 25, 15):
        token = _google_token(ticket, event, moment, account, length)
        if len(token) <= TOKEN_MAX:
            break
    return SAVE + token
