class EventRefused(Exception):
    """What the team entered is refused: field → messages, in French like the back-office."""

    def __init__(self, errors: dict[str, list[str]]):
        super().__init__(errors)
        self.errors = errors


class TransitionRefused(Exception):
    """The event cannot go to this status from its current one."""
