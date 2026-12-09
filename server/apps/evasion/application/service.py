"""Use cases of the Evasion offers (ADR-059): what a listing may join, the host's answers, drafts, what travellers
see, and the team's removal (ADR-050)."""
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.ports import Clock, DraftRepository, FileStore, FormRepository, ListingLookup, OfferRepository
from apps.evasion.domain import answers as answer_rules
from apps.evasion.domain import rules
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.collections import cross_rule_errors
from apps.evasion.domain.entities import Draft, Offer
from apps.evasion.domain.exceptions import AnswersRefused, OfferRefused, RemovedByTeam
from apps.evasion.domain.fields import FILE_TYPES, FormVersion
from apps.evasion.domain.places import Opening, Zone

# Bord de mer: the zones of the site settings and of the former back-office screen, during the transition
SEASIDE = 'seaside'

UNKNOWN_FILE = 'field_unknown_file'


@dataclass
class Proposal:
    """What the host is offered for a listing: its zone (deduced or to choose), the collections it may join with
    their current form, and what was already entered."""
    zone: str | None
    zone_deduced: bool
    zone_choices: list[Zone]
    collections: list[tuple[Collection, FormVersion]]
    offers: list[Offer] = field(default_factory=list)
    drafts: list[Draft] = field(default_factory=list)


