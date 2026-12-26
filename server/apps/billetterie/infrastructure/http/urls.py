from django.urls import path

from .public_views import PublicEventsView, PublicEventView

urlpatterns = [
    path('events/', PublicEventsView.as_view(), name='billetterie-events'),
    path('events/<uuid:event_id>/', PublicEventView.as_view(), name='billetterie-event'),
]
