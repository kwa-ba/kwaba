from django.urls import path

from .admin_views import (
    DocumentDecisionView, DocumentFichierView, DocumentsAControlerView, DossierView, GammeView, GammesView,
)

urlpatterns = [
    path('mobilite/gammes/', GammesView.as_view(), name='admin-mobilite-gammes'),
    path('mobilite/gammes/<slug:code>/', GammeView.as_view(), name='admin-mobilite-gamme'),
    path('mobilite/dossiers/<str:objet_type>/<int:objet_id>/', DossierView.as_view(), name='admin-mobilite-dossier'),
    path('mobilite/documents/a-controler/', DocumentsAControlerView.as_view(), name='admin-mobilite-documents'),
    path('mobilite/documents/<uuid:pk>/decision/', DocumentDecisionView.as_view(), name='admin-mobilite-decision'),
    path('mobilite/documents/<uuid:pk>/fichier/', DocumentFichierView.as_view(), name='admin-mobilite-fichier'),
]
