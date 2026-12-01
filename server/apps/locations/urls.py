from django.urls import path

from .espace import (
    EspaceIndisponibilitesView, EspacePhotosView, EspaceProprietaireView, EspaceTerminerLocationView, EspaceVehiculeView, EspaceVehiculesView,
)
from .views import (
    AvisChauffeurLocationView, CatalogueView, CompteRemboursementLocationView, DevisView, LocationsView, LocationView,
    MesChauffeursView, ContesterRetenueView, PayerLocationView,
)

urlpatterns = [
    path('catalogue/', CatalogueView.as_view(), name='locations-catalogue'),
    path('devis/', DevisView.as_view(), name='locations-devis'),
    path('mes-chauffeurs/', MesChauffeursView.as_view(), name='locations-mes-chauffeurs'),
    # The owner's space (T-H12)
    path('espace-proprietaire/', EspaceProprietaireView.as_view(), name='locations-espace-proprietaire'),
    path('espace-proprietaire/vehicules/', EspaceVehiculesView.as_view(), name='locations-espace-vehicules'),
    path('espace-proprietaire/vehicules/<int:pk>/', EspaceVehiculeView.as_view(), name='locations-espace-vehicule'),
    path('espace-proprietaire/vehicules/<int:pk>/photos/', EspacePhotosView.as_view(),
         name='locations-espace-photos'),
    path('espace-proprietaire/vehicules/<int:pk>/photos/<int:photo_id>/', EspacePhotosView.as_view(),
         name='locations-espace-photo'),
    path('espace-proprietaire/vehicules/<int:pk>/indisponibilites/', EspaceIndisponibilitesView.as_view(),
         name='locations-espace-indisponibilites'),
    path('espace-proprietaire/vehicules/<int:pk>/indisponibilites/<int:periode_id>/',
         EspaceIndisponibilitesView.as_view(), name='locations-espace-indisponibilite'),
    path('espace-proprietaire/locations/<uuid:pk>/terminer/', EspaceTerminerLocationView.as_view(),
         name='locations-espace-terminer'),
    path('', LocationsView.as_view(), name='locations'),
    path('<uuid:pk>/', LocationView.as_view(), name='location'),
    path('<uuid:pk>/payer/', PayerLocationView.as_view(), name='location-payer'),
    path('<uuid:pk>/contester-retenue/', ContesterRetenueView.as_view(), name='location-contester-retenue'),
    path('<uuid:pk>/avis-chauffeur/', AvisChauffeurLocationView.as_view(), name='location-avis-chauffeur'),
    path('<uuid:pk>/compte-remboursement/', CompteRemboursementLocationView.as_view(), name='location-compte-remboursement'),
]
