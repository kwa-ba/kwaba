"""Why listings are not on the public site, for the back-office (ADR-094). Same rule as HebergementQuerySet.publiees,
told reason by reason: a condition added there must be added here (test_offline_reasons compares the two)."""
import uuid
from collections.abc import Iterable

from apps.contrats.api import hotes_ayant_signe
from config import prelancement

from .models import HebergementModel, contrat_hote_exige

PENDING_REVIEW, REFUSED = 'pending_review', 'refused'
AGREEMENT_UNSIGNED = 'agreement_unsigned'
HIDDEN, HOST_INACTIVE, PRELAUNCH, ARCHIVED = 'hidden', 'host_inactive', 'prelaunch', 'archived'


def offline_reasons(listings: Iterable[HebergementModel]) -> dict[uuid.UUID, list[str]]:
    """Every reason per listing, none when it is online. Attach the hosts first (users.api.attacher), so that the
    accounts are not read one by one."""
    listings = list(listings)
    unsigned_hosts = _hosts_without_agreement({listing.host_id for listing in listings})
    return {listing.id: _reasons(listing, listing.host_id in unsigned_hosts) for listing in listings}


def _hosts_without_agreement(host_ids: set[uuid.UUID]) -> set[uuid.UUID]:
    return host_ids - hotes_ayant_signe(host_ids) if contrat_hote_exige() else set()


def _reasons(listing: HebergementModel, agreement_unsigned: bool) -> list[str]:
    conditions = (
        (PENDING_REVIEW, listing.statut_verification == 'en_attente'),
        (REFUSED, listing.statut_verification == 'refusee'),
        (AGREEMENT_UNSIGNED, agreement_unsigned),
        (HIDDEN, not listing.is_available),
        (HOST_INACTIVE, not (listing.host and listing.host.is_active)),
        (PRELAUNCH, prelancement.actif()),
        (ARCHIVED, listing.archivee_le is not None),
    )
    return [reason for reason, applies in conditions if applies]
