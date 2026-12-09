"""Field definitions sent by the team in the back-office, read into domain definitions (French messages)."""
from apps.evasion.application import catalog_input as check
from apps.evasion.domain.fields import FieldDefinition

BOOLEANS = ('required', 'traveller_visible', 'filterable', 'disqualifying')
MAX_FIELDS = 60


def definitions(value) -> tuple[list[FieldDefinition], dict[str, list[str]]]:
    """(definitions, errors by field code or by key `fields`)."""
    if not isinstance(value, list) or not value or len(value) > MAX_FIELDS:
        return [], {'fields': [f'Liste de 1 à {MAX_FIELDS} champs attendue.']}
    found, errors = [], {}
    for position, item in enumerate(value):
        if not isinstance(item, dict):
            errors[f'#{position}'] = ["Champ attendu sous forme d'objet."]
            continue
        field_errors: dict = {}
        code = check.code(item.get('code'), field_errors)
        definition = FieldDefinition(
            code=code,
            label=check.text_in_languages(item.get('label', {}), 'label', field_errors),
            help=check.text_in_languages(item.get('help', {}), 'help', field_errors),
            type=item.get('type') if isinstance(item.get('type'), str) else '',
            options=item.get('options') if isinstance(item.get('options'), dict) else {},
            agent_check=item.get('agent_check') or 'none',
            depends_on=item.get('depends_on') or '',
            display_role=item.get('display_role') or '',
            position=position,
            **{name: item.get(name) is True for name in BOOLEANS},
        )
        if field_errors:
            errors[code or f'#{position}'] = [message for messages in field_errors.values() for message in messages]
        found.append(definition)
    return found, errors
