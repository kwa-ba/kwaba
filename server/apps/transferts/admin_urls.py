from django.urls import path

from .admin_views import (
    AeroportView, AeroportsView, ChauffeurPhotoView, ChauffeurVehiculeView, ChauffeurView, ChauffeursView,
    NiveauxChauffeursView,
    SuiviChauffeurView, TarifsView, TransfertAnnulerView, TransfertFinView, TransfertAttribuerView, TransfertChauffeursView,
    TransfertsView, PrixVehiculeView, TransfertLogementView, ZoneView, ZonesView,
)
from .event_return_admin_views import EventReturnOfferView
from .return_guarantee_admin_views import GuaranteeClaimsView, GuaranteeDecisionView, TaxiRefundView

urlpatterns = [
    path('transferts/return-guarantees/', GuaranteeClaimsView.as_view(), name='admin-return-guarantees'),
    path('transferts/return-guarantees/<uuid:pk>/decision/', GuaranteeDecisionView.as_view(),
         name='admin-return-guarantee-decision'),
    path('transferts/return-guarantees/<uuid:pk>/taxi/', TaxiRefundView.as_view(), name='admin-return-guarantee-taxi'),
    path('transferts/event-returns/<uuid:event_id>/', EventReturnOfferView.as_view(), name='admin-event-returns'),
    path('transferts/aeroports/', AeroportsView.as_view(), name='admin-aeroports'),
    path('transferts/aeroports/<str:pk>/', AeroportView.as_view(), name='admin-aeroport'),
    path('transferts/aeroports/<str:code>/tarifs/', TarifsView.as_view(), name='admin-aeroport-tarifs'),
    path('transferts/chauffeurs/', ChauffeursView.as_view(), name='admin-chauffeurs'),
    path('transferts/chauffeurs/niveaux/', NiveauxChauffeursView.as_view(), name='admin-chauffeurs-niveaux'),
    path('transferts/chauffeurs/<int:pk>/', ChauffeurView.as_view(), name='admin-chauffeur'),
    path('transferts/chauffeurs/<int:pk>/photo/', ChauffeurPhotoView.as_view(), name='admin-chauffeur-photo'),
    path('transferts/chauffeurs/<int:pk>/photo/<str:action>/', ChauffeurPhotoView.as_view(),
         name='admin-chauffeur-photo-action'),
    path('transferts/chauffeurs/<int:pk>/suivi/', SuiviChauffeurView.as_view(), name='admin-chauffeur-suivi'),
    path('transferts/chauffeurs/<int:pk>/vehicule/', ChauffeurVehiculeView.as_view(), name='admin-chauffeur-vehicule'),
    path('transferts/vehicules/<int:vehicule_id>/prix/', PrixVehiculeView.as_view(), name='admin-transferts-prix-vehicule'),
    path('transferts/zones/', ZonesView.as_view(), name='admin-transferts-zones'),
    path('transferts/zones/<str:code>/', ZoneView.as_view(), name='admin-transferts-zone'),
    path('transferts/transferts/', TransfertsView.as_view(), name='admin-transferts'),
    path('transferts/transferts/<uuid:pk>/logement/', TransfertLogementView.as_view(), name='admin-transfert-logement'),
    path('transferts/transferts/<uuid:pk>/chauffeurs/', TransfertChauffeursView.as_view(), name='admin-transfert-chauffeurs'),
    path('transferts/transferts/<uuid:pk>/attribuer/', TransfertAttribuerView.as_view(), name='admin-transfert-attribuer'),
    path('transferts/transferts/<uuid:pk>/annuler/', TransfertAnnulerView.as_view(), name='admin-transfert-annuler'),
    path('transferts/transferts/<uuid:pk>/fin/', TransfertFinView.as_view(), name='admin-transfert-fin'),
]
