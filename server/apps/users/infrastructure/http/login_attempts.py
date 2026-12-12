"""Sign-in attempts (ADR-053).

Per (email, IP address) pair: the captcha is asked from the 4th attempt, the 10th failure blocks for 15 minutes, and
the counter starts again after 15 minutes without an attempt or after a success. A robot aiming at an account blocks
its own address only, never the account's owner.

Per account: 30 failures in an hour, from any address, ask the captcha at every sign-in of this account until the end
of the hour. Nobody is blocked by it: an attack spread over many addresses only meets the captcha.
"""
from shared.securite.limites import Tentatives, incrementer, valeur_courante

FREE_ATTEMPTS = 3
MAX_ATTEMPTS = 10
PAIR_WINDOW_SECONDS = 15 * 60
ACCOUNT_FAILURES_FOR_CAPTCHA = 30
ACCOUNT_WINDOW_SECONDS = 60 * 60


class LoginAttempts:
    def __init__(self, email_key: str, ip: str | None):
        self._pair = Tentatives(f'connexion:{email_key}:{ip or "inconnue"}', MAX_ATTEMPTS, PAIR_WINDOW_SECONDS,
                                glissante=True)
        self._account_key = f'connexion_compte:{email_key}'

    def start(self) -> bool:
        """Counts this attempt before the password is checked: exact even with simultaneous requests. False: the
        pair is blocked (`wait_seconds` before trying again)."""
        return self._pair.essayer()

    @property
    def wait_seconds(self) -> int:
        return self._pair.attente

    def captcha_required(self) -> bool:
        """For the attempt being made (after `start`): 3 attempts already made, or an account under attack."""
        return self._pair.valeur > FREE_ATTEMPTS or self._account_under_attack()

    def failed(self) -> None:
        incrementer(self._account_key, ACCOUNT_WINDOW_SECONDS)

    def captcha_required_next(self) -> bool:
        """For the next attempt, after a failure: told to the client so that it shows the captcha."""
        return self._pair.valeur >= FREE_ATTEMPTS or self._account_under_attack()

    def succeeded(self) -> None:
        self._pair.reussite()

    def _account_under_attack(self) -> bool:
        return valeur_courante(self._account_key) >= ACCOUNT_FAILURES_FOR_CAPTCHA
