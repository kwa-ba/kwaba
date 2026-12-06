"""Devices already seen on an account, and the "it was not me" links of the security emails (ADR-055)."""
import uuid

from django.db import models

from .models import UserModel


class KnownDeviceModel(models.Model):
    """A device token presented by this account. The same token may be known to several accounts (a shared
    computer); only its SHA-256 fingerprint is kept."""
    user = models.ForeignKey(UserModel, on_delete=models.CASCADE, related_name='known_devices')
    token_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'users_known_device'
        verbose_name = 'Appareil connu'
        verbose_name_plural = 'Appareils connus'
        constraints = [models.UniqueConstraint(fields=['user', 'token_hash'], name='users_known_device_unique')]


class AccountAlertModel(models.Model):
    """A security email sent to the account: its "it was not me" link can be used once."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(UserModel, on_delete=models.CASCADE, related_name='account_alerts')
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'users_account_alert'
        verbose_name = 'Alerte de sécurité'
        verbose_name_plural = 'Alertes de sécurité'

