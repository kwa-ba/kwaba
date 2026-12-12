from django.utils import timezone

from apps.evasion.application.ports import Clock


class DjangoClock(Clock):
    def now(self):
        return timezone.now()
