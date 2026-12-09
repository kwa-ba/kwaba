"""Photos and documents sent with the answers of an offer (ADR-059): photos re-encoded without metadata and served
publicly, documents (PDF or image) kept in the private storage."""
import uuid
from collections.abc import Iterable

from apps.evasion.application.ports import FileStore, StoredFile
from apps.evasion.domain.exceptions import FileRefused
from apps.evasion.infrastructure.persistence.models import EvasionOfferFileModel
from shared.media.photos import InvalidPhoto, normalize_photo

MAX_BYTES = 10 * 1024 * 1024


def _stored(model: EvasionOfferFileModel) -> StoredFile:
    return StoredFile(id=model.id, listing_id=model.listing_id, collection=model.collection_id, field=model.field,
                      kind=model.kind, name=(model.photo or model.document).name,
                      url=model.photo.url if model.photo else '')


class DjangoFileStore(FileStore):
    def add(self, listing_id: uuid.UUID, collection: str, field: str, kind: str, upload) -> StoredFile:
        if upload.size > MAX_BYTES:
            raise FileRefused('evasion.file_too_big')
        model = EvasionOfferFileModel(listing_id=listing_id, collection_id=collection, field=field, kind=kind)
        if kind == 'photo':
            try:
                content, _, _ = normalize_photo(upload)
            except InvalidPhoto:
                raise FileRefused('evasion.not_a_photo') from None
            model.photo.save('photo.jpg', content, save=False)
            model.content_type = 'image/jpeg'
        else:
            head = upload.read(5)
            upload.seek(0)
            if head == b'%PDF-':
                model.document.save('document.pdf', upload, save=False)
                model.content_type = 'application/pdf'
            else:
                try:
                    content, _, _ = normalize_photo(upload)
                except InvalidPhoto:
                    raise FileRefused('evasion.not_a_document') from None
                model.document.save('document.jpg', content, save=False)
                model.content_type = 'image/jpeg'
        model.save()
        return _stored(model)

    def of_listing(self, listing_id: uuid.UUID, ids: Iterable[str]) -> dict[str, StoredFile]:
        wanted = [i for i in ids if _is_uuid(i)]
        found = EvasionOfferFileModel.objects.filter(listing_id=listing_id, pk__in=wanted)
        return {str(model.id): _stored(model) for model in found}


def _is_uuid(text: str) -> bool:
    try:
        uuid.UUID(str(text))
    except ValueError:
        return False
    return True


def open_document(listing_id: uuid.UUID, file_id: uuid.UUID):
    """(file, content type) of a stored file of the listing, for the host and the team; None when unknown."""
    model = EvasionOfferFileModel.objects.filter(listing_id=listing_id, pk=file_id).first()
    if model is None:
        return None
    stored = model.photo or model.document
    return stored.open('rb'), model.content_type


def stored_files(ids: Iterable[str]) -> dict[str, StoredFile]:
    """These files, whatever their listing (one query): to show the photos of a page of offers."""
    wanted = [i for i in ids if _is_uuid(i)]
    return {str(model.id): _stored(model) for model in EvasionOfferFileModel.objects.filter(pk__in=wanted)}
