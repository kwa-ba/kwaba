from django.urls import path

from .admin_views import EventAdminView, EventCancellationView, EventPosterView, EventPublicationView, EventsAdminView, EventStyleView
from .entrance_admin import EntranceDeviceView, EntranceView
from .ride_views import EventRidesView, RideReportView

urlpatterns = [
    path('events/', EventsAdminView.as_view(), name='admin-billetterie-events'),
    path('events/<uuid:event_id>/', EventAdminView.as_view(), name='admin-billetterie-event'),
    path('events/<uuid:event_id>/publication/', EventPublicationView.as_view(),
         name='admin-billetterie-event-publication'),
    path('events/<uuid:event_id>/cancellation/', EventCancellationView.as_view(),
         name='admin-billetterie-event-cancellation'),
    path('events/<uuid:event_id>/poster/', EventPosterView.as_view(), name='admin-billetterie-event-poster'),
    path('events/<uuid:event_id>/style/', EventStyleView.as_view(), name='admin-billetterie-event-style'),
    path('events/<uuid:event_id>/entrance/', EntranceView.as_view(), name='admin-billetterie-entrance'),
    path('events/<uuid:event_id>/entrance/<uuid:device_id>/', EntranceDeviceView.as_view(),
         name='admin-billetterie-entrance-device'),
    path('events/<uuid:event_id>/rides/', EventRidesView.as_view(), name='admin-billetterie-event-rides'),
    path('rides/<uuid:ride_id>/report/', RideReportView.as_view(), name='admin-billetterie-ride-report'),
]
