"""What keeps a host's pending listings out of the agents' visit queue (ADR-064). One place for the queue, the host
space and the back-office, so that they never disagree."""
import uuid
from collections.abc import Iterable

from apps.contrats import api as contrats
from apps.documents import api as documents
from apps.users import api as users

from .models import PieceIdentiteModel

APPLICATION_REFUSED = 'candidature_refusee'
IDENTITY_MISSING = 'identite_absente'
IDENTITY_UNDER_CHECK = 'identite_en_controle'
IDENTITY_REFUSED = 'identite_refusee'
AGREEMENT_NOT_SIGNED = 'contrat_non_signe'

_IDENTITY_BLOCKERS = {'soumise': IDENTITY_UNDER_CHECK, 'refusee': IDENTITY_REFUSED}


def agreement_required() -> bool:
    """The host agreement becomes required as soon as Kwa-Ba is registered (RCCM and NIF filled in)."""
    return documents.societe_immatriculee()


def visit_blockers(host_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, str | None]:
    """For each host, the first thing to do before an agent can visit their pending listings, in the order the host
    does it; None when nothing blocks. Four queries whatever the number of hosts."""
    ids = set(host_ids)
    refused = users.candidatures_refusees(ids)
    identity = dict(PieceIdentiteModel.objects.filter(hote_id__in=ids).values_list('hote_id', 'statut'))
    signed = contrats.hotes_ayant_signe(ids) if agreement_required() else ids
    blockers: dict[uuid.UUID, str | None] = {}
    for host_id in ids:
        status = identity.get(host_id, 'absente')
        if host_id in refused:
            blockers[host_id] = APPLICATION_REFUSED
        elif status != 'verifiee':
            blockers[host_id] = _IDENTITY_BLOCKERS.get(status, IDENTITY_MISSING)
        elif host_id not in signed:
            blockers[host_id] = AGREEMENT_NOT_SIGNED
        else:
            blockers[host_id] = None
    return blockers


def hosts_ready_for_visit(host_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    return {host_id for host_id, blocker in visit_blockers(host_ids).items() if blocker is None}
