"""Entrance, on the phones of the reception, without an account: their secret link gives access once accepted."""
import secrets

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.billetterie.application.entry_service import Reading
from apps.billetterie.domain import entry, orders
from apps.billetterie.domain.entities import PRIVATE
from apps.billetterie.domain.entry import Entry, Pass
from apps.billetterie.domain.exceptions import EntryRefused
from apps.billetterie.infrastructure import wallets
from apps.billetterie.infrastructure.container import entry_service, event_service, order_service
from apps.billetterie.infrastructure.persistence.models import EventModel
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable
from shared.securite.limites import Tentatives, limite_ip

from .public_views import PublicView, news_json, poster_address

SEARCH_MIN = 2


class JoinInput(serializers.Serializer):
    person = serializers.CharField(min_length=2, max_length=60)


class ReadingInput(serializers.Serializer):
    moment_id = serializers.UUIDField()
    code = serializers.CharField(max_length=200)
    attempt = serializers.UUIDField()


class EntryInput(serializers.Serializer):
    moment_id = serializers.UUIDField()
    pass_id = serializers.UUIDField()
    count = serializers.IntegerField()
    how = serializers.ChoiceField([entry.BY_CODE, entry.BY_NAME])
    attempt = serializers.UUIDField()


class ExceptionInput(serializers.Serializer):
    moment_id = serializers.UUIDField()
    name = serializers.CharField(max_length=80)
    count = serializers.IntegerField()
    reason = serializers.CharField(max_length=200)
    attempt = serializers.UUIDField()


class MainInput(serializers.Serializer):
    # Said by the manager when the current main phone is silent
    stopped = serializers.BooleanField(default=False)


class OfflineEntryInput(serializers.Serializer):
    attempt = serializers.UUIDField()
    pass_id = serializers.UUIDField()
    count = serializers.IntegerField(min_value=1, max_value=1000)
    how = serializers.ChoiceField([entry.BY_CODE, entry.BY_NAME])
    at = serializers.DateTimeField()


class SyncInput(serializers.Serializer):
    # Clock of the phone when it sends
    sent_at = serializers.DateTimeField()
    entries = OfflineEntryInput(many=True, max_length=entry.SYNC_MAX)


def _pass_json(found: Pass) -> dict:
    return {'id': found.id, 'number': found.number, 'holder': found.holder, 'label': found.label,
            'places': found.places, 'entered': found.entered, 'left': found.left, 'table': found.table, 'escort': found.escort, 'phone_end': found.phone_end,
            'honour': False}


def _honour_json(found: Pass) -> dict:
    """For the protocol only."""
    return {**_pass_json(found), 'title': found.title, 'honour': True}


def _entry_json(done: Entry) -> dict:
    return {'id': done.id, 'count': done.count, 'at': done.at}


def _counts(moment_id) -> dict:
    entered, expected = entry_service().counts(moment_id)
    return {'entered': entered, 'expected': expected}


def _reading_json(reading: Reading, moment_id) -> dict:
    return {
        'result': reading.result, 'pass': reading.found and _pass_json(reading.found),
        'entry': reading.entry and _entry_json(reading.entry),
        'before': [{**_entry_json(done), 'device': device} for done, device in reading.before],
        'counts': _counts(moment_id),
    }


class EntryView(PublicView):
    def handle_exception(self, exc):
        if isinstance(exc, EntryRefused):
            return Response({'code': exc.code, **exc.details}, status=status.HTTP_409_CONFLICT)
        return super().handle_exception(exc)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def entry(self, serializer) -> dict:
        found = serializer(data=self.request.data)
        found.is_valid(raise_exception=True)
        return found.validated_data

    def check_manager(self, token: str) -> None:
        """Six digits: ten tries for the whole event, then a quarter of an hour."""
        session = entry_service().session(token)
        if session is None:
            raise EntryRefused(entry.NOT_AUTHORIZED)
        event_id = session[0].event_id
        tries = Tentatives(f'billetterie_responsable:{event_id}', 10, 900)
        expected = EventModel.objects.values_list('manager_code', flat=True).get(pk=event_id)
        if not tries.essayer() or not secrets.compare_digest(
                str(self.request.data.get('manager_code', '')).encode(), expected.encode()):
            raise EntryRefused(entry.WRONG_CODE)
        tries.reussite()


class JoinView(EntryView):
    """POST {person}: a phone asks to help at the entrance."""
    throttle_classes = [limite_ip('billetterie_accueil', 30, 3600)]

    def post(self, request, link):
        device = entry_service().join(link, self.entry(JoinInput)['person'])
        if device is None:
            return introuvable('Événement')
        return Response({'token': device.token}, status=status.HTTP_201_CREATED)


class SessionView(EntryView):
    """GET: the state of this phone, and the event once accepted."""

    def get(self, request, token):
        session = entry_service().session(token)
        if session is None:
            return introuvable('Téléphone')
        device, event = session
        entry_service().seen(device)
        main = entry_service().main_of(event.id)
        shown = {'status': device.status, 'number': device.number, 'label': device.label, 'person': device.person,
                 'role': device.role, 'event': event.title,
                 'invited': event.kind == PRIVATE}
        if device.status == entry.AUTHORIZED:
            shown['moments'] = [{'id': m.id, 'name': m.name, 'starts_at': m.starts_at, 'ends_at': m.ends_at,
                                 **_counts(m.id)} for m in event.moments if m.entry_control]
            shown['is_main'] = device.is_main
            # Where to send the guests when this phone stops
            shown['main'] = {'label': main.label, 'person': main.person} if main else None
            shown['protocol'] = {'name': event.protocol_name, 'phone': event.protocol_phone}
        return Response(shown)


