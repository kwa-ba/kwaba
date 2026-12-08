"""What an Evasion offer is made of (ADR-049): codes only, the website and the app translate them."""

VIEWS = ('sea', 'lagoon', 'garden')

# From the room only to the all-inclusive stay, in this order
BOARD_TYPES = ('room_only', 'breakfast', 'half_board', 'full_board', 'all_inclusive')
ALL_INCLUSIVE = 'all_inclusive'

# Board types whose price includes the breakfast: the listing must say its breakfast is included
BOARD_TYPES_WITH_BREAKFAST = ('breakfast', 'half_board', 'full_board', 'all_inclusive')

# Services and activities run by the establishment itself and included in its price (Model A). Labels only: none of
# them is a product booked or paid apart.
INCLUSIONS = (
    # Activities
    'pool_access', 'sun_loungers', 'kayak', 'paddle', 'pedal_boat', 'beach_volleyball', 'water_sports_initiation',
    'beach_gear', 'dj_night', 'bonfire', 'kids_club', 'spa',
    # Comfort
    'airport_transfer', 'beach_shuttle', 'air_conditioning', 'daily_housekeeping', 'wifi', 'wristband',
    # Food and drinks
    'seafood_table', 'beach_barbecue', 'sunset_cocktail', 'private_dinner', 'drinks',
)

# Structured establishments only (pièce Dev 1, EVA-06)
ELIGIBLE_LISTING_TYPES = ('chambre_hotel', 'residence')

MAX_SWIMMING_RULES_LENGTH = 1000
