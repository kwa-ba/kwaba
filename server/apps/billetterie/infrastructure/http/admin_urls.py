from django.urls import path

from .admin_views import (
    EventAdminView,
    EventCancellationView,
    EventCardView,
    EventPosterView,
    EventPublicationView,
    EventsAdminView,
    EventStyleView,
    EventVoiceView,
)
from .entrance_admin import EntranceDeviceView, EntranceView
from .guest_views import (
    AnswerView,
    GuestFileView,
    GuestsView,
    HostLinkView,
    HouseholdView,
    PhoneRequestView,
    PlanView,
    PrintView,
    RenewalView,
    SentView,
)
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
    path('events/<uuid:event_id>/card/', EventCardView.as_view(), name='admin-billetterie-event-card'),
    path('events/<uuid:event_id>/voices/<str:language>/', EventVoiceView.as_view(), name='admin-billetterie-event-voice'),
    path('events/<uuid:event_id>/entrance/', EntranceView.as_view(), name='admin-billetterie-entrance'),
    path('events/<uuid:event_id>/entrance/<uuid:device_id>/', EntranceDeviceView.as_view(),
         name='admin-billetterie-entrance-device'),
    path('events/<uuid:event_id>/guests/', GuestsView.as_view(), name='admin-billetterie-guests'),
    path('events/<uuid:event_id>/guests/file/', GuestFileView.as_view(), name='admin-billetterie-guest-file'),
    path('events/<uuid:event_id>/guests/<uuid:household_id>/', HouseholdView.as_view(), name='admin-billetterie-household'),
    path('events/<uuid:event_id>/guests/<uuid:household_id>/answer/', AnswerView.as_view(),
         name='admin-billetterie-household-answer'),
    path('events/<uuid:event_id>/guests/<uuid:household_id>/sent/', SentView.as_view(),
         name='admin-billetterie-household-sent'),
    path('events/<uuid:event_id>/guests/<uuid:household_id>/renewal/', RenewalView.as_view(),
         name='admin-billetterie-household-renewal'),
    path('events/<uuid:event_id>/phones/<uuid:phone_id>/', PhoneRequestView.as_view(),
         name='admin-billetterie-phone-request'),
    path('events/<uuid:event_id>/plan/', PlanView.as_view(), name='admin-billetterie-plan'),
    path('events/<uuid:event_id>/prints/', PrintView.as_view(), name='admin-billetterie-prints'),
    path('events/<uuid:event_id>/host/', HostLinkView.as_view(), name='admin-billetterie-host'),
    path('events/<uuid:event_id>/rides/', EventRidesView.as_view(), name='admin-billetterie-event-rides'),
    path('rides/<uuid:ride_id>/report/', RideReportView.as_view(), name='admin-billetterie-ride-report'),
]
