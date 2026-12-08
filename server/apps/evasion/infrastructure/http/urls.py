from django.urls import path

from .views import OfferDetailView, OffersView

urlpatterns = [
    path('listings/', OffersView.as_view(), name='evasion-offers'),
    path('listings/<uuid:listing_id>/', OfferDetailView.as_view(), name='evasion-offer'),
]
