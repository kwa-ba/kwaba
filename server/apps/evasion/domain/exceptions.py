class OfferRefused(Exception):
    """The listing cannot have this offer; `key` is the message to show (shared.language)."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


class RemovedByTeam(Exception):
    """The team took the offer out of the collection (ADR-050): its host cannot delete it to put it back."""
