from django.urls import path

from .admin_views import (
    ATraiterView, DocumentDecisionView, DocumentFichierView, DocumentsAControlerView, DossierView, GammeView, GammesView,
    HabilitationView, LieuxView, ReservationsView, VerificationView,
)

urlpatterns = [
    path('mobilite/gammes/', GammesView.as_view(), name='admin-mobilite-gammes'),
    path('mobilite/gammes/<slug:code>/', GammeView.as_view(), name='admin-mobilite-gamme'),
    path('mobilite/dossiers/<str:objet_type>/<int:objet_id>/', DossierView.as_view(), name='admin-mobilite-dossier'),
    path('mobilite/documents/a-controler/', DocumentsAControlerView.as_view(), name='admin-mobilite-documents'),
    path('mobilite/documents/<uuid:pk>/decision/', DocumentDecisionView.as_view(), name='admin-mobilite-decision'),
    path('mobilite/documents/<uuid:pk>/fichier/', DocumentFichierView.as_view(), name='admin-mobilite-fichier'),
    path('mobilite/a-traiter/', ATraiterView.as_view(), name='admin-mobilite-a-traiter'),
    path('mobilite/reservations/', ReservationsView.as_view(), name='admin-mobilite-reservations'),
    path('mobilite/lieux/', LieuxView.as_view(), name='admin-mobilite-lieux'),
    path('mobilite/verifications/<str:objet_type>/<int:objet_id>/', VerificationView.as_view(),
         name='admin-mobilite-verification'),
    path('mobilite/verifications/<str:objet_type>/<int:objet_id>/<str:action>/', VerificationView.as_view(),
         name='admin-mobilite-verification-action'),
    path('mobilite/habilitations/<int:chauffeur_id>/', HabilitationView.as_view(), name='admin-mobilite-habilitation'),
]
