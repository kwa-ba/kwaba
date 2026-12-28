from django.urls import path

from .views import ConfigView, ProfilVersementView, RevenusView
from .webhook_views import SemoaWebhookView, WebhookFedaPayView

urlpatterns = [
    path('config/', ConfigView.as_view(), name='paiements-config'),
    path('webhooks/fedapay/', WebhookFedaPayView.as_view(), name='paiements-webhook-fedapay'),
    path('webhooks/semoa/', SemoaWebhookView.as_view(), name='paiements-webhook-semoa'),
    path('profil-versement/', ProfilVersementView.as_view(), name='paiements-profil-versement'),
    path('revenus/', RevenusView.as_view(), name='paiements-revenus'),
]
