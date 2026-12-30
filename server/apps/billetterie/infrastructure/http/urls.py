from django.urls import path

from .entry_views import (
    AuthorizationView,
    EntriesView,
    ExceptionsView,
    HonourView,
    JoinView,
    MainView,
    OfflineView,
    ReadingsView,
    SearchView,
    SessionView,
    TicketView,
    UndoView,
)
from .host_views import HostPhoneView, HostView
from .invitation_views import InvitationAccessView, InvitationAnswerView, InvitationCallView, InvitationView
from .order_views import (
    LostTicketsView,
    OrderPaymentCheckView,
    OrderPaymentView,
    OrderRefundView,
    OrderSendingView,
    OrdersView,
    OrderView,
)
from .public_views import PublicEventsView, PublicEventView
from .wallet_views import TicketWalletView

urlpatterns = [
    path('events/', PublicEventsView.as_view(), name='billetterie-events'),
    path('events/<uuid:event_id>/', PublicEventView.as_view(), name='billetterie-event'),
    path('orders/', OrdersView.as_view(), name='billetterie-orders'),
    path('orders/<str:token>/', OrderView.as_view(), name='billetterie-order'),
    path('orders/<str:token>/payment/', OrderPaymentView.as_view(), name='billetterie-order-payment'),
    path('orders/<str:token>/payment/check/', OrderPaymentCheckView.as_view(), name='billetterie-order-payment-check'),
    path('orders/<str:token>/refund/', OrderRefundView.as_view(), name='billetterie-order-refund'),
    path('orders/<str:token>/sending/', OrderSendingView.as_view(), name='billetterie-order-sending'),
    path('lost-tickets/', LostTicketsView.as_view(), name='billetterie-lost-tickets'),
    path('tickets/<str:token>/', TicketView.as_view(), name='billetterie-ticket'),
    path('tickets/<str:token>/wallet/<str:wallet>/', TicketWalletView.as_view(), name='billetterie-ticket-wallet'),
    path('invitations/<str:token>/', InvitationView.as_view(), name='billetterie-invitation'),
    path('invitations/<str:token>/answer/', InvitationAnswerView.as_view(), name='billetterie-invitation-answer'),
    path('invitations/<str:token>/access/', InvitationAccessView.as_view(), name='billetterie-invitation-access'),
    path('invitations/<str:token>/call/', InvitationCallView.as_view(), name='billetterie-invitation-call'),
    path('host/<str:link>/', HostView.as_view(), name='billetterie-host'),
    path('host/<str:link>/phones/<uuid:phone_id>/', HostPhoneView.as_view(), name='billetterie-host-phone'),
    path('entry/links/<str:link>/', JoinView.as_view(), name='billetterie-entry-join'),
    path('entry/<str:token>/', SessionView.as_view(), name='billetterie-entry'),
    path('entry/<str:token>/authorization/', AuthorizationView.as_view(), name='billetterie-entry-authorization'),
    path('entry/<str:token>/main/', MainView.as_view(), name='billetterie-entry-main'),
    path('entry/<str:token>/offline/', OfflineView.as_view(), name='billetterie-entry-offline'),
    path('entry/<str:token>/readings/', ReadingsView.as_view(), name='billetterie-entry-readings'),
    path('entry/<str:token>/entries/', EntriesView.as_view(), name='billetterie-entry-entries'),
    path('entry/<str:token>/search/', SearchView.as_view(), name='billetterie-entry-search'),
    path('entry/<str:token>/honour/', HonourView.as_view(), name='billetterie-entry-honour'),
    path('entry/<str:token>/exceptions/', ExceptionsView.as_view(), name='billetterie-entry-exceptions'),
    path('entry/<str:token>/undo/', UndoView.as_view(), name='billetterie-entry-undo'),
]
