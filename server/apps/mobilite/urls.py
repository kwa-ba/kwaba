from django.urls import path

from .brouillons import BrouillonParcoursView
from .espace import EspaceDossierView, EspaceSoumettreView, EspaceView
from .views import ConditionsPartenairesView, GammesView

urlpatterns = [
    path('gammes/', GammesView.as_view(), name='mobilite-gammes'),
    path('conditions-partenaires/', ConditionsPartenairesView.as_view(), name='mobilite-conditions-partenaires'),
    # Partners' spaces (T-H12)
    path('espace/', EspaceView.as_view(), name='mobilite-espace'),
    path('espace/dossier/<str:objet_type>/<int:objet_id>/', EspaceDossierView.as_view(), name='mobilite-espace-dossier'),
    path('espace/verification/<str:objet_type>/<int:objet_id>/soumettre/', EspaceSoumettreView.as_view(),
         name='mobilite-espace-soumettre'),
    # Drafts of the partners' wizards, resumed on any device
    path('brouillons/<str:parcours>/', BrouillonParcoursView.as_view(), name='mobilite-brouillon'),
]
