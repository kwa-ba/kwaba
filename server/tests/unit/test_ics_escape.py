"""RFC 5545 text escaping of the iCal exports (shared.export.ics)."""
from shared.export.ics import escape


def test_special_characters_are_escaped():
    assert escape('a\\b;c,d') == 'a\\\\b\\;c\\,d'


def test_line_breaks_become_escaped_newlines():
    assert escape('ligne 1\r\nligne 2\rligne 3\nfin') == 'ligne 1\\nligne 2\\nligne 3\\nfin'
