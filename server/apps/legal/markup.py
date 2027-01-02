"""The text format of the legal documents (ADR-067), parsed into blocks the site shows as React elements.

No HTML: the site never injects the text as markup, so a compromised admin account cannot put a script on a public
page. One line = one instruction:

    ## 1. Object {#object}      article title, with an optional anchor for the links
    ### A sub-title
    - an item of a list
    | cell | cell |              table row; a row of dashes under the first one makes it the header
    {{ deposit_scale }}         a block variable, alone on its line
    any other line              paragraph; consecutive lines are joined, a blank line ends the paragraph

Inside a line: **bold**, [text](/internal/path) or [text](#anchor), and {{ variable }}.
"""
import re
from dataclasses import dataclass, field

INLINE_VARIABLES = {
    'fees.traveller': "Frais de service du voyageur (taux réglé dans Tarifs)",
    'fees.reduced': "Frais de service réduits (taux réglé dans Tarifs)",
    'driver.extra_hour': "Heure supplémentaire du chauffeur (montant réglé dans Finance → Paramètres)",
    'company.legal_form': "Forme de la société (SAS…)",
    'company.capital': "Capital social",
    'company.address': "Adresse du siège",
    'company.rccm': "Numéro RCCM",
    'company.nif': "Numéro NIF",
    'company.ipdcp': "Numéro de déclaration IPDCP (élément de liste masqué tant que le numéro est vide)",
    'company.e_commerce_number': "Numéro d'enregistrement du commerce électronique (élément de liste masqué tant que le "
                                 "numéro est vide)",
    'company.phone': "Téléphone et WhatsApp officiels (élément de liste masqué tant que le numéro est vide)",
    'contact': "Lien « nous écrire » vers le formulaire de contact",
}
BLOCK_VARIABLES = {
    'direct_deposit_scale': "Barème de la caution remise directement à l'hôte (tableau calculé d'après les réglages). "
                            "L'option s'ouvre aux hôtes quand la version qui le contient entre en vigueur",
    'site_credits': "Crédits des photos, polices et icônes du site (liste tenue à jour avec le code)",
    'deposit_scale': "Ancien barème : caution détenue par Kwa-Ba (gardé pour les versions déjà publiées)",
}
# Variables of a former rule, with the one that replaces it: kept for the versions published with them and their minor
# corrections, refused in an important change (versions.publish)
RETIRED_VARIABLES = {'deposit_scale': 'direct_deposit_scale'}

_ANCHOR = re.compile(r'\s*\{#([a-z0-9][a-z0-9-]*)\}\s*$')
_VARIABLE = re.compile(r'\{\{\s*([a-z_.]+)\s*\}\}')
_INLINE = re.compile(r'\*\*(?P<bold>.+?)\*\*|\[(?P<label>[^\]]+)\]\((?P<href>[^)\s]+)\)|\{\{\s*(?P<variable>[a-z_.]+)\s*\}\}')
_TABLE_SEPARATOR = re.compile(r'^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$')


@dataclass
class Parsed:
    blocks: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse(text: str) -> Parsed:
    """Blocks of the text, and the errors a human can fix (with the line number)."""
    parser = _Parser()
    for number, line in enumerate(text.replace('\r\n', '\n').split('\n'), start=1):
        parser.read(number, line.rstrip())
    parser.close_all()
    if not parser.result.blocks and not parser.result.errors:
        parser.result.errors.append('Le texte est vide.')
    return parser.result


def uses_variable(text: str, name: str) -> bool:
    """The text shows this variable, block or inline."""
    return name in _VARIABLE.findall(text)


def headings(blocks: list[dict]) -> list[dict]:
    """Article titles, for the table of contents."""
    return [b for b in blocks if b['type'] == 'heading' and b['level'] == 2]


