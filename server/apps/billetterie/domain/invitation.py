"""Card of a guest (ADR-075): its text, its voices, and the phones allowed to show it (R25)."""
import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime

from .entities import CANCELLED, PRIVATE, PUBLISHED, Event
from .exceptions import EventRefused, InvitationRefused
from .guests import phone as read_phone

HOSTS_MAX, INTRO_MAX, TEXT_MAX, CONTACT_MAX, PERSON_MAX = 80, 60, 200, 80, 60
CARD_FIELDS = {'intro': INTRO_MAX, 'hosts': HOSTS_MAX, 'text': TEXT_MAX, 'contact_name': CONTACT_MAX, 'contact_phone': 40}

# Recorded by real people: no synthetic voice in the languages of Togo
LANGUAGES = {'fr': 'Français', 'ee': 'Éwé', 'gej': 'Mina', 'kbp': 'Kabyè', 'en': 'Anglais'}
VOICE_SIZE_MAX = 4 * 1024 * 1024

WAITING, ACCEPTED, REFUSED = 'waiting', 'accepted', 'refused'
REQUESTS_MAX = 5

# What the card shows
OPEN, OTHER_PHONE, EVENT_CANCELLED = 'open', 'other_phone', 'cancelled'
# Reasons of a refusal, translated by the site
NOT_THIS_PHONE, TOO_MANY = 'other_phone', 'too_many'


@dataclass
class GuestPhone:
    """A phone where the card was opened. Its key stays on the phone; only its print is kept."""
    household_id: uuid.UUID
    key: str
    status: str
    person: str = ''
    created_at: datetime | None = None
    id: uuid.UUID | None = None


def key_print(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def check_card(data: dict) -> dict:
    card, errors = {}, {}
    for name, longest in CARD_FIELDS.items():
        value = data.get(name, '')
        card[name] = ' '.join(value.split()) if isinstance(value, str) else ''
        if len(card[name]) > longest:
            errors[name] = [f'{longest} caractères au maximum.']
    if card['contact_phone']:
        card['contact_phone'] = read_phone(card['contact_phone'])
        if not card['contact_phone']:
            errors['contact_phone'] = ['Ce numéro est incomplet. Hors du Togo, commencez par l’indicatif, par exemple +33.']
    if errors:
        raise EventRefused(errors)
    return card


def voice_kind(content: bytes) -> str | None:
    """Extension of a recording, from its first bytes; None if it is not one."""
    if content[:3] == b'ID3' or (len(content) > 1 and content[0] == 0xFF and content[1] & 0xE6 == 0xE2):
        return 'mp3'
    if content[4:8] == b'ftyp' and content[8:12] in (b'M4A ', b'M4B ', b'mp42', b'mp41', b'isom', b'iso5', b'iso6', b'dash'):
        return 'm4a'
    if content[:4] == b'OggS':
        return 'ogg'
    return 'webm' if content[:4] == b'\x1aE\xdf\xa3' else None


def visible(event: Event) -> bool:
    return event.kind == PRIVATE and event.status in (PUBLISHED, CANCELLED)


def own_phone(phones: list[GuestPhone], key: str) -> GuestPhone | None:
    found = key_print(key)
    return next((p for p in phones if p.key == found), None)


def state(event: Event, phones: list[GuestPhone], key: str) -> str:
    if event.status == CANCELLED:
        return EVENT_CANCELLED
    accepted = [p for p in phones if p.status == ACCEPTED]
    own = own_phone(phones, key)
    return OPEN if not accepted or (own and own.status == ACCEPTED) else OTHER_PHONE


def new_request(phones: list[GuestPhone], household_id: uuid.UUID, key: str, person: str) -> GuestPhone | None:
    """None: already asked. A refused phone does not ask again."""
    if own_phone(phones, key):
        return None
    if sum(p.status != ACCEPTED for p in phones) >= REQUESTS_MAX:
        raise InvitationRefused(TOO_MANY)
    return GuestPhone(household_id=household_id, key=key_print(key), status=WAITING, person=' '.join(person.split()))
