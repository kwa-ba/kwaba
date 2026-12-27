"""Card of a guest, opened with its personal link, without an account."""
import uuid
from dataclasses import dataclass, field

from apps.billetterie.application.guest_service import GuestService
from apps.billetterie.application.ports import Clock, EventRepository, InvitationRepository
from apps.billetterie.domain import changes, guests, invitation
from apps.billetterie.domain.changes import News
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.entry import Pass
from apps.billetterie.domain.exceptions import InvitationRefused, TransitionRefused
from apps.billetterie.domain.guests import Household
from apps.billetterie.domain.invitation import ACCEPTED, GuestPhone


@dataclass
class Card:
    event: Event
    household: Household
    state: str
    own_phone: GuestPhone | None
    # Accepted phones
    phones: int
    can_answer: bool
    passes: list[Pass] = field(default_factory=list)
    # What changed since the household was invited
    news: list[News] = field(default_factory=list)


class InvitationService:
    def __init__(self, events: EventRepository, invitations: InvitationRepository, guest_list: GuestService, clock: Clock):
        self.events = events
        self.invitations = invitations
        self.guest_list = guest_list
        self.clock = clock

    def open(self, token: str, key: str) -> Card | None:
        found = self._find(token)
        if found is None:
            return None
        event, household = found
        phones = self.invitations.phones(household.id)
        if household.coming is not None and not phones and event.status != 'cancelled':
            # Answer noted by the team: the first phone that opens the link becomes the one of the household
            phones = self._accept_first(household, key)
        state = invitation.state(event, phones, key)
        now = self.clock.now()
        can_answer = (state == invitation.OPEN and now <= guests.answers_until(event)
                      and now < min(m.starts_at for m in event.moments))
        own = invitation.own_phone(phones, key)
        made = self.events.changes(event.id)
        shown = state == invitation.OPEN or (own is not None and own.status == ACCEPTED)
        if shown and changes.must_tell(event, made, household.last_told, household.moment_ids):
            # The card says it first: nobody has to call this household any more
            self.guest_list.guests.set_warned(household.id, now)
        known = [n for n in changes.news(event, made, household.first_told) if n.moment.id in household.moment_ids]
        return Card(event, household, state, own, sum(p.status == ACCEPTED for p in phones), can_answer,
                    self.invitations.passes(household.id) if state == invitation.OPEN else [], known)

    def answer(self, token: str, key: str, coming: list[uuid.UUID], people: int, children: int) -> Card | None:
        found = self._find(token)
        if found is None:
            return None

        def action(household: Household, event: Event) -> None:
            # Under the lock of the event: two phones never both become the first one
            phones = self.invitations.phones(household.id)
            if invitation.state(event, phones, key) != invitation.OPEN:
                raise InvitationRefused(invitation.NOT_THIS_PHONE)
            guests.answer(household, event, coming, people, children,
                          guests.HELPER if household.helper_name else guests.ONLINE, self.clock.now())
            if not phones or not invitation.own_phone(phones, key):
                self.invitations.add_phone(GuestPhone(household.id, invitation.key_print(key), ACCEPTED))

        self.guest_list.apply(found[0].id, found[1].id, action)
        return self.open(token, key)

    def ask_access(self, token: str, key: str, person: str) -> Card | None:
        found = self._find(token)
        if found is None:
            return None

        def action(household: Household, event: Event) -> None:
            phones = self.invitations.phones(household.id)
            if invitation.state(event, phones, key) == invitation.OTHER_PHONE:
                asked = invitation.new_request(phones, household.id, key, person)
                if asked:
                    self.invitations.add_phone(asked)

        self.guest_list.apply(found[0].id, found[1].id, action)
        return self.open(token, key)

    def ask_call(self, token: str, key: str) -> Card | None:
        found = self._find(token)
        if found is None:
            return None

        def action(household: Household, event: Event) -> None:
            if invitation.state(event, self.invitations.phones(household.id), key) != invitation.OPEN:
                raise InvitationRefused(invitation.NOT_THIS_PHONE)
            household.call_asked_at = self.clock.now()

        self.guest_list.apply(found[0].id, found[1].id, action)
        return self.open(token, key)

    # Team and host

    def requests(self, event_id: uuid.UUID) -> list[GuestPhone]:
        return self.invitations.requests(event_id)

    def decide(self, event_id: uuid.UUID, phone_id: uuid.UUID, accepted: bool) -> bool:
        """Accepting a phone never adds a place."""
        return self.invitations.set_status(event_id, phone_id, ACCEPTED if accepted else invitation.REFUSED)

    def renew(self, event_id: uuid.UUID, household_id: uuid.UUID) -> bool:
        """New link and new QR code (R8): the former ones stop working, the people already in stay in."""
        def action(household: Household, event: Event) -> None:
            fresh = Household(event_id=event.id, name='', places=1, moment_ids=[])
            # Still to be told if the date changes before the new link is sent
            household.warned_at = household.last_told
            household.token, household.sent_at, household.reminded_at = fresh.token, None, None
            self.invitations.renew(household.id)

        return self.guest_list.apply(event_id, household_id, action)

    def set_card(self, event_id: uuid.UUID, data: dict) -> Event | None:
        card = invitation.check_card(data)

        def change(event: Event) -> None:
            guests.check_private(event)
            event.card = card

        return self.events.change(event_id, change)

    def _accept_first(self, household: Household, key: str) -> list[GuestPhone]:
        def action(locked: Household, event: Event) -> None:
            if not self.invitations.phones(locked.id):
                self.invitations.add_phone(GuestPhone(locked.id, invitation.key_print(key), ACCEPTED))

        try:
            self.guest_list.apply(household.event_id, household.id, action)
        except TransitionRefused:
            # Cancelled in the meantime
            pass
        return self.invitations.phones(household.id)

    def _find(self, token: str) -> tuple[Event, Household] | None:
        household = self.guest_list.guests.of_link(token)
        event = self.events.get(household.event_id) if household else None
        return (event, household) if event and invitation.visible(event) else None
