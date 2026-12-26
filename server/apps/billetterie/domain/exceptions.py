class EventRefused(Exception):
    """What the team entered is refused: field → messages, in French like the back-office."""

    def __init__(self, errors: dict[str, list[str]]):
        super().__init__(errors)
        self.errors = errors


class TransitionRefused(Exception):
    """The event cannot go to this status from its current one."""


class OrderRefused(Exception):
    """An order cannot go on; `code` is translated by the site, `details` go with it."""

    def __init__(self, code: str, **details):
        super().__init__(code)
        self.code = code
        self.details = details


class EntryRefused(Exception):
    """The reception cannot do this; `code` is translated by the site, `details` go with it."""

    def __init__(self, code: str, **details):
        super().__init__(code)
        self.code = code
        self.details = details


class InvitationRefused(Exception):
    """The guest cannot do this; `code` is translated by the site."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
