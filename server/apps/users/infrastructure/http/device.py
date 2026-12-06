"""What a sign-in says about its device (ADR-054). Declarative: it helps the person recognise a device, it proves
nothing."""
import re
import unicodedata
from dataclasses import dataclass

MOBILE_CLIENTS = {'mobile-ios': 'ios', 'mobile-android': 'android'}

# Order matters: Edge and Opera also announce Chrome, Chrome also announces Safari
BROWSERS = [('Edg/', 'Edge'), ('OPR/', 'Opera'), ('SamsungBrowser/', 'Samsung Internet'), ('Firefox/', 'Firefox'),
            ('FxiOS/', 'Firefox'), ('CriOS/', 'Chrome'), ('Chrome/', 'Chrome'), ('Safari/', 'Safari')]
# iPhone and Android before Mac OS X and Linux, which they also announce
SYSTEMS = [('iPhone', 'iOS'), ('iPad', 'iPadOS'), ('Android', 'Android'), ('Windows', 'Windows'),
           ('Mac OS X', 'macOS'), ('CrOS', 'ChromeOS'), ('Linux', 'Linux')]
DEVICE_NAME_MAX = 60


@dataclass(frozen=True)
class Device:
    client: str
    browser: str
    operating_system: str
    device_name: str


def device_of(request) -> Device:
    client = MOBILE_CLIENTS.get(request.headers.get('X-Kwaba-Client', ''), 'web')
    user_agent = request.headers.get('User-Agent', '')
    return Device(
        client=client,
        browser='' if client != 'web' else _first_match(BROWSERS, user_agent),
        operating_system={'ios': 'iOS', 'android': 'Android'}.get(client) or _first_match(SYSTEMS, user_agent),
        device_name=_clean(request.headers.get('X-Kwaba-Device-Name', '')),
    )


def _first_match(known: list[tuple[str, str]], user_agent: str) -> str:
    return next((name for marker, name in known if marker in user_agent), '')


def _clean(name: str) -> str:
    """Model name sent by the app ("Pixel 7"): one line, without invisible characters."""
    visible = ''.join(c for c in name if not unicodedata.category(c).startswith('C'))
    return re.sub(r'\s+', ' ', visible).strip()[:DEVICE_NAME_MAX]
