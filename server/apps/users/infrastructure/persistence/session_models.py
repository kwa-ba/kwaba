"""Signed-in sessions (ADR-054): one row per sign-in, kept across the renewals of its tokens."""
import uuid

from django.db import models

from .models import UserModel


class UserSessionModel(models.Model):
    CLIENT_CHOICES = [('web', 'Site'), ('ios', 'Application iOS'), ('android', 'Application Android')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(UserModel, on_delete=models.CASCADE, related_name='sessions')
    client = models.CharField(max_length=10, choices=CLIENT_CHOICES)
    # Read from the User-Agent, or sent by the app: names of products, shown as they are
    browser = models.CharField(max_length=30, blank=True, default='')
    operating_system = models.CharField(max_length=30, blank=True, default='')
    device_name = models.CharField(max_length=60, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'users_session'
        verbose_name = 'Session'
        verbose_name_plural = 'Sessions'
        indexes = [models.Index(fields=['user', 'closed_at'], name='users_session_user_open')]
