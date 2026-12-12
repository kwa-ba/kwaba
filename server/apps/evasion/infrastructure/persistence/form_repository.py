"""Form versions in PostgreSQL (ADR-059): a version and its fields are written once."""
from django.db import transaction

from apps.evasion.application.ports import FormRepository
from apps.evasion.domain.fields import FieldDefinition, FormVersion

from .models import EvasionFieldDefinitionModel, EvasionFormVersionModel

DEFINITION_FIELDS = ('code', 'label', 'help', 'type', 'options', 'required', 'traveller_visible', 'agent_check',
                     'filterable', 'disqualifying', 'depends_on', 'position', 'display_role')


def _version(model: EvasionFormVersionModel) -> FormVersion:
    fields = [FieldDefinition(**{name: getattr(f, name) for name in DEFINITION_FIELDS}) for f in model.fields.all()]
    return FormVersion(collection=model.collection_id, number=model.number, fields=fields,
                       published_at=model.published_at)


class DjangoFormRepository(FormRepository):
    def current(self, collection: str) -> FormVersion | None:
        model = (EvasionFormVersionModel.objects.filter(collection_id=collection).prefetch_related('fields')
                 .order_by('-number').first())
        return _version(model) if model else None

    def get(self, collection: str, number: int) -> FormVersion | None:
        model = (EvasionFormVersionModel.objects.filter(collection_id=collection, number=number)
                 .prefetch_related('fields').first())
        return _version(model) if model else None

    def numbers(self, collection: str) -> list[int]:
        return list(EvasionFormVersionModel.objects.filter(collection_id=collection).values_list('number', flat=True))

    @transaction.atomic
    def publish(self, version: FormVersion) -> FormVersion:
        model = EvasionFormVersionModel.objects.create(collection_id=version.collection, number=version.number,
                                                       published_at=version.published_at)
        EvasionFieldDefinitionModel.objects.bulk_create(
            EvasionFieldDefinitionModel(version=model, **{name: getattr(d, name) for name in DEFINITION_FIELDS})
            for d in version.fields)
        return self.get(version.collection, version.number)
