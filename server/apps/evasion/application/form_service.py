"""Form versions of the collections (ADR-059): published by the super administrators and the admins accredited for
the fields, applied to existing offers only by an explicit action."""
from apps.evasion.application import form_input
from apps.evasion.application.ports import Clock, CollectionRepository, FormRepository, OfferRepository
from apps.evasion.domain import answers as answer_rules
from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.domain.fields import FormVersion, definition_errors

FORM_CHANGED = 'form_changed'


class FormService:
    def __init__(self, *, forms: FormRepository, collections: CollectionRepository, offers: OfferRepository,
                 clock: Clock):
        self.forms = forms
        self.collections = collections
        self.offers = offers
        self.clock = clock

    def publish(self, collection: str, fields) -> FormVersion | None:
        """A new version of the collection's form, for the offers created from now on."""
        if self.collections.get(collection) is None:
            return None
        definitions, errors = form_input.definitions(fields)
        for code, problems in definition_errors(definitions).items():
            errors.setdefault(code, []).extend(problems)
        if errors:
            raise CatalogRefused(errors)
        current = self.forms.current(collection)
        number = current.number + 1 if current else 1
        return self.forms.publish(FormVersion(collection=collection, number=number, fields=definitions,
                                              published_at=self.clock.now()))

    def offers_on_older_versions(self, collection: str) -> int:
        """How many offers an « apply to existing offers » would move (shown before the action)."""
        current = self.forms.current(collection)
        return len(self.offers.on_older_versions(collection, current.number)) if current else 0

    def apply_to_existing(self, collection: str) -> tuple[int, int]:
        """Moves the offers to the current version, answers kept. (moved, to review): an offer whose answers no
        longer complete the new version is marked to review."""
        current = self.forms.current(collection)
        if current is None:
            return 0, 0
        moved = to_review = 0
        for offer in self.offers.on_older_versions(collection, current.number):
            cleaned, errors = answer_rules.check(current, offer.data)
            offer.data, offer.form_version = cleaned, current.number
            if errors:
                offer.mark_for_review(FORM_CHANGED)
                to_review += 1
            self.offers.save(offer)
            moved += 1
        return moved, to_review
