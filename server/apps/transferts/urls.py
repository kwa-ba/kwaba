from django.urls import path

from .espace import EspaceChauffeurView, EspacePrixVehiculeView
from .views import (
    AeroportsView, AvisChauffeurTransfertView, CompteRemboursementTransfertView, DevisView, PayerTransfertView,
    TransfertsView, TransfertView,
)

urlpatterns = [
    path('aeroports/', AeroportsView.as_view(), name='transferts-aeroports'),
    # Partners' spaces (T-H12): the driver; an owner's transfer prices (before the <uuid:pk> routes)
    path('espace-chauffeur/', EspaceChauffeurView.as_view(), name='transferts-espace-chauffeur'),
    path('espace-proprietaire/vehicules/<int:vehicule_id>/prix/', EspacePrixVehiculeView.as_view(),
         name='transferts-espace-prix-vehicule'),
    path('devis/', DevisView.as_view(), name='transferts-devis'),
    path('', TransfertsView.as_view(), name='transferts'),
    path('<uuid:pk>/', TransfertView.as_view(), name='transfert'),
    path('<uuid:pk>/payer/', PayerTransfertView.as_view(), name='transfert-payer'),
    path('<uuid:pk>/avis-chauffeur/', AvisChauffeurTransfertView.as_view(), name='transfert-avis-chauffeur'),
    path('<uuid:pk>/compte-remboursement/', CompteRemboursementTransfertView.as_view(), name='transfert-compte-remboursement'),
]
