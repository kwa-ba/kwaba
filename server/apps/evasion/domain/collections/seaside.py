"""Rules of Bord de mer that cross the listing and several answers (ADR-049, ADR-059). The fields themselves are
defined in the database; these rules stay in the code."""
BOARD_TYPE = 'board_type'

# Board types whose price includes the breakfast: the listing must say its breakfast is included
BOARD_TYPES_WITH_BREAKFAST = ('breakfast', 'half_board', 'full_board', 'all_inclusive')

BREAKFAST_MUST_BE_INCLUDED = 'breakfast_must_be_included'


def cross_rules(listing: dict, answers: dict) -> dict[str, str]:
    """Errors by field code: a board with breakfast needs a listing whose breakfast is included."""
    if answers.get(BOARD_TYPE) in BOARD_TYPES_WITH_BREAKFAST and listing.get('petit_dejeuner') != 'inclus':
        return {BOARD_TYPE: BREAKFAST_MUST_BE_INCLUDED}
    return {}
