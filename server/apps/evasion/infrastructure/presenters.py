"""Offers and forms as the API sends them (ADR-059): definitions resolved in the language of the request, answers
shown to travellers only for their visible fields, documents never."""
from apps.evasion.application.ports import StoredFile
from apps.evasion.domain.entities import Draft, Offer
from apps.evasion.domain.fields import CHOICE, DOCUMENT, HOST_NOTES, PHOTO, FieldDefinition, FormVersion
from shared.language.translated import resolve

SEASIDE_LEGACY = ('view', 'board_type', 'inclusions', 'supervised_beach', 'swimming_rules')


def _options(definition: FieldDefinition, language: str) -> dict:
    options = dict(definition.options)
    if 'choices' in options:
        options['choices'] = [{'code': c['code'], 'label': resolve(c.get('label'), language)} for c in options['choices']]
    if 'unit' in options:
        options['unit'] = resolve(options['unit'], language)
    return options


def field_data(definition: FieldDefinition, language: str) -> dict:
    return {
        'code': definition.code, 'label': resolve(definition.label, language),
        'help': resolve(definition.help, language), 'type': definition.type,
        'options': _options(definition, language), 'required': definition.required,
        'traveller_visible': definition.traveller_visible, 'agent_check': definition.agent_check,
        'filterable': definition.filterable, 'disqualifying': definition.disqualifying,
        'depends_on': definition.depends_on, 'display_role': definition.display_role,
    }


def form_data(version: FormVersion, language: str) -> dict:
    return {'number': version.number, 'fields': [field_data(d, language) for d in version.fields]}


def _shown_value(definition: FieldDefinition, value, files: dict[str, StoredFile], language: str):
    if definition.type == CHOICE:
        labels = {c['code']: resolve(c.get('label'), language) for c in definition.options.get('choices', [])}
        return [labels.get(v, v) for v in value] if isinstance(value, list) else labels.get(value, value)
    if definition.type == PHOTO:
        return [files[i].url for i in value if i in files]
    return value


def offer_for_travellers(offer: Offer, version: FormVersion, files: dict[str, StoredFile], language: str) -> dict:
    """What travellers read: the visible answers, the host's notes apart (never as included in the price). Bord de
    mer keeps its former keys while the website and the app move to the definitions."""
    answers, host_notes = [], ''
    for definition in version.fields:
        value = offer.data.get(definition.code)
        if value in (None, '', []):
            continue
        if definition.display_role == HOST_NOTES:
            host_notes = value
            continue
        if definition.type == DOCUMENT or not definition.traveller_visible:
            continue
        answers.append({'code': definition.code, 'label': resolve(definition.label, language), 'type': definition.type,
                        'display_role': definition.display_role, 'value': value,
                        'shown': _shown_value(definition, value, files, language)})
    data = {'listing_id': str(offer.listing_id), 'collection': offer.collection, 'zone': offer.zone,
            'country': offer.country, 'answers': answers, 'host_notes': host_notes}
    if offer.collection == 'seaside':
        data['coastal_zone'] = offer.zone
        data.update({code: offer.data.get(code, [] if code == 'inclusions' else None) for code in SEASIDE_LEGACY})
        data['view'] = data['view'] or ''
        data['swimming_rules'] = data['swimming_rules'] or ''
    return data


def offer_for_host(offer: Offer, files: dict[str, StoredFile]) -> dict:
    """The offer as its host reads it: status, review, the team's removal and its reason (ADR-050)."""
    removal = {'removed_at': offer.removed_at, 'reason': offer.removal_reason} if offer.is_removed else None
    return {
        'listing_id': str(offer.listing_id), 'collection': offer.collection, 'zone': offer.zone,
        'country': offer.country, 'status': offer.status, 'recheck_mode': offer.recheck_mode,
        'needs_review': offer.needs_review, 'review_reason': offer.review_reason, 'form_version': offer.form_version,
        'data': offer.data, 'files': {i: {'kind': f.kind, 'url': f.url} for i, f in files.items()},
        'removal': removal, 'updated_at': offer.updated_at,
    }


def draft_for_host(draft: Draft, missing: list[str]) -> dict:
    return {'collection': draft.collection, 'data': draft.data, 'missing': missing, 'updated_at': draft.updated_at}
