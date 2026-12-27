"""Guest list in Excel or CSV: the file to fill in, and its reading."""
import csv
import io
import unicodedata
import uuid
import zipfile
from collections.abc import Iterable

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from apps.billetterie.application.guest_service import Row
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.groups import Group

HEADERS = ('Nom', 'Places', 'Téléphone', 'Sans smartphone', 'Personne de confiance', 'Téléphone de confiance', 'Invité à',
           'Note')
SIZE_MAX, UNPACKED_MAX, ROWS_MAX = 2 * 1024 * 1024, 30 * 1024 * 1024, 1000
YES, NO = {'oui', 'o', 'x', 'yes', '1', 'vrai', 'true'}, {'', 'non', 'n', 'no', '0', 'faux', 'false'}
UNREADABLE = 'Ce fichier est illisible. Envoyez un fichier Excel (.xlsx) ou CSV.'

# Other titles met in the lists of the families
KNOWN = {
    'name': ('nom', 'noms', 'foyer', 'famille', 'invite', 'invites', 'nom du foyer', 'name'),
    'places': ('places', 'place', 'nombre', 'nombre de places', 'personnes', 'nb', 'nb places'),
    'phone': ('telephone', 'tel', 'numero', 'whatsapp', 'phone', 'contact'),
    'no_smartphone': ('sans smartphone',),
    'helper_name': ('personne de confiance',),
    'helper_phone': ('telephone de confiance', 'telephone de la personne de confiance'),
    'moments': ('invite a', 'moments', 'moment'),
    'group': ('groupe', 'cote'),
    'note': ('note', 'notes', 'remarque', 'remarques'),
}


class UnreadableFile(Exception):
    """Message for the team."""


def _plain(value) -> str:
    text = unicodedata.normalize('NFD', str(value or '')).casefold()
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).replace('.', ' ').split())


def _cell(value) -> str:
    # Excel keeps a phone number or a count as 90123456.0
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = '' if value is None else str(value).strip()
    # Text protected against formulas by the exports
    return text[1:] if text[:2] in ("'+", "'=", "'-", "'@") else text


def _excel(content: bytes) -> Iterable[list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(f.file_size for f in archive.infolist()) > UNPACKED_MAX:
                raise UnreadableFile('Ce fichier est trop lourd.')
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        for row in book.worksheets[0].iter_rows(values_only=True, max_col=30, max_row=ROWS_MAX + 50):
            yield [_cell(value) for value in row]
    except UnreadableFile:
        raise
    # openpyxl raises many kinds of errors on a damaged file
    except Exception as error:
        raise UnreadableFile(UNREADABLE) from error


def _csv(content: bytes) -> Iterable[list[str]]:
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = content.decode('cp1252', errors='replace')
    if '\0' in text:
        raise UnreadableFile(UNREADABLE)
    first = text.lstrip().split('\n', 1)[0]
    delimiter = max(';,\t', key=first.count)
    try:
        for row in csv.reader(io.StringIO(text), delimiter=delimiter):
            yield [_cell(value) for value in row]
    except csv.Error as error:
        raise UnreadableFile(UNREADABLE) from error


def _yes(text: str, errors: list[str], label: str) -> bool:
    answer = _plain(text)
    if answer not in YES | NO:
        errors.append(f'{label} : écrivez oui ou non.')
    return answer in YES


def _group(text: str, groups: list[Group], default: uuid.UUID | None, errors: list[str]) -> uuid.UUID | None:
    """Group written on the line, else the one chosen for the whole file."""
    if not groups:
        return None
    if not text:
        if default is None:
            errors.append('Groupe : à choisir pour ce foyer.')
        return default
    found = next((g.id for g in groups if _plain(g.name) == _plain(text)), None)
    if found is None:
        errors.append(f'Groupe : « {text} » n’existe pas pour cet événement.')
    return found


def _row(line: int, cells: dict[str, str], event: Event, groups: list[Group], default: uuid.UUID | None) -> Row:
    errors: list[str] = []
    try:
        places = int(cells.get('places') or 1)
    except ValueError:
        places = 1
        errors.append('Places : écrivez un nombre.')
    moments = [m.id for m in event.moments]
    if cells.get('moments'):
        by_name = {_plain(m.name): m.id for m in event.moments}
        asked = [_plain(part) for part in cells['moments'].replace(';', ',').replace('+', ',').split(',') if part.strip()]
        unknown = [part for part in asked if part not in by_name]
        if unknown:
            errors.append(f'Invité à : « {unknown[0]} » n’est pas un moment de cet événement.')
        moments = [by_name[part] for part in asked if part in by_name]
    values = {'name': cells.get('name', ''), 'places': places, 'moment_ids': moments, 'phone': cells.get('phone', ''),
              'no_smartphone': _yes(cells.get('no_smartphone', ''), errors, 'Sans smartphone'),
              'helper_name': cells.get('helper_name', ''), 'helper_phone': cells.get('helper_phone', ''),
              'note': cells.get('note', ''), 'group_id': _group(cells.get('group', ''), groups, default, errors)}
    return Row(line=line, values=values, errors=errors)


def read(content: bytes, event: Event, groups: list[Group], default: uuid.UUID | None = None) -> list[Row]:
    if len(content) > SIZE_MAX:
        raise UnreadableFile('Ce fichier dépasse 2 Mo.')
    # An .xlsx is a zip archive, whatever its name; the old .xls is not read
    lines = _excel(content) if content[:2] == b'PK' else _csv(content)
    columns: dict[int, str] = {}
    rows = []
    for number, cells in enumerate(lines, 1):
        if not any(cells):
            continue
        if not columns:
            titles = [_plain(cell) for cell in cells]
            columns = {i: name for i, title in enumerate(titles) for name, known in KNOWN.items() if title in known}
            if 'name' not in columns.values():
                raise UnreadableFile('La première ligne doit contenir les titres des colonnes, dont « Nom ».')
            continue
        rows.append(_row(number, {name: cells[i] for i, name in columns.items() if i < len(cells)}, event, groups, default))
        if len(rows) > ROWS_MAX:
            raise UnreadableFile(f'{ROWS_MAX} foyers au maximum par fichier.')
    if not rows:
        raise UnreadableFile('Ce fichier ne contient aucun invité.')
    return rows


def template(event: Event, groups: list[Group]) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = 'Invités'
    sheet.append([*HEADERS, 'Groupe'] if groups else HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for letter, width in zip('ABCDEFGHI', (28, 9, 20, 17, 24, 24, 30, 30, 30), strict=True):
        sheet.column_dimensions[letter].width = width
    # As text: Excel would drop the + of a phone number
    for row in range(2, ROWS_MAX + 2):
        for column in (3, 6):
            sheet.cell(row, column).number_format = '@'
    help_sheet = book.create_sheet('Aide')
    for line in (
            ['Nom', 'Obligatoire. Le nom du foyer, par exemple Famille Mensah'],
            ['Places', 'Enfants compris. Vide : 1 place'],
            ['Téléphone', 'Huit chiffres pour le Togo, sinon avec l’indicatif, par exemple +33'],
            ['Sans smartphone', 'oui : l’équipe appelle cette personne'],
            ['Invité à', f'Vide : tout. Sinon, au choix : {", ".join(m.name for m in event.moments)}'],
            *([['Groupe', f'Au choix : {", ".join(g.name for g in groups)}. Vide : le groupe choisi au moment de l’import']] if groups else [])):
        help_sheet.append(line)
    help_sheet.column_dimensions['A'].width, help_sheet.column_dimensions['B'].width = 24, 80
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
