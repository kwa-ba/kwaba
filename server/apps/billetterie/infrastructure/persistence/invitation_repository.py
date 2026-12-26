import uuid

from django.core.files.base import ContentFile
from django.db import transaction

from apps.billetterie.application.ports import InvitationRepository
from apps.billetterie.domain.entry import Pass
from apps.billetterie.domain.invitation import WAITING, GuestPhone

from .entry_models import PassModel
from .entry_repository import to_pass
from .invitation_models import GuestPhoneModel, RetiredCodeModel, VoiceModel

FIELDS = ('household_id', 'key', 'status', 'person')


def _to_phone(model: GuestPhoneModel) -> GuestPhone:
    return GuestPhone(id=model.pk, created_at=model.created_at, **{name: getattr(model, name) for name in FIELDS})


class DjangoInvitationRepository(InvitationRepository):
    def phones(self, household_id: uuid.UUID) -> list[GuestPhone]:
        return [_to_phone(m) for m in GuestPhoneModel.objects.filter(household_id=household_id)]

    def add_phone(self, phone: GuestPhone) -> None:
        GuestPhoneModel.objects.create(**{name: getattr(phone, name) for name in FIELDS})

    def requests(self, event_id: uuid.UUID) -> list[GuestPhone]:
        return [_to_phone(m) for m in GuestPhoneModel.objects.filter(household__event_id=event_id, status=WAITING)]

    def set_status(self, event_id: uuid.UUID, phone_id: uuid.UUID, status: str) -> bool:
        return bool(GuestPhoneModel.objects.filter(household__event_id=event_id, pk=phone_id).update(status=status))

    def passes(self, household_id: uuid.UUID) -> list[Pass]:
        return [to_pass(m) for m in PassModel.objects.filter(household_id=household_id, cancelled=False)]

    @transaction.atomic
    def renew(self, household_id: uuid.UUID) -> None:
        GuestPhoneModel.objects.filter(household_id=household_id).delete()
        for ticket in PassModel.objects.select_for_update().filter(household_id=household_id):
            RetiredCodeModel.objects.create(code=ticket.code, ticket=ticket)
            fresh = Pass(event_id=ticket.event_id, moment_id=ticket.moment_id, label='', holder='', places=1)
            PassModel.objects.filter(pk=ticket.pk).update(code=fresh.code, token=fresh.token)


def _delete_file(voice: VoiceModel) -> None:
    storage, name = voice.file.storage, voice.file.name
    transaction.on_commit(lambda: storage.delete(name))


@transaction.atomic
def set_voice(event_id: uuid.UUID, language: str, content: bytes | None, extension: str = '') -> None:
    """Replaces the recording of a language; without content, takes it out."""
    former = VoiceModel.objects.select_for_update().filter(event_id=event_id, language=language).first()
    if former:
        _delete_file(former)
        former.delete()
    if content:
        voice = VoiceModel(event_id=event_id, language=language)
        voice.file.save(f'{uuid.uuid4().hex}.{extension}', ContentFile(content), save=False)
        voice.save()


def erase_voices(event_ids) -> None:
    for voice in VoiceModel.objects.filter(event_id__in=event_ids):
        _delete_file(voice)
        voice.delete()
