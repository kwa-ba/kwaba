"""What the agent checks of the Evasion offers (ADR-060): the minutes they add to a visit, the grid, the listings
waiting for a check and the verdicts."""
import uuid
from collections.abc import Iterable

from apps.evasion.application.ports import Clock, FormRepository, OfferRepository
from apps.evasion.domain.entities import MIN_CHECK_NOTE, RECHECK_VISIT, Offer
from apps.evasion.domain.exceptions import CheckRefused
from apps.evasion.domain.fields import FormVersion

COMPLIANT = 'compliant'


class CheckService:
    def __init__(self, *, offers: OfferRepository, forms: FormRepository, clock: Clock, offer_minutes):
        self.offers = offers
        self.forms = forms
        self.clock = clock
        # Read at each call: the team changes it in the agenda settings
        self.offer_minutes = offer_minutes

    def _to_check(self, listing_ids: Iterable) -> list[Offer]:
        wanted = {i if isinstance(i, uuid.UUID) else uuid.UUID(str(i)) for i in listing_ids}
        return [o for o in self.offers.of_listings(wanted) if o.is_to_check]

    def extra_minutes(self, listing_ids: Iterable) -> int:
        """Minutes added to the visit of these listings: one share per offer to check on site."""
        on_site = [o for o in self._to_check(listing_ids) if o.check_mode == RECHECK_VISIT]
        return len(on_site) * self.offer_minutes()

    def checklist(self, listing_ids: Iterable) -> dict[str, list[Offer]]:
        grids: dict[str, list[Offer]] = {}
        for offer in self._to_check(listing_ids):
            grids.setdefault(str(offer.listing_id), []).append(offer)
        return grids

    def pending(self) -> dict[str, str]:
        """{listing id: mode}: on site as soon as one of its offers asks for it."""
        found: dict[str, str] = {}
        for offer in self.offers.to_check():
            key = str(offer.listing_id)
            found[key] = RECHECK_VISIT if RECHECK_VISIT in (found.get(key), offer.check_mode) else offer.check_mode
        return found

    def version_of(self, offer: Offer) -> FormVersion | None:
        return self.forms.get(offer.collection, offer.form_version)

    def record(self, listing_id: uuid.UUID, verdicts: dict, agent_id: uuid.UUID) -> list[Offer]:
        """`verdicts`: {collection: {'compliant': bool, 'note': str}}, for offers waiting for a check. All refused
        when one is wrong."""
        if not isinstance(verdicts, dict):
            raise CheckRefused({'verdicts': 'invalid'})
        waiting = {o.collection: o for o in self._to_check([listing_id])}
        errors, checked = {}, []
        for collection, verdict in verdicts.items():
            offer = waiting.get(collection)
            compliant = verdict.get(COMPLIANT) if isinstance(verdict, dict) else None
            note = ' '.join(str(verdict.get('note', '')).split()) if isinstance(verdict, dict) else ''
            if offer is None:
                errors[collection] = 'not_to_check'
            elif not isinstance(compliant, bool):
                errors[collection] = 'verdict_expected'
            elif not compliant and len(note) < MIN_CHECK_NOTE:
                errors[collection] = 'note_too_short'
            else:
                offer.record_check(compliant, note, agent_id, self.clock.now())
                checked.append(offer)
        if errors:
            raise CheckRefused(errors)
        return [self.offers.save(offer) for offer in checked]
