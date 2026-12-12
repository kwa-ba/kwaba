"""Form versions of the collections in the back-office (ADR-059): read by the section, published and applied to
existing offers by the super administrators and the admins accredited for the fields (evasion_fields)."""
from rest_framework import status
from rest_framework.response import Response

from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.domain.fields import FieldDefinition
from apps.evasion.infrastructure.container import form_service
from apps.evasion.infrastructure.persistence.form_repository import DjangoFormRepository
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable
from shared.securite.permissions import has_special_permission

PERMISSION = 'evasion_fields'


def _field_for_team(definition: FieldDefinition) -> dict:
    return {name: getattr(definition, name) for name in (
        'code', 'label', 'help', 'type', 'options', 'required', 'traveller_visible', 'agent_check', 'filterable',
        'disqualifying', 'depends_on', 'position', 'display_role')}


def _form_json(request, collection: str) -> dict | None:
    forms = DjangoFormRepository()
    current = forms.current(collection)
    return {
        'number': current.number if current else None,
        'published_at': current.published_at if current else None,
        'fields': [_field_for_team(d) for d in current.fields] if current else [],
        'versions': forms.numbers(collection),
        'offers_on_older_versions': form_service().offers_on_older_versions(collection),
        'can_edit': has_special_permission(request.user, PERMISSION),
    }


def _forbidden() -> Response:
    return Response({'detail': 'Réservé aux super administrateurs et aux admins accrédités pour les champs.'},
                    status=status.HTTP_403_FORBIDDEN)


class CollectionFormAdminView(VueAdmin):
    """GET: the current version of the collection's form. POST {fields: [...]}: publishes a new version, for the
    offers created from now on."""

    def get(self, request, code):
        if form_service().collections.get(code) is None:
            return introuvable('Collection')
        return Response(_form_json(request, code))

    def post(self, request, code):
        if not has_special_permission(request.user, PERMISSION):
            return _forbidden()
        try:
            version = form_service().publish(code, request.data.get('fields'))
        except CatalogRefused as refusal:
            return Response(refusal.errors, status=status.HTTP_400_BAD_REQUEST)
        if version is None:
            return introuvable('Collection')
        activity.record('evasion_form_published', request, actor=request.user, collection=code,
                        version=version.number, champs=len(version.fields))
        return Response(_form_json(request, code), status=status.HTTP_201_CREATED)


class CollectionFormApplyAdminView(VueAdmin):
    """POST {expected}: moves the offers still on an older version to the current one. `expected` is the count the
    screen showed: a different count refuses, so that nobody applies more than what was read."""

    def post(self, request, code):
        if not has_special_permission(request.user, PERMISSION):
            return _forbidden()
        service = form_service()
        if service.collections.get(code) is None:
            return introuvable('Collection')
        count = service.offers_on_older_versions(code)
        if request.data.get('expected') != count:
            return Response({'expected': [f'{count} offre(s) concernée(s) : relisez avant de confirmer.']},
                            status=status.HTTP_409_CONFLICT)
        moved, to_review = service.apply_to_existing(code)
        activity.record('evasion_form_applied', request, actor=request.user, collection=code, offres=moved,
                        a_revoir=to_review)
        return Response({'moved': moved, 'to_review': to_review, **_form_json(request, code)})
