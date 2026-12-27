"""Card of a guest, with its personal link (ADR-075). The phone sends the key it keeps: only an accepted phone sees the
names and the QR code (R25). Always POST: neither the key nor the names stay in an address."""
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.billetterie.application.invitation_service import Card
from apps.billetterie.domain import guests, invitation
from apps.billetterie.domain.exceptions import EventRefused, InvitationRefused, TransitionRefused
from apps.billetterie.infrastructure.container import invitation_service
from shared.backoffice_kit.views import introuvable
from shared.securite.limites import limite_ip

from .public_views import PublicView, news_json, voices_json


class PhoneInput(serializers.Serializer):
    phone = serializers.RegexField(r'^[0-9a-f]{32,64}$')


class AnswerInput(PhoneInput):
    coming = serializers.ListField(child=serializers.UUIDField(), max_length=10)
    people = serializers.IntegerField(default=0)
    children = serializers.IntegerField(default=0)


class AccessInput(PhoneInput):
    person = serializers.CharField(min_length=2, max_length=invitation.PERSON_MAX)


def card_json(request, card: Card) -> dict:
    event, household = card.event, card.household
    shown = {'state': card.state, 'style': event.style or None}
    if card.state == invitation.OTHER_PHONE:
        # Nothing about the household, not even that it answered
        return {**shown, 'request': card.own_phone and card.own_phone.status}
    shown['event'] = {'title': event.title, 'card': event.card or None}
    if card.state == invitation.EVENT_CANCELLED:
        return shown
    codes = {p.moment_id: p for p in card.passes}
    moments = [m for m in event.moments if m.id in household.moment_ids]
    return {
        **shown, 'voices': voices_json(request, event), 'answers_until': guests.answers_until(event),
        'news': [news_json(n) for n in card.news], 'can_answer': card.can_answer, 'phones': card.phones,
        'household': {'name': household.name, 'places': household.places, 'helper': household.helper_name,
                      'coming': household.coming, 'people': household.people, 'children': household.children,
                      'call_asked': household.call_asked_at is not None},
        'moments': [{'id': m.id, 'name': m.name, 'starts_at': m.starts_at, 'ends_at': m.ends_at, 'place': m.place,
                     'code': codes[m.id].code if m.id in codes else None,
                     'number': codes[m.id].number if m.id in codes else None,
                     'entered': codes[m.id].entered if m.id in codes else 0} for m in moments],
    }


class InvitationView(PublicView):
    """POST {phone}: opens the card."""
    throttle_classes = [limite_ip('billetterie_invitation', 300, 3600)]

    def post(self, request, token):
        return self.shown(invitation_service().open(token, self.entry(PhoneInput)['phone']))

    def entry(self, serializer) -> dict:
        found = serializer(data=self.request.data)
        found.is_valid(raise_exception=True)
        return dict(found.validated_data)

    def shown(self, card: Card | None) -> Response:
        return Response(card_json(self.request, card)) if card else introuvable('Invitation')

    def handle_exception(self, exc):
        code = None
        if isinstance(exc, InvitationRefused):
            code = exc.code
        elif isinstance(exc, TransitionRefused):
            code = 'closed'
        elif isinstance(exc, EventRefused):
            # Its places were given to someone else after a first answer
            code = 'full' if 'places' in exc.errors else 'wrong'
        if code:
            return Response({'code': code}, status=status.HTTP_409_CONFLICT)
        return super().handle_exception(exc)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response


class InvitationAnswerView(InvitationView):
    """PUT {phone, coming, people, children}"""
    http_method_names = ['put', 'options']
    throttle_classes = [limite_ip('billetterie_reponse', 60, 3600)]

    def put(self, request, token):
        data = self.entry(AnswerInput)
        return self.shown(invitation_service().answer(token, data.pop('phone'), **data))


class InvitationAccessView(InvitationView):
    """POST {phone, person}: another phone of the same household asks to show the card."""
    throttle_classes = [limite_ip('billetterie_acces', 20, 3600)]

    def post(self, request, token):
        data = self.entry(AccessInput)
        return self.shown(invitation_service().ask_access(token, data['phone'], data['person']))


class InvitationCallView(InvitationView):
    """POST {phone}: the guest prefers to be called."""
    throttle_classes = [limite_ip('billetterie_appel', 20, 3600)]

    def post(self, request, token):
        return self.shown(invitation_service().ask_call(token, self.entry(PhoneInput)['phone']))
