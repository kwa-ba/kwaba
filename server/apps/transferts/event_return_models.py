from django.db import models


class EventReturnOfferModel(models.Model):
    """The returns the team opened for an event (ADR-083). Without a row, or with a single driver, none is offered."""
    # Event of the ticketing module (ADR-019: no foreign key)
    event_id = models.UUIDField(primary_key=True)
    confirmed_drivers = models.PositiveSmallIntegerField(
        help_text="Chauffeurs qui ont confirmé pour cette nuit ; un est gardé en réserve")
    # Account of the users module
    opened_by_id = models.UUIDField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_event_return_offer'
        verbose_name = "Retours ouverts pour un événement"
        verbose_name_plural = "Retours ouverts pour un événement"

    def __str__(self):
        return f'{self.event_id} : {self.confirmed_drivers} chauffeurs'

    @property
    def seats(self) -> int:
        """Returns that can be sold: one per confirmed driver, minus the driver kept in reserve."""
        return max(0, self.confirmed_drivers - 1)
