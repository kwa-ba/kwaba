"""An Evasion offer: a listing presented in one collection (ADR-059)."""
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from apps.evasion.domain.answers import changed_checked_fields
from apps.evasion.domain.fields import REMOTE, FormVersion

DECLARED, VERIFIED, NON_COMPLIANT = 'declared', 'verified', 'non_compliant'
STATUSES = (DECLARED, VERIFIED, NON_COMPLIANT)
RECHECK_REMOTE, RECHECK_VISIT = 'remote', 'visit'


@dataclass
class Offer:
    """Created only when complete (qualified). Its status says what the agent found; `needs_review` says that a rule
    changed since (type taken out of the collection, listing moved): both hide it from travellers. Taken out of the
    collection by the team (ADR-050), it keeps the host's answers."""
    listing_id: uuid.UUID
    collection: str
    zone: str
    country: str
    form_version: int
    data: dict = field(default_factory=dict)
    status: str = DECLARED
    recheck_mode: str = ''
    needs_review: bool = False
    review_reason: str = ''
    removed_at: datetime | None = None
    removed_by_id: uuid.UUID | None = None
    removal_reason: str = ''
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def is_removed(self) -> bool:
        return self.removed_at is not None

    def remove(self, reason: str, by_id: uuid.UUID, at: datetime) -> None:
        self.removed_at, self.removed_by_id, self.removal_reason = at, by_id, reason

    def restore(self) -> None:
        self.removed_at, self.removed_by_id, self.removal_reason = None, None, ''

    def mark_for_review(self, reason: str) -> None:
        self.needs_review, self.review_reason = True, reason

    def replace_answers(self, version: FormVersion, answers: dict) -> None:
        """New answers from the host. A change to a field checked by the agent sends a verified (or non compliant)
        offer back to declared: remotely when every changed field is checked remotely, else at a visit."""
        changed = changed_checked_fields(version, self.data, answers)
        if changed and self.status != DECLARED:
            self.status = DECLARED
            self.recheck_mode = RECHECK_REMOTE if all(d.agent_check == REMOTE for d in changed) else RECHECK_VISIT
        self.data = answers
        self.form_version = version.number
        self.needs_review, self.review_reason = False, ''


@dataclass
class Draft:
    """Answers of an offer not complete yet: not an offer, it counts neither for the visit nor for the agent."""
    listing_id: uuid.UUID
    collection: str
    data: dict = field(default_factory=dict)
    updated_at: datetime | None = None
