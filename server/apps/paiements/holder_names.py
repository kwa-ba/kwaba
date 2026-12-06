"""Mobile Money holder compared with the Kwa-Ba account (ADR-056): a hint for the back-office, never a refusal."""
import unicodedata


def holder_differs(titulaire: str, account_name: str) -> bool:
    """The Mobile Money account's holder shares no name with the Kwa-Ba account (ADR-056): shown in the back-office,
    never blocking (a spouse, a business, a nickname are legitimate)."""
    holder, account = _names(titulaire), _names(account_name)
    return bool(holder and account) and not holder & account


def _names(full_name: str) -> set[str]:
    """Words of a name, without accents nor case; initials and particles (de, da…) are left out."""
    plain = unicodedata.normalize('NFKD', full_name).encode('ascii', 'ignore').decode().lower()
    return {word for word in plain.replace('-', ' ').split() if len(word) >= 3}
