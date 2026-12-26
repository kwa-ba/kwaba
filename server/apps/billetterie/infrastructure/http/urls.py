from django.urls import path

from .order_views import OrdersView, OrderView
from .public_views import PublicEventsView, PublicEventView

urlpatterns = [
    path('events/', PublicEventsView.as_view(), name='billetterie-events'),
    path('events/<uuid:event_id>/', PublicEventView.as_view(), name='billetterie-event'),
    path('orders/', OrdersView.as_view(), name='billetterie-orders'),
    path('orders/<str:token>/', OrderView.as_view(), name='billetterie-order'),
]
