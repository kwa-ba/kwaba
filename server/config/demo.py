"""Demo data (seed_demo, seed_give_demo): fictional content and accounts whose password is in this public repository.

Allowed locally and on the preprod. In production, the listings would be public and the accounts open to anyone.
"""
from django.core.management.base import CommandError

from config.environment import is_production


def refuser_en_production() -> None:
    if is_production():
        raise CommandError("Données de démonstration refusées : FRONTEND_URL désigne la production.")
