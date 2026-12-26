"""Look of an event (ADR-074): four colours at most, then lighter or darker shades of them (R23), for the hall, the
card, the QR code and the clothes of the guests. The site draws it; the rules that matter are checked here."""
import re
from dataclasses import dataclass

from .exceptions import EventRefused

COLOURS_MAX, NAME_MAX, INITIALS_MAX = 4, 30, 4
SHADE_MAX = 80
# A phone at the entrance must read the code (R20)
CONTRAST_MIN = 4.5
PARTS = ('cloths', 'chairs', 'flowers', 'walls', 'carpet', 'stage')
CODE_SHAPES = ('round', 'soft', 'square', 'classic')
AVOIDED_MAX = 2
HEX = re.compile(r'#[0-9A-F]{6}')
WHITE = '#FFFFFF'


@dataclass(frozen=True)
class Tone:
    """One of the colours of the event, by its rank (None: white), lighter (shade above 0) or darker (below)."""
    colour: int | None
    shade: int = 0


def shaded(colour: str, shade: int) -> str:
    """Mixed with white or black. The site computes the same one (features/billetterie/style/colours.ts)."""
    target, part = (255 if shade > 0 else 0), abs(shade) / 100
    return '#' + ''.join(f'{int(int(colour[k:k + 2], 16) * (1 - part) + target * part + .5):02X}' for k in (1, 3, 5))


def _light(colour: str) -> float:
    values = [int(colour[k:k + 2], 16) / 255 for k in (1, 3, 5)]
    red, green, blue = (v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in values)
    return .2126 * red + .7152 * green + .0722 * blue


def contrast(one: str, other: str) -> float:
    dark, light = sorted((_light(one), _light(other)))
    return (light + .05) / (dark + .05)


def _colour(value) -> dict:
    name = ' '.join(str(value.get('name', '')).split()) if isinstance(value, dict) else ''
    code = str(value.get('hex', '')).upper() if isinstance(value, dict) else ''
    if not 1 <= len(name) <= NAME_MAX or not HEX.fullmatch(code):
        raise ValueError
    return {'name': name, 'hex': code}


def _tone(value, count: int) -> Tone:
    rank, shade = value['colour'], value.get('shade', 0)
    if rank is not None and (type(rank) is not int or not 0 <= rank < count):
        raise ValueError
    if type(shade) is not int or abs(shade) > SHADE_MAX:
        raise ValueError
    return Tone(rank, shade if rank is not None else 0)


def _ranks(value, count: int) -> list[int]:
    if not isinstance(value, list) or any(type(rank) is not int or not 0 <= rank < count for rank in value):
        raise ValueError
    return sorted(set(value))


def _shown(tone: Tone, colours: list[dict]) -> str:
    return WHITE if tone.colour is None else shaded(colours[tone.colour]['hex'], tone.shade)


def _json(tone: Tone) -> dict:
    return {'colour': tone.colour, 'shade': tone.shade}


def check(data: dict) -> dict:
    """The style, cleaned: only what is known is kept."""
    try:
        colours = [_colour(c) for c in data['colours']]
    except (KeyError, TypeError, ValueError):
        raise EventRefused({'colours': ['Chaque couleur a un nom et un code.']}) from None
    if not 1 <= len(colours) <= COLOURS_MAX:
        raise EventRefused({'colours': [f'De une à {COLOURS_MAX} couleurs par événement.']})
    if len({c['hex'] for c in colours}) < len(colours):
        raise EventRefused({'colours': ['Deux couleurs sont identiques.']})
    count = len(colours)
    try:
        parts = {part: _json(_tone(data['parts'][part], count)) for part in PARTS}
        code, guests = data['code'], data['guests']
        tones = {name: _tone(code[name], count) for name in ('dots', 'marks', 'background')}
        shape, initials = code['shape'], ' '.join(str(code.get('initials', '')).split())
        wear, avoid = _ranks(guests['wear'], count), [_colour(c) for c in guests['avoid']]
        if shape not in CODE_SHAPES or len(initials) > INITIALS_MAX or len(avoid) > AVOIDED_MAX:
            raise ValueError
    except (KeyError, TypeError, ValueError, AttributeError):
        raise EventRefused({'style': ['Ce style est incomplet.']}) from None

    background = _shown(tones['background'], colours)
    for name in ('dots', 'marks'):
        shown = _shown(tones[name], colours)
        # Dark on light, never the reverse: many readers do not see an inverted code
        if contrast(shown, background) < CONTRAST_MIN or _light(shown) > _light(background):
            raise EventRefused({'code': ['Ce QR code est trop pâle : un téléphone risque de ne pas le lire.']})
    return {
        'colours': colours, 'parts': parts, 'guests': {'wear': wear, 'avoid': avoid},
        'code': {'shape': shape, 'initials': initials, **{name: _json(tone) for name, tone in tones.items()}},
    }
