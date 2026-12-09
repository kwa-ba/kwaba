class OfferRefused(Exception):
    """The listing cannot have this offer; `key` is the message to show (shared.language)."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


class RemovedByTeam(Exception):
    """The team took the offer out of the collection (ADR-050): its host cannot delete it to put it back."""


class CatalogRefused(Exception):
    """What the team entered in the back-office is refused: field → messages, in French like the back-office."""

    def __init__(self, errors: dict[str, list[str]]):
        super().__init__(errors)
        self.errors = errors


class AnswersRefused(Exception):
    """The answers of an offer are refused: field code → key of shared.language (evasion.<key>)."""

    def __init__(self, errors: dict[str, str]):
        super().__init__(errors)
        self.errors = errors


class FileRefused(Exception):
    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


class CheckRefused(Exception):
    """Verdicts of the agent refused: collection → reason."""

    def __init__(self, errors: dict[str, str]):
        super().__init__(errors)
        self.errors = errors
