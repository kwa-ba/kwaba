from django.urls import path

from .espace import EspaceChauffeurView, EspaceTerminerMissionView, EspacePrixVehiculeView
from .event_return_views import EventReturnView
from .return_guarantee_views import NoDriverView, TaxiReceiptView
from .views import (
    AeroportsView, AvisChauffeurTransfertView, CompteRemboursementTransfertView, DevisView, PayerTransfertView,
    TransfertsView, TransfertView,
)

urlpatterns = [
    path('aeroports/', AeroportsView.as_view(), name='transferts-aeroports'),
    # Partners' spaces (T-H12): the driver; an owner's transfer prices (before the <uuid:pk> routes)
    path('espace-chauffeur/', EspaceChauffeurView.as_view(), name='transferts-espace-chauffeur'),
    path('espace-chauffeur/missions/<str:produit>/<uuid:pk>/terminer/', EspaceTerminerMissionView.as_view(),
         name='transferts-espace-terminer-mission'),
    path('espace-proprietaire/vehicules/<int:vehicule_id>/prix/', EspacePrixVehiculeView.as_view(),
         name='transferts-espace-prix-vehicule'),
    # Guaranteed return after an event (ADR-083)
    path('event-returns/<uuid:event_id>/', EventReturnView.as_view(), name='event-returns'),
    path('devis/', DevisView.as_view(), name='transferts-devis'),
    path('', TransfertsView.as_view(), name='transferts'),
    path('<uuid:pk>/', TransfertView.as_view(), name='transfert'),
    path('<uuid:pk>/no-driver/', NoDriverView.as_view(), name='event-return-no-driver'),
    path('<uuid:pk>/taxi-receipt/', TaxiReceiptView.as_view(), name='event-return-taxi-receipt'),
    path('<uuid:pk>/payer/', PayerTransfertView.as_view(), name='transfert-payer'),
    path('<uuid:pk>/avis-chauffeur/', AvisChauffeurTransfertView.as_view(), name='transfert-avis-chauffeur'),
    path('<uuid:pk>/compte-remboursement/', CompteRemboursementTransfertView.as_view(), name='transfert-compte-remboursement'),
]
