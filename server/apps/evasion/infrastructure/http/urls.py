from django.urls import path

from .agent_views import AgentFileView
from .catalog_views import CollectionsView, CollectionZonesView
from .host_views import DraftView, FilesView, FileView, OfferView, ProposalsView
from .invitation_views import HostInvitationsView, InvitationView
from .views import ListingOffersView, OffersView

urlpatterns = [
    path('collections/', CollectionsView.as_view(), name='evasion-collections'),
    path('collections/<slug:code>/zones/', CollectionZonesView.as_view(), name='evasion-collection-zones'),
    path('invitation/', InvitationView.as_view(), name='evasion-invitation'),
    path('invitations/', HostInvitationsView.as_view(), name='evasion-host-invitations'),
    path('listings/', OffersView.as_view(), name='evasion-offers'),
    path('listings/<uuid:listing_id>/', ListingOffersView.as_view(), name='evasion-listing-offers'),
    path('listings/<uuid:listing_id>/proposals/', ProposalsView.as_view(), name='evasion-proposals'),
    path('listings/<uuid:listing_id>/offers/<slug:collection>/', OfferView.as_view(), name='evasion-offer'),
    path('listings/<uuid:listing_id>/drafts/<slug:collection>/', DraftView.as_view(), name='evasion-draft'),
    path('listings/<uuid:listing_id>/files/', FilesView.as_view(), name='evasion-files'),
    path('listings/<uuid:listing_id>/files/<uuid:file_id>/', FileView.as_view(), name='evasion-file'),
    path('agent/listings/<uuid:listing_id>/files/<uuid:file_id>/', AgentFileView.as_view(), name='evasion-agent-file'),
]
