"""Fields of an Evasion collection, defined in the database and grouped in form versions (ADR-059). One definition
feeds the host's form, the traveller's page, the agent's grid and the search filters."""
from dataclasses import dataclass, field
from datetime import datetime

TEXT, NUMBER, YES_NO, CHOICE, PHOTO, DOCUMENT, PHONE = 'text', 'number', 'yes_no', 'choice', 'photo', 'document', 'phone'
FIELD_TYPES = (TEXT, NUMBER, YES_NO, CHOICE, PHOTO, DOCUMENT, PHONE)
FILE_TYPES = (PHOTO, DOCUMENT)

# How the agent checks an answer: not at all, at the visit, or remotely (a phone call, a document)
NO_CHECK, AT_VISIT, REMOTE = 'none', 'visit', 'remote'
AGENT_CHECKS = (NO_CHECK, AT_VISIT, REMOTE)

# Special displays of the website and the app
VITAL_COMMITMENT, HOST_NOTES, BOARD, SWIMMING_SAFETY, ALL_INCLUSIVE_BADGE = (
    'vital_commitment', 'host_notes', 'board', 'swimming_safety', 'all_inclusive_badge')
DISPLAY_ROLES = ('', VITAL_COMMITMENT, HOST_NOTES, BOARD, SWIMMING_SAFETY, ALL_INCLUSIVE_BADGE)


@dataclass
class FieldDefinition:
    """A question of a collection. `options` depends on the type:
    - text: max_length;
    - number: min, max, unit (translated);
    - choice: choices [{code, label (translated)}], multiple;
    - photo, document: max_files.
    """
    code: str
    label: dict[str, str]
    type: str
    help: dict[str, str] = field(default_factory=dict)
    options: dict = field(default_factory=dict)
    required: bool = False
    traveller_visible: bool = False
    agent_check: str = NO_CHECK
    filterable: bool = False
    disqualifying: bool = False
    depends_on: str = ''
    position: int = 0
    display_role: str = ''

    @property
    def is_checked_by_agent(self) -> bool:
        return self.agent_check != NO_CHECK

    def choice_codes(self) -> list[str]:
        return [choice['code'] for choice in self.options.get('choices', [])]


@dataclass
class FormVersion:
    """The fields of a collection at one time. Published once, never changed: a change is a new version."""
    collection: str
    number: int
    fields: list[FieldDefinition]
    published_at: datetime | None = None

    def by_code(self) -> dict[str, FieldDefinition]:
        return {definition.code: definition for definition in self.fields}

    def checked_by_agent(self) -> list[FieldDefinition]:
        return [definition for definition in self.fields if definition.is_checked_by_agent]


def definition_errors(fields: list[FieldDefinition]) -> dict[str, list[str]]:
    """What is wrong in a set of definitions the team wants to publish (French, like the back-office)."""
    errors: dict[str, list[str]] = {}
    codes = [definition.code for definition in fields]
    yes_no = {definition.code for definition in fields if definition.type == YES_NO}
    for definition in fields:
        problems = []
        if codes.count(definition.code) > 1:
            problems.append('Code en double.')
        if definition.type not in FIELD_TYPES:
            problems.append('Type inconnu.')
        if definition.agent_check not in AGENT_CHECKS:
            problems.append("Contrôle par l'agent inconnu.")
        if definition.display_role not in DISPLAY_ROLES:
            problems.append("Rôle d'affichage inconnu.")
        if not (definition.label or {}).get('fr'):
            problems.append('Libellé en français obligatoire.')
        if definition.depends_on and definition.depends_on not in yes_no:
            problems.append('« Dépend de » doit désigner un champ oui/non de la même version.')
        if definition.disqualifying and not (definition.required and definition.type == YES_NO):
            problems.append('Seul un champ oui/non obligatoire peut être éliminatoire.')
        if definition.type == CHOICE and not definition.choice_codes():
            problems.append('Un choix demande au moins une option.')
        if definition.filterable and definition.type in (*FILE_TYPES, PHONE, TEXT):
            problems.append('Seuls un oui/non, un nombre ou un choix peuvent servir de filtre.')
        if problems:
            errors[definition.code or '?'] = problems
    return errors
