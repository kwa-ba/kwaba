"""
URL configuration for Kwa-Ba project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from shared.securite.admin_site import connexion_admin
from config.health import health
from config.reclamation import ReclamationView
from config.site import site

urlpatterns = [
    # Before admin.site.urls: the administration sign-in page limits the attempts
    path(f'{settings.ADMIN_URL}login/', connexion_admin),
    path(settings.ADMIN_URL, admin.site.urls),
    path('api/health/', health, name='health'),
    path('api/v1/site/', site, name='site'),
    path('api/v1/site/reclamation/', ReclamationView.as_view(), name='reclamation'),
    path('api/v1/', include('apps.users.infrastructure.http.routes.urls')),
    # Devices of the mobile app and notification preferences (ADR-042)
    path('api/v1/', include('shared.notifications.infrastructure.http.urls')),
    path('api/v1/hebergements/', include('apps.hebergements.urls')),
    path('api/v1/reservations/', include('apps.reservations.urls')),
    path('api/v1/favoris/', include('apps.favoris.urls')),
    path('api/v1/avis/', include('apps.avis.urls')),
    path('api/v1/paiements/', include('apps.reservations.paiement_urls')),
    path('api/v1/paiements/', include('apps.paiements.urls')),
    path('api/v1/transferts/', include('apps.transferts.urls')),
    path('api/v1/voyages/', include('apps.voyages.urls')),
    path('api/v1/concierge/', include('apps.concierge.urls')),
    path('api/v1/give/', include('apps.give.urls')),
    path('api/v1/verifications/', include('apps.verifications.urls')),
    path('api/v1/agent/', include('apps.terrain.urls')),
    path('api/v1/agenda/', include('apps.agenda.infrastructure.http.urls')),
    path('api/v1/locations/', include('apps.locations.urls')),
    path('api/v1/mobilite/', include('apps.mobilite.urls')),
    path('api/v1/experiences/', include('apps.experiences.urls')),
    path('api/v1/evasion/', include('apps.evasion.infrastructure.http.urls')),
    path('api/v1/billetterie/', include('apps.billetterie.infrastructure.http.urls')),
    path('api/v1/etablissements/', include('apps.etablissements.urls')),
    path('api/v1/correcteur/', include('apps.correcteur.urls')),
    path('api/v1/legal/', include('apps.legal.urls')),
    path('api/v1/admin/agenda/', include('apps.agenda.infrastructure.http.admin_urls')),
    path('api/v1/admin/activity/', include('shared.activity.infrastructure.http.admin_urls')),
    path('api/v1/admin/paiements/', include('apps.paiements.admin_urls')),
    path('api/v1/admin/finance/', include('apps.finance.infrastructure.http.admin_urls')),
    path('api/v1/admin/documents/', include('apps.documents.admin_urls')),
    path('api/v1/admin/contrats/', include('apps.contrats.admin_urls')),
    path('api/v1/admin/legal/', include('apps.legal.admin_urls')),
    path('api/v1/admin/experiences/', include('apps.experiences.admin_urls')),
    path('api/v1/admin/evasion/', include('apps.evasion.infrastructure.http.admin_urls')),
    path('api/v1/admin/billetterie/', include('apps.billetterie.infrastructure.http.admin_urls')),
    path('api/v1/admin/', include('apps.hebergements.admin_urls')),
    path('api/v1/admin/', include('apps.reservations.admin_urls')),
    path('api/v1/admin/', include('apps.avis.admin_urls')),
    path('api/v1/admin/', include('apps.give.admin_urls')),
    path('api/v1/admin/', include('apps.locations.admin_urls')),
    path('api/v1/admin/', include('apps.mobilite.admin_urls')),
    path('api/v1/admin/', include('apps.transferts.admin_urls')),
    path('api/v1/admin/', include('apps.users.admin_urls')),
    path('api/v1/admin/', include('apps.backoffice.urls')),
    path('api/v1/documents/', include('apps.documents.urls')),
    path('api/v1/contrats/', include('apps.contrats.urls')),
    path('api/v1/messaging/', include('apps.messaging.infrastructure.http.routes.urls')),
]

# Photos uploaded by hosts (in production, served by the web server / an object storage)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
