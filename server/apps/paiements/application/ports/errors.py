class ProviderError(Exception):
    """The provider refused the operation or could not be reached. When it could not be reached, nothing tells whether
    the operation took place: it is read again before any new try."""
