"""The session of a request (ADR-054), read from its token. `users` writes the claim; here it is only read."""

SESSION_CLAIM = 'sid'


def session_id_of(request) -> str | None:
    """None for a token issued before the sessions existed."""
    token = getattr(request, 'auth', None)
    session_id = token.get(SESSION_CLAIM) if hasattr(token, 'get') else None
    return str(session_id) if session_id else None
