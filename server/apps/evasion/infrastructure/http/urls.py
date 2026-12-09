from django.urls import path

from .catalog_views import CollectionsView, CollectionZonesView
from .views import OfferDetailView, OffersView

urlpatterns = [
    path('collections/', CollectionsView.as_view(), name='evasion-collections'),
    path('collections/<slug:code>/zones/', CollectionZonesView.as_view(), name='evasion-collection-zones'),
    path('listings/', OffersView.as_view(), name='evasion-offers'),
    path('listings/<uuid:listing_id>/', OfferDetailView.as_view(), name='evasion-offer'),
]
