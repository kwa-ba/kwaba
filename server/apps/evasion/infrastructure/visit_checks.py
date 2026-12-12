"""Evasion in the registry of visit checks of the verifications module (ADR-060): the agent's grid and verdicts."""
import uuid

from apps.evasion.application.check_service import CheckService
from apps.evasion.domain.answers import files_in
from apps.evasion.domain.entities import Offer
from apps.evasion.domain.exceptions import CheckRefused
from apps.evasion.infrastructure.container import catalog_service, check_service
from apps.evasion.infrastructure.files import stored_files
from apps.evasion.infrastructure.presenters import shown_value
from apps.verifications import api as verifications
from shared.language.translated import resolve

NAME = 'evasion'
# Shown in the agent's space, which is in French only
LANGUAGE = 'fr'
REFUSALS = {
    'not_to_check': "Cette offre n'attend pas de contrôle.",
    'verdict_expected': 'Indiquez si l’offre est conforme.',
    'note_too_short': "Expliquez à l'hôte ce qui n'est pas conforme (10 caractères au moins).",
    'invalid': 'Format invalide.',
}


def agent_file_url(listing_id, file_id) -> str:
    return f'/api/v1/evasion/agent/listings/{listing_id}/files/{file_id}/'


def _item(service: CheckService, offer: Offer, collection_names: dict) -> dict:
    version = service.version_of(offer)
    checked = version.checked_by_agent() if version else []
    files = stored_files(files_in(version, offer.data)) if version else {}
    fields = []
    for definition in checked:
        value = offer.data.get(definition.code)
        shown = shown_value(definition, value, files, LANGUAGE) if value not in (None, '', []) else None
        if definition.type == 'document':
            shown = [agent_file_url(offer.listing_id, i) for i in value or []]
        fields.append({'code': definition.code, 'label': resolve(definition.label, LANGUAGE),
                       'help': resolve(definition.help, LANGUAGE), 'type': definition.type,
                       'agent_check': definition.agent_check, 'value': value, 'shown': shown})
    return {'item': offer.collection, 'title': f"Kwa-Ba Évasion · {collection_names.get(offer.collection, '')}",
            'mode': offer.check_mode, 'zone': offer.zone, 'fields': fields}


def _checklist(listing_ids: list[str]) -> dict[str, list[dict]]:
    service = check_service()
    names = {c.code: resolve(c.name, LANGUAGE) for c in catalog_service().collections.all()}
    return {listing_id: [_item(service, o, names) for o in offers]
            for listing_id, offers in service.checklist(listing_ids).items()}


def _record(listing_id: str, verdicts: dict, agent_id: uuid.UUID) -> None:
    try:
        check_service().record(uuid.UUID(listing_id), verdicts, agent_id)
    except CheckRefused as refusal:
        raise verifications.CheckRefused(
            {item: REFUSALS.get(key, key) for item, key in refusal.errors.items()}) from None


def register() -> None:
    verifications.register_visit_check(verifications.VisitCheck(
        name=NAME, extra_minutes=lambda ids: check_service().extra_minutes(ids), checklist=_checklist,
        pending=lambda: check_service().pending(), record=_record))
