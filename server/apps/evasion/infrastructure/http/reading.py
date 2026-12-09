"""Offers as travellers read them, with their form version, their photos and the notice of their zone."""
from apps.evasion.domain.answers import files_in
from apps.evasion.domain.entities import Offer
from apps.evasion.infrastructure.catalog_presenters import notice_for_travellers
from apps.evasion.infrastructure.container import catalog_service
from apps.evasion.infrastructure.files import stored_files
from apps.evasion.infrastructure.persistence.form_repository import DjangoFormRepository
from apps.evasion.infrastructure.presenters import offer_for_travellers


def for_travellers(offers: list[Offer], language: str, *, with_notice: bool = False) -> list[dict]:
    forms = DjangoFormRepository()
    versions = {(o.collection, o.form_version): forms.get(o.collection, o.form_version) for o in offers}
    files = stored_files(i for o in offers for i in files_in(versions[(o.collection, o.form_version)], o.data))
    notices = {z.code: z.notice for z in catalog_service().zones.all()} if with_notice else {}
    rows = []
    for offer in offers:
        row = offer_for_travellers(offer, versions[(offer.collection, offer.form_version)], files, language)
        if with_notice:
            row['notice'] = notice_for_travellers(notices.get(offer.zone), language)
        rows.append(row)
    return rows
