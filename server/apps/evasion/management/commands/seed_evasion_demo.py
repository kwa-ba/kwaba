"""Bord de mer offers of the demo establishments (Kwa-Ba Evasion, ADR-049, ADR-059): one per coastal zone, with
varied boards, views and swimming answers, to try every filter of the collection. They are created as a host would,
then marked verified as an agent would. Other establishments show the other states of an offer (_demo_states.py).
Run seed_demo first: it creates the listings."""
from django.core.management.base import BaseCommand, CommandError

from apps.evasion.domain.entities import VERIFIED
from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.lookups.backoffice import listing_ids_by_name
from config.demo import refuser_en_production

from ._demo_states import DRAFTS, SEASIDE, STATE_OFFERS, seed_states

# Listing of seed_demo → its zone and its answers
DEMO_OFFERS = {
    'Hôtel Sarakawa View': {
        'coastal_zone': 'lome_beach', 'view': 'sea', 'board_type': 'breakfast',
        'inclusions': ['pool_access', 'wifi', 'air_conditioning', 'airport_transfer'],
        'supervised_beach': True,
        'swimming_rules': 'Plage surveillée de 9 h à 18 h. Drapeau rouge : baignade interdite.',
    },
    'Résidence Baguida Plage': {
        'coastal_zone': 'baguida', 'view': 'sea', 'board_type': 'half_board',
        'inclusions': ['pool_access', 'sun_loungers', 'beach_volleyball', 'wifi', 'air_conditioning'],
        'supervised_beach': False,
        'swimming_rules': "Mer non surveillée : baignade déconseillée, préférez la piscine (ouverte de 8 h à 20 h).",
    },
    'Avépozo Beach Lodge': {
        'coastal_zone': 'avepozo', 'view': 'garden', 'board_type': 'full_board',
        'inclusions': ['beach_gear', 'bonfire', 'seafood_table', 'daily_housekeeping', 'wifi'],
        'supervised_beach': None,
        'swimming_rules': '',
    },
    'Lac Togo Resort': {
        'coastal_zone': 'agbodrafo', 'view': 'lagoon', 'board_type': 'all_inclusive',
        'inclusions': ['pool_access', 'kayak', 'paddle', 'pedal_boat', 'kids_club', 'spa', 'beach_shuttle',
                       'wristband', 'sunset_cocktail', 'drinks'],
        'supervised_beach': False,
        'swimming_rules': "Baignade dans le lac déconseillée. Piscine surveillée de 9 h à 19 h, gilets fournis pour "
                          "le kayak et le paddle.",
    },
    'Aného Bay Resort': {
        'coastal_zone': 'aneho', 'view': 'sea', 'board_type': 'all_inclusive',
        'inclusions': ['pool_access', 'sun_loungers', 'water_sports_initiation', 'dj_night', 'airport_transfer',
                       'beach_shuttle', 'wristband', 'beach_barbecue', 'private_dinner', 'drinks'],
        'supervised_beach': True,
        'swimming_rules': 'Maîtres-nageurs de 9 h à 18 h. Courants forts : ne pas dépasser les bouées.',
    },
}


def _demo_listing(name: str) -> dict | None:
    """The listing of seed_demo with exactly this name."""
    for listing_id in listing_ids_by_name(name):
        listing = evasion_service().listings.listing(listing_id)
        if listing and listing['name'] == name:
            return listing
    return None


class Command(BaseCommand):
    help = "Ajoute une formule « Bord de mer » aux établissements du littoral de seed_demo (idempotent, hors production)."

    def handle(self, *args, **options):
        refuser_en_production()
        missing = [name for name in (*DEMO_OFFERS, *STATE_OFFERS, *DRAFTS) if _demo_listing(name) is None]
        if missing:
            raise CommandError(f"Annonces de démonstration absentes ({', '.join(missing)}) : lancez seed_demo d'abord.")
        service = evasion_service()
        for name, board in DEMO_OFFERS.items():
            answers = {'beach_access_on_foot': True, **{k: v for k, v in board.items() if k != 'coastal_zone'}}
            answers = {k: v for k, v in answers.items() if v not in (None, '')}
            offer = service.save_offer(_demo_listing(name), SEASIDE, answers, board['coastal_zone'])
            offer.status, offer.recheck_mode = VERIFIED, ''
            service.offers.save(offer)
        others = seed_states(service, _demo_listing)
        self.stdout.write(self.style.SUCCESS(
            f"{len(DEMO_OFFERS)} formule(s) « Bord de mer » vérifiée(s), {others} dans un autre état ou en brouillon."))
