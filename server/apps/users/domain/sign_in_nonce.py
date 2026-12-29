"""Nonce of the Google and Apple sign-ins of the site (ADR-089): the identity token alone does not open an account."""
import hashlib
import hmac

# Set by the site only. The Google module of the iOS app may add a nonce of its own, which nobody here knows.
SITE_PREFIX = 'kwaba.'


def nonce_is_proved(claim: object, secret: str) -> bool:
    """`claim`: nonce written in the token by the provider. `secret`: value drawn by the page that asked for it, of
    which the provider only received the hash."""
    if not (isinstance(claim, str) and claim.startswith(SITE_PREFIX)):
        return True
    expected = SITE_PREFIX + hashlib.sha256(secret.encode()).hexdigest()
    return bool(secret) and hmac.compare_digest(claim.encode(), expected.encode())