class EvasionService:
    def __init__(self, *, offers: OfferRepository, drafts: DraftRepository, forms: FormRepository, files: FileStore,
                 catalog: CatalogService, listings: ListingLookup, clock: Clock, is_module_active: Callable[[], bool]):
        self.offers = offers
        self.drafts = drafts
        self.forms = forms
        self.files = files
        self.catalog = catalog
        self.listings = listings
        self.clock = clock
        self.is_module_active = is_module_active

    # Bord de mer zones, during the transition

    def switched_open_zones(self) -> list[str]:
        return self.catalog.open_zone_codes(SEASIDE)

    def open_zones(self) -> list[str]:
        return self.switched_open_zones() if self.is_module_active() else []

    def switch_zone(self, code: str, is_open: bool, by_id: uuid.UUID) -> Opening | None:
        return self.catalog.switch_opening(SEASIDE, code, is_open, by_id)

    # What a listing may join

    def zone_of_listing(self, listing: dict) -> str | None:
        return self.catalog.zone_of(listing.get('city', ''), listing.get('location', ''))

    def proposal(self, listing: dict, chosen_zone: str = '') -> Proposal:
        """The zone comes from the localities; without a match, the host chooses among the zones open for a
        collection that accepts the listing's type."""
        deduced = self.zone_of_listing(listing)
        open_pairs = self.catalog.openings.open_pairs()
        accepting = [c for c in self.catalog.active_collections() if c.accepts(listing['type'])]
        choices = [z for z in self.catalog.zones.all()
                   if any((c.code, z.code) in open_pairs for c in accepting)] if deduced is None else []
        zone = deduced or (chosen_zone if chosen_zone in {z.code for z in choices} else None)
        proposable = []
        for collection in accepting:
            version = self.forms.current(collection.code)
            if version and rules.is_proposable(collection, listing['type'], zone, open_pairs):
                proposable.append((collection, version))
        return Proposal(zone=zone, zone_deduced=deduced is not None, zone_choices=choices, collections=proposable,
                        offers=self.offers.of_listing(listing['id']), drafts=self.drafts.of_listing(listing['id']))

    # The host's answers

    def save_offer(self, listing: dict, collection: str, data: dict, chosen_zone: str = '') -> Offer:
        """Creates the offer once complete (declared), or replaces its answers. A removal by the team stays."""
        current = self.offers.get(listing['id'], collection)
        proposal = self.proposal(listing, chosen_zone or (current.zone if current else ''))
        versions = dict((c.code, v) for c, v in proposal.collections)
        if collection not in versions:
            raise OfferRefused('evasion.collection_not_proposable')
        if current is None and len(proposal.offers) >= rules.MAX_COLLECTIONS_PER_LISTING:
            raise OfferRefused('evasion.too_many_collections')
        version = self.forms.get(collection, current.form_version) if current else versions[collection]
        cleaned = self._checked_answers(listing, collection, version, data)
        zone = proposal.zone
        country = self.catalog.zones.get(zone).country
        if current is None:
            offer = Offer(listing_id=listing['id'], collection=collection, zone=zone, country=country,
                          form_version=version.number, data=cleaned)
        else:
            offer = current
            offer.zone, offer.country = zone, country
            offer.replace_answers(version, cleaned)
        saved = self.offers.save(offer)
        self.drafts.delete(listing['id'], collection)
        return saved

    def _checked_answers(self, listing: dict, collection: str, version: FormVersion, data: dict) -> dict:
        cleaned, errors = answer_rules.check(version, data)
        errors.update({code: key for code, key in cross_rule_errors(collection, listing, cleaned).items()
                       if code not in errors})
        known = self.files.of_listing(listing['id'], answer_rules.files_in(version, cleaned))
        for definition in version.fields:
            if definition.type not in FILE_TYPES:
                continue
            sent = cleaned.get(definition.code) or []
            if any(file_id not in known or known[file_id].collection != collection for file_id in sent):
                errors.setdefault(definition.code, UNKNOWN_FILE)
        if errors:
            raise AnswersRefused(errors)
        return cleaned

    def save_draft(self, listing: dict, collection: str, data: dict) -> tuple[Draft, list[str]]:
        """Keeps what the host entered so far, and says what is still missing."""
        version = self.forms.current(collection)
        if version is None:
            raise OfferRefused('evasion.collection_not_proposable')
        kept = {d.code: data[d.code] for d in version.fields if isinstance(data, dict) and d.code in data}
        draft = self.drafts.save(Draft(listing_id=listing['id'], collection=collection, data=kept,
                                       updated_at=self.clock.now()))
        return draft, answer_rules.missing(version, kept)

    def delete_by_host(self, listing_id: uuid.UUID, collection: str) -> None:
        """The host takes the listing out of a collection. Not an offer taken out by the team: deleting it then saving
        a new one would put it back without the team."""
        offer = self.offers.get(listing_id, collection)
        if offer is not None and offer.is_removed:
            raise RemovedByTeam()
        self.offers.delete(listing_id, collection)
        self.drafts.delete(listing_id, collection)

    def review_listing(self, listing: dict) -> list[Offer]:
        """After a change of type or place of the listing: offers no longer possible are marked to review."""
        zone = self.zone_of_listing(listing)
        open_pairs = self.catalog.openings.open_pairs()
        marked = []
        for offer in self.offers.of_listing(listing['id']):
            collection = self.catalog.collections.get(offer.collection)
            reason = rules.review_reason(collection, listing['type'], zone or offer.zone, open_pairs, offer.zone)
            if reason and not offer.needs_review:
                offer.mark_for_review(reason)
                marked.append(self.offers.save(offer))
        return marked

    def review_collection(self, collection: Collection) -> int:
        """After the team took a type out of a collection: its offers of that type are marked to review."""
        listings = self.listings.listings({o.listing_id for o in self.offers.of_collection(collection.code)})
        count = 0
        for offer in self.offers.of_collection(collection.code):
            listing = listings.get(offer.listing_id)
            if listing and not collection.accepts(listing['type']) and not offer.needs_review:
                offer.mark_for_review(rules.TYPE_NOT_ACCEPTED)
                self.offers.save(offer)
                count += 1
        return count

    # Reading

    def offers_of(self, listing_id: uuid.UUID) -> list[Offer]:
        return self.offers.of_listing(listing_id)

    def offer(self, listing_id: uuid.UUID, collection: str) -> Offer | None:
        return self.offers.get(listing_id, collection)

    def visible_offers(self, listing_ids: Iterable[uuid.UUID]) -> list[Offer]:
        """Offers travellers see for these listings (one query for the offers, one for the listings)."""
        if not self.is_module_active():
            return []
        found = self.offers.of_listings(listing_ids)
        published = self.listings.published({o.listing_id for o in found})
        active = {c.code for c in self.catalog.active_collections()}
        open_pairs = self.catalog.openings.open_pairs()
        return [o for o in found if rules.is_visible_to_traveller(
            o, collection_active=o.collection in active, zone_open=(o.collection, o.zone) in open_pairs,
            listing_published=o.listing_id in published)]

    # The team (ADR-050)

    def remove_offer(self, listing_id: uuid.UUID, collection: str, reason: str, by_id: uuid.UUID) -> Offer | None:
        offer = self.offers.get(listing_id, collection)
        if offer is None:
            return None
        offer.remove(reason, by_id, self.clock.now())
        return self.offers.save(offer)

    def restore_offer(self, listing_id: uuid.UUID, collection: str) -> Offer | None:
        offer = self.offers.get(listing_id, collection)
        if offer is None:
            return None
        offer.restore()
        return self.offers.save(offer)
