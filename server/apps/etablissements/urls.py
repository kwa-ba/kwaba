from django.urls import path

from .views import (
    ArriveeView, EtablissementsView, EtablissementView, InvitationView, MembresView, MembreView, ReceptionView, ReleveView,
    RenvoiInvitationView, TableauView,
)

urlpatterns = [
    path('', EtablissementsView.as_view(), name='etablissements'),
    path('invitations/<str:jeton>/', InvitationView.as_view(), name='etablissement-invitation'),
    path('<uuid:pk>/', EtablissementView.as_view(), name='etablissement'),
    path('<uuid:pk>/tableau/', TableauView.as_view(), name='etablissement-tableau'),
    path('<uuid:pk>/reception/', ReceptionView.as_view(), name='etablissement-reception'),
    path('<uuid:pk>/releves/', ReleveView.as_view(), name='etablissement-releves'),
    path('<uuid:pk>/reception/<uuid:reservation_id>/arrivee/', ArriveeView.as_view(), name='etablissement-arrivee'),
    path('<uuid:pk>/membres/', MembresView.as_view(), name='etablissement-membres'),
    path('<uuid:pk>/membres/<uuid:membre_id>/', MembreView.as_view(), name='etablissement-membre'),
    path('<uuid:pk>/membres/<uuid:membre_id>/renvoi/', RenvoiInvitationView.as_view(),
         name='etablissement-membre-renvoi'),
]
