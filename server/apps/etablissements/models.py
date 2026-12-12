import uuid

from django.db import models
from django.db.models import Q

from .roles import ROLES_MEMBRES


class EtablissementModel(models.Model):
    """A hotel or a residence and its team (ADR-051). Its holder is the host account that owns the listings: they sign
    the agreement and receive the payouts, nothing of that changes. The listings are those of the holder whose type makes
    an establishment (hotel room, residence, hostel), read from the hebergements module."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Account of the users module (no foreign key between modules, ADR-019)
    titulaire_id = models.UUIDField(unique=True)
    nom = models.CharField(max_length=120)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Établissement'
        verbose_name_plural = 'Établissements'

    def __str__(self):
        return self.nom


class MembreQuerySet(models.QuerySet):
    def actifs(self):
        """Members not taken out by the holder: invited (waiting) or having accepted."""
        return self.filter(retire_le__isnull=True)


class MembreModel(models.Model):
    """A person of the establishment's team, with a role. Invited by email; the account is attached when the invitation is
    accepted. Taking a member out keeps the row (who, when) for the history: their access ends at once."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    etablissement = models.ForeignKey(EtablissementModel, on_delete=models.CASCADE, related_name='membres')
    email = models.EmailField()
    role = models.CharField(max_length=20, choices=[(r, r) for r in ROLES_MEMBRES])
    # Account of the users module, set when the invitation is accepted
    compte_id = models.UUIDField(null=True, blank=True, db_index=True)
    # SHA-256 of the invitation token: the token itself is only in the email
    jeton_hash = models.CharField(max_length=64, blank=True, default='', db_index=True)
    invite_par_id = models.UUIDField()
    invite_le = models.DateTimeField()
    accepte_le = models.DateTimeField(null=True, blank=True)
    retire_le = models.DateTimeField(null=True, blank=True)
    retire_par_id = models.UUIDField(null=True, blank=True)

    objects = MembreQuerySet.as_manager()

    class Meta:
        ordering = ['invite_le']
        verbose_name = "Membre d'un établissement"
        verbose_name_plural = "Membres d'établissements"
        constraints = [
            # One active seat per address and per establishment
            models.UniqueConstraint(fields=['etablissement', 'email'], condition=Q(retire_le__isnull=True),
                                    name='membre_actif_unique_par_email'),
        ]

    def __str__(self):
        return f'{self.email} ({self.role})'

    @property
    def statut(self) -> str:
        if self.retire_le:
            return 'retire'
        return 'actif' if self.accepte_le else 'invite'


class ArriveeModel(models.Model):
    """The reception marked the traveller of a booking as arrived. Information only in lot 1: no effect on the payment,
    the deposit nor the cancellation (ADR-051)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    etablissement = models.ForeignKey(EtablissementModel, on_delete=models.CASCADE, related_name='arrivees')
    # Booking of the reservations module
    reservation_id = models.UUIDField(unique=True)
    pointee_par_id = models.UUIDField(null=True, blank=True)
    pointee_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Arrivée pointée'
        verbose_name_plural = 'Arrivées pointées'