class AuthorizationView(EntryView):
    """POST {manager_code}: the manager accepts this phone on the spot."""

    def post(self, request, token):
        self.check_manager(token)
        device, _ = entry_service().session(token)
        if device.status == entry.REVOKED:
            raise EntryRefused(entry.NOT_AUTHORIZED)
        role = entry.PROTOCOL if request.data.get('role') == entry.PROTOCOL else entry.RECEPTION
        entry_service().set_status(device.event_id, device.id, entry.AUTHORIZED, role)
        return Response({'status': entry.AUTHORIZED})


class MainView(EntryView):
    """POST {manager_code, stopped}: this phone becomes the one that goes on without network."""

    def post(self, request, token):
        data = self.entry(MainInput)
        self.check_manager(token)
        device, _ = entry_service().session(token)
        entry_service().set_main(device.event_id, device.id, data['stopped'])
        return Response({'is_main': True})


class OfflineView(EntryView):
    """GET: the list kept by the main phone. POST {sent_at, entries}: what it recorded without network."""

    def get(self, request, token):
        found, retired = entry_service().offline_list(token)
        return Response({
            'passes': [self._kept(p) for p in found],
            'retired': [{'key': entry.code_key(code), 'pass_id': pass_id} for code, pass_id in retired],
        })

    @staticmethod
    def _kept(found: Pass) -> dict:
        shown = {'id': found.id, 'key': entry.code_key(found.code), 'moment_id': found.moment_id}
        if found.honour:
            # Neither its name nor its places: the reception calls the protocol (R26)
            return {**shown, 'honour': True, 'cancelled': found.cancelled}
        return {**_pass_json(found), **shown, 'cancelled': found.cancelled}

    def post(self, request, token):
        data = self.entry(SyncInput)
        answer = entry_service().sync(token, data['sent_at'], data['entries'])
        return Response({'done': answer.done,
                         'over': [{'holder': p.holder, 'number': p.number, 'count': n} for p, n in answer.over]})


class ReadingsView(EntryView):
    def post(self, request, token):
        data = self.entry(ReadingInput)
        return Response(_reading_json(entry_service().read(token, **data), data['moment_id']))


class EntriesView(EntryView):
    def post(self, request, token):
        data = self.entry(EntryInput)
        return Response(_reading_json(entry_service().enter(token, **data), data['moment_id']))


class SearchView(EntryView):
    """GET ?moment=&q=: tickets by name or number, two letters at least."""

    def get(self, request, token):
        text = request.query_params.get('q', '').strip()[:80]
        moment = serializers.UUIDField().to_internal_value(request.query_params.get('moment', ''))
        found = entry_service().search(token, moment, text) if len(text) >= SEARCH_MIN else []
        if not any(p.honour for p in found):
            return Response({'results': [_pass_json(p) for p in found]})
        # The reception only learns that the protocol must be called (R26)
        return Response({'results': [{'id': p.id, 'honour': True} if p.honour else _pass_json(p) for p in found]})


class HonourView(EntryView):
    """GET ?moment=: guests of honour, on the phone of the protocol."""

    def get(self, request, token):
        moment = serializers.UUIDField().to_internal_value(request.query_params.get('moment', ''))
        return Response({'results': [_honour_json(p) for p in entry_service().honour(token, moment)],
                         'counts': _counts(moment)})


class ExceptionsView(EntryView):
    """POST {…, manager_code}: someone who is not on the list, on the reserve."""

    def post(self, request, token):
        data = self.entry(ExceptionInput)
        self.check_manager(token)
        done = entry_service().exception(token, **data)
        # Never the name of the guest: the journal is kept longer than the list
        activity.record('billetterie_entry_exception', request, id=str(done.event_id), libelle='Entrée par exception',
                        motif=done.reason, count=done.count)
        return Response({'entry': _entry_json(done), 'counts': _counts(data['moment_id'])})


class UndoView(EntryView):
    """POST {entry_id, manager_code}: an entry recorded by mistake; it stays in the history."""

    def post(self, request, token):
        entry_id = serializers.UUIDField().to_internal_value(request.data.get('entry_id'))
        self.check_manager(token)
        if not entry_service().undo(token, entry_id):
            return introuvable('Entrée')
        return Response({'undone': True})


class TicketView(EntryView):
    """GET: a ticket, for whoever has its link."""

    def get(self, request, token):
        found = entry_service().ticket(token)
        if found is None:
            return introuvable('Billet')
        ticket, event = found
        moment = entry.find_moment(event, ticket.moment_id)
        order = order_service().orders.of_id(ticket.order_id) if ticket.order_id else None
        changed = orders.order_news(order, event, event_service().changes(event.id), order.opened_at) if order else None
        category = next((i for i, c in enumerate(moment.categories) if c.name == ticket.label), 0)
        return Response({
            'number': ticket.number, 'holder': ticket.holder, 'label': ticket.label, 'places': ticket.places,
            'entered': ticket.entered, 'cancelled': ticket.cancelled, 'code': None if ticket.cancelled else ticket.code,
            # Rank of the category, which gives its colour
            'rank': category, 'change': changed and news_json(changed),
            'wallets': wallets.offered() if wallets.can_hold(ticket, event, moment, timezone.now()) else [], 'style': event.style or None,
            'event': {'id': event.id, 'title': event.title, 'poster': poster_address(request, event),
                      'moment': moment.name, 'starts_at': moment.starts_at, 'place': moment.place},
        })
