"""Which installation this is. The preprod and the production run the same image: only their settings differ."""
from urllib.parse import urlsplit

from django.conf import settings

PRODUCTION_HOSTS = ('kwa-ba.com', 'www.kwa-ba.com')


def is_production() -> bool:
    return urlsplit(settings.FRONTEND_URL).hostname in PRODUCTION_HOSTS
