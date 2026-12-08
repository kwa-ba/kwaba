from django.urls import path

from .admin_offers import OfferAdminView, OfferRemovalView, OffersAdminView
from .admin_zones import ZoneAdminView, ZonesAdminView

urlpatterns = [
    path('zones/', ZonesAdminView.as_view(), name='admin-evasion-zones'),
    path('zones/<str:code>/', ZoneAdminView.as_view(), name='admin-evasion-zone'),
    path('offers/', OffersAdminView.as_view(), name='admin-evasion-offers'),
    path('offers/<uuid:listing_id>/', OfferAdminView.as_view(), name='admin-evasion-offer'),
    path('offers/<uuid:listing_id>/removal/', OfferRemovalView.as_view(), name='admin-evasion-offer-removal'),
]
