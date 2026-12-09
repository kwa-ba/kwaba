"""Evasion offers of the demo in every state the team and the agent meet (ADR-059, ADR-060): declared, not compliant,
to review, taken out by the team, and a draft. Each run puts them back in the same state. Helper of
seed_evasion_demo: the underscore keeps Django from taking it for a command."""
from apps.evasion.application.service import EvasionService
from apps.evasion.domain import rules
from apps.evasion.domain.entities import VERIFIED
from apps.evasion.infrastructure.clock import DjangoClock
from apps.users import api as users

SEASIDE = 'seaside'
# Accounts of seed_demo that act on the offers
DEMO_AGENT_EMAIL = 'agent.demo@kwa-ba.com'
DEMO_ADMIN_EMAIL = 'admin.demo@kwa-ba.com'


def _answers(board_type: str, view: str, inclusions: list[str], supervised_beach: bool | None = None,
             swimming_rules: str = '') -> dict:
    answers = {'beach_access_on_foot': True, 'board_type': board_type, 'view': view, 'inclusions': inclusions,
               'supervised_beach': supervised_beach, 'swimming_rules': swimming_rules}
    return {code: value for code, value in answers.items() if value not in (None, '')}


def _account_id(email: str):
    account = users.compte_par_email(email)
    return account.id if account else None


def declared(service: EvasionService, offer) -> None:
    """As sent by the host: waiting for the agent, at the next visit."""


def not_compliant(service: EvasionService, offer) -> None:
    offer.record_check(False, "La plage n'est pas accessible à pied : il faut traverser la route nationale. "
                              'Précisez le trajet ou retirez cet engagement.', _account_id(DEMO_AGENT_EMAIL),
                       DjangoClock().now())
    service.offers.save(offer)


def to_review(service: EvasionService, offer) -> None:
    offer.mark_for_review(rules.ZONE_CHANGED)
    service.offers.save(offer)


def taken_out(service: EvasionService, offer) -> None:
    offer.status, offer.recheck_mode = VERIFIED, ''
    service.offers.save(offer)
    service.remove_offer(offer.listing_id, SEASIDE, 'Prestations non conformes : le kayak annoncé n\'est plus proposé.',
                         _account_id(DEMO_ADMIN_EMAIL))


# Listing of seed_demo → its zone, its answers and the state its offer is put in
STATE_OFFERS = {
    'Hôtel Baguida Lagune': ('baguida', _answers('breakfast', 'lagoon', ['wifi', 'air_conditioning']), declared),
    'Auberge des Cocotiers': ('avepozo', _answers('breakfast', 'sea', ['wifi', 'sun_loungers'], False,
                                                   'Mer non surveillée : baignade déconseillée.'), not_compliant),
    'Résidence Glidji': ('aneho', _answers('breakfast', 'garden', ['pool_access', 'wifi', 'air_conditioning']),
                         to_review),
    'Villa Rive du Lac': ('agbodrafo', _answers('room_only', 'lagoon', ['pool_access', 'kayak', 'wifi']), taken_out),
}

# Listing of seed_demo → what its host entered so far, without sending it
DRAFTS = {
    'Hôtel Petit-Popo': {'beach_access_on_foot': True, 'view': 'sea'},
}


def seed_states(service: EvasionService, listing_of) -> int:
    """Creates or puts back the offers in their state and the drafts; answers how many."""
    for name, (zone, answers, put_in_state) in STATE_OFFERS.items():
        offer = service.save_offer(listing_of(name), SEASIDE, answers, zone)
        put_in_state(service, offer)
    for name, data in DRAFTS.items():
        service.save_draft(listing_of(name), SEASIDE, data)
    return len(STATE_OFFERS) + len(DRAFTS)