class _Parser:
    def __init__(self):
        self.result = Parsed()
        self.paragraph: list[str] = []
        self.paragraph_line = 0
        self.items: list[list[dict]] = []
        self.rows: list[list[str]] = []
        self.header_row: list[str] | None = None
        self.anchors: set[str] = set()

    def read(self, number: int, line: str) -> None:
        stripped = line.strip()
        if not stripped:
            self.close_all()
        elif stripped.startswith('#'):
            self.close_all()
            self._heading(number, stripped)
        elif stripped.startswith('- '):
            self._close_paragraph()
            self._close_table()
            self.items.append(self._inline(number, stripped[2:].strip()))
        elif stripped.startswith('|'):
            self._close_paragraph()
            self._close_list()
            self._table_row(number, stripped)
        elif _is_block_variable(stripped):
            self.close_all()
            self._block_variable(number, stripped)
        else:
            self._close_list()
            self._close_table()
            if not self.paragraph:
                self.paragraph_line = number
            self.paragraph.append(stripped)

    def close_all(self) -> None:
        self._close_paragraph()
        self._close_list()
        self._close_table()

    def _heading(self, number: int, line: str) -> None:
        level = len(line) - len(line.lstrip('#'))
        if level not in (2, 3) or line[level:level + 1] != ' ':
            self._error(number, 'un titre commence par « ## » (article) ou « ### » (sous-titre), suivi d\'une espace.')
            return
        title = line[level:].strip()
        anchor = None
        match = _ANCHOR.search(title)
        if match:
            anchor, title = match.group(1), title[:match.start()].strip()
            if anchor in self.anchors:
                self._error(number, f'l\'ancre « #{anchor} » existe déjà.')
            self.anchors.add(anchor)
        if not title:
            self._error(number, 'le titre est vide.')
            return
        self.result.blocks.append({'type': 'heading', 'level': level, 'anchor': anchor,
                                   'content': self._inline(number, title)})

    def _block_variable(self, number: int, line: str) -> None:
        name = _VARIABLE.fullmatch(line).group(1)
        if name not in BLOCK_VARIABLES:
            self._error(number, f'« {{{{ {name} }}}} » n\'est pas un bloc connu.')
            return
        self.result.blocks.append({'type': 'variable', 'name': name})

    def _table_row(self, number: int, line: str) -> None:
        if _TABLE_SEPARATOR.match(line):
            if len(self.rows) != 1 or self.header_row is not None:
                self._error(number, 'la ligne de tirets se place juste sous la première ligne du tableau.')
                return
            self.header_row = self.rows.pop()
            return
        cells = [cell.strip() for cell in line.strip('|').split('|')]
        expected = len(self.header_row or (self.rows[0] if self.rows else cells))
        if len(cells) != expected:
            self._error(number, f'cette ligne du tableau a {len(cells)} cases au lieu de {expected}.')
        self.rows.append([self._inline(number, cell) for cell in cells])

    def _close_paragraph(self) -> None:
        if self.paragraph:
            content = self._inline(self.paragraph_line, ' '.join(self.paragraph))
            self.result.blocks.append({'type': 'paragraph', 'content': content})
            self.paragraph = []

    def _close_list(self) -> None:
        if self.items:
            self.result.blocks.append({'type': 'list', 'items': self.items})
            self.items = []

    def _close_table(self) -> None:
        if self.rows or self.header_row:
            self.result.blocks.append({'type': 'table', 'header': self.header_row, 'rows': self.rows})
            self.rows, self.header_row = [], None

    def _inline(self, number: int, text: str) -> list[dict]:
        nodes: list[dict] = []
        position = 0
        for match in _INLINE.finditer(text):
            self._text(nodes, number, text[position:match.start()])
            if match.group('bold') is not None:
                nodes.append({'type': 'bold', 'content': self._inline(number, match.group('bold'))})
            elif match.group('href') is not None:
                nodes.append(self._link(number, match.group('label'), match.group('href')))
            else:
                nodes.append(self._variable(number, match.group('variable')))
            position = match.end()
        self._text(nodes, number, text[position:])
        return nodes

    def _text(self, nodes: list[dict], number: int, value: str) -> None:
        if not value:
            return
        if '**' in value:
            self._error(number, '« ** » sans sa fermeture : le gras s\'écrit **ainsi**.')
        if '{{' in value or '}}' in value:
            self._error(number, 'une variable s\'écrit {{ nom }}, avec un nom de la liste.')
        nodes.append({'type': 'text', 'value': value})

    def _link(self, number: int, label: str, href: str) -> dict:
        if not (href.startswith('/') and not href.startswith('//')) and not href.startswith('#'):
            self._error(number, f'le lien « {href} » doit être une page du site (« /cgu ») ou une ancre (« #annexe-1 »).')
        return {'type': 'link', 'href': href, 'content': self._inline(number, label)}

    def _variable(self, number: int, name: str) -> dict:
        if name not in INLINE_VARIABLES:
            known = 'un bloc, à placer seul sur sa ligne' if name in BLOCK_VARIABLES else 'inconnue'
            self._error(number, f'la variable « {{{{ {name} }}}} » est {known}.')
        return {'type': 'variable', 'name': name}

    def _error(self, number: int, message: str) -> None:
        self.result.errors.append(f'Ligne {number} : {message}')


def _is_block_variable(line: str) -> bool:
    return bool(_VARIABLE.fullmatch(line))
