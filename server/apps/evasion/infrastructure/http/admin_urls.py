from django.urls import path

from .admin_collections import (
    CollectionAdminView, CollectionNoteAdminView, CollectionOpeningAdminView, CollectionOpeningsAdminView,
    CollectionsAdminView,
)
from .admin_forms import CollectionFormAdminView, CollectionFormApplyAdminView
from .admin_offers import OfferAdminView, OfferRemovalView, OffersAdminView
from .admin_zones import ZoneAdminView, ZoneLocalitiesAdminView, ZoneNoticeAdminView, ZonesAdminView

urlpatterns = [
    path('collections/', CollectionsAdminView.as_view(), name='admin-evasion-collections'),
    path('collections/<slug:code>/', CollectionAdminView.as_view(), name='admin-evasion-collection'),
    path('collections/<slug:code>/note/', CollectionNoteAdminView.as_view(), name='admin-evasion-collection-note'),
    path('collections/<slug:code>/openings/', CollectionOpeningsAdminView.as_view(),
         name='admin-evasion-collection-openings'),
    path('collections/<slug:code>/openings/<slug:zone>/', CollectionOpeningAdminView.as_view(),
         name='admin-evasion-collection-opening'),
    path('collections/<slug:code>/form/', CollectionFormAdminView.as_view(), name='admin-evasion-collection-form'),
    path('collections/<slug:code>/form/apply/', CollectionFormApplyAdminView.as_view(),
         name='admin-evasion-collection-form-apply'),
    path('zones/', ZonesAdminView.as_view(), name='admin-evasion-zones'),
    path('zones/<str:code>/', ZoneAdminView.as_view(), name='admin-evasion-zone'),
    path('zones/<slug:code>/localities/', ZoneLocalitiesAdminView.as_view(), name='admin-evasion-zone-localities'),
    path('zones/<slug:code>/notice/', ZoneNoticeAdminView.as_view(), name='admin-evasion-zone-notice'),
    path('offers/', OffersAdminView.as_view(), name='admin-evasion-offers'),
    path('offers/<uuid:listing_id>/', OfferAdminView.as_view(), name='admin-evasion-offer'),
    path('offers/<uuid:listing_id>/removal/', OfferRemovalView.as_view(), name='admin-evasion-offer-removal'),
    path('offers/<uuid:listing_id>/<slug:collection>/', OfferAdminView.as_view(), name='admin-evasion-collection-offer'),
    path('offers/<uuid:listing_id>/<slug:collection>/removal/', OfferRemovalView.as_view(),
         name='admin-evasion-collection-offer-removal'),
]
