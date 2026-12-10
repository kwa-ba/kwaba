import uuid

from django.db import models
from django.db.models import Q


class MissionModel(models.Model):
    """An agent taking charge of a check, in the shared queue of the field agents.

    What needs checking comes from each domain (listings to visit, identity documents…, see types.py): a
    mission is born when an agent says "I'll handle it". While it is ongoing, no other agent can take it
    nor decide in their place; only an administrator can release it or decide anyway.
    """
    TYPES = [
        ('logement', 'Visite de logement'),
        ('piece', "Pièce d'identité"),
        ('photos', 'Photos ajoutées'),
    ]
    STATUTS = [('en_cours', 'En cours'), ('terminee', 'Terminée'), ('liberee', 'Relâchée')]
    DECISIONS = [('validee', 'Validée'), ('refusee', 'Refusée')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=20, choices=TYPES)
    # Id of what is checked, depending on the type: listing (stay), host (identity document)
    cible = models.CharField(max_length=64)
    agent_id = models.UUIDField(null=True, db_index=True)
    statut = models.CharField(max_length=20, choices=STATUTS, default='en_cours')
    decision = models.CharField(max_length=20, choices=DECISIONS, blank=True)
    # Copy at the time it was taken: the history stays readable even if the listing changes or disappears
    titre = models.CharField(max_length=200)
    sous_titre = models.CharField(max_length=200, blank=True)
    ville = models.CharField(max_length=100, blank=True)
    prise_le = models.DateTimeField(auto_now_add=True)
    terminee_le = models.DateTimeField(null=True, blank=True)
    # Released: why (« trop loin », « hôte injoignable »…), so that the next agent knows
    motif_liberation = models.CharField(max_length=300, blank=True, default='', db_default='')
    # Handed over by an agent to a colleague, or given to an agent by an administrator
    confiee_par_id = models.UUIDField(null=True, blank=True)
    confiee_le = models.DateTimeField(null=True, blank=True)
    # Waiting for the partner (« pièce renvoyée demain »…): not overdue until the follow-up day, then to follow up
    attente_motif = models.CharField(max_length=300, blank=True, default='', db_default='')
    relance_le = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-prise_le']
        verbose_name = 'Mission de terrain'
        verbose_name_plural = 'Missions de terrain'
        constraints = [
            # A single agent at a time on the same check
            models.UniqueConstraint(fields=['type', 'cible'], condition=Q(statut='en_cours'), name='mission_une_seule_en_cours'),
        ]
        indexes = [models.Index(fields=['agent_id', 'statut'])]

    def __str__(self):
        return f"{self.get_type_display()} · {self.titre} ({self.get_statut_display().lower()})"


class NoteMissionModel(models.Model):
    """A note of an agent on a check (« portail bleu, sonner deux fois »). Kept on the checked object, so that the next
    agent reads it even after a release or a hand-over."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=20)
    cible = models.CharField(max_length=64)
    auteur_id = models.UUIDField(null=True)
    texte = models.TextField(max_length=1000)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-cree_le']
        verbose_name = 'Note de mission'
        verbose_name_plural = 'Notes de mission'
        indexes = [models.Index(fields=['type', 'cible'], name='terrain_note_cible')]

    def __str__(self):
        return f"{self.type} {self.cible} · {self.texte[:40]}"


class RappelAgentModel(models.Model):
    """The morning reminder sent to an agent for a day: one at most (the worker passes every few minutes)."""
    agent_id = models.UUIDField()
    jour = models.DateField()
    envoye_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['agent_id', 'jour'], name='terrain_un_rappel_par_jour')]
        verbose_name = "Rappel du matin d'un agent"
        verbose_name_plural = 'Rappels du matin des agents'
