"""Zones of the Togolese coast, from Greater Lomé to Aného (ADR-049).

One list of places for the Evasion collection and, later, the transfer prices by zone (recommendation R1 of
25 November 2026). Only codes: the website and the app translate them.
"""

GREATER_LOME = 'grand_lome'

# From west to east along the coast
SEASIDE_ZONES = ('lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho')

ZONES = (GREATER_LOME, *SEASIDE_ZONES)

# French names, for the back-office (French only)
FRENCH_NAMES = {
    'grand_lome': 'Grand Lomé',
    'lome_beach': 'Lomé-plage',
    'baguida': 'Baguida',
    'avepozo': 'Avépozo',
    'agbodrafo': 'Agbodrafo / lac Togo',
    'aneho': 'Aného',
}


def is_seaside_zone(code: str) -> bool:
    return code in SEASIDE_ZONES
