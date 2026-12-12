"""Codes confirming a sensitive action (ADR-056)."""
from django.db import models

from .models import UserModel


class ConfirmationCodeModel(models.Model):
    """Code confirming a sensitive action (change of the payout number, ADR-056) for an account without a password.
    Kept apart from the other codes: a code of one purpose can never be used for another."""
    user = models.OneToOneField(UserModel, on_delete=models.CASCADE, primary_key=True, related_name='confirmation_code')
    # Fingerprint of the 6-digit code (hacher_code), never the code itself
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    failed_attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'users_confirmation_code'
        verbose_name = 'Code de confirmation'
        verbose_name_plural = 'Codes de confirmation'
