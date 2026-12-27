"""Guest list of a private event, in the back-office (ADR-075)."""
import secrets

from django.http import HttpResponse
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.billetterie.application.guest_service import Row
from apps.billetterie.domain import groups, guests, seating
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.exceptions import EventRefused
from apps.billetterie.domain.guests import Household
from apps.billetterie.infrastructure import guest_file
from apps.billetterie.infrastructure.container import event_service, guest_service, invitation_service
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable

from .admin_views import EventView

EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class HouseholdInput(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    places = serializers.IntegerField()
    moments = serializers.ListField(child=serializers.UUIDField(), max_length=10, source='moment_ids')
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    no_smartphone = serializers.BooleanField(required=False)
    helper_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    helper_phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
    honour = serializers.BooleanField(required=False)
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    group = serializers.UUIDField(required=False, allow_null=True, source='group_id')


class AnswerInput(serializers.Serializer):
    coming = serializers.ListField(child=serializers.UUIDField(), max_length=10, allow_null=True)
    people = serializers.IntegerField(default=0)
    children = serializers.IntegerField(default=0)
    how = serializers.ChoiceField([guests.TEAM, guests.HOST], default=guests.TEAM)


class DeadlineInput(serializers.Serializer):
    answers_until = serializers.DateTimeField()


def household_json(h: Household, to_warn: set) -> dict:
    return {'id': h.id, 'name': h.name, 'places': h.places, 'moments': h.moment_ids, 'phone': h.phone,
            'no_smartphone': h.no_smartphone, 'helper_name': h.helper_name, 'helper_phone': h.helper_phone,
            'note': h.note, 'link': h.token, 'sent_at': h.sent_at, 'reminded_at': h.reminded_at, 'coming': h.coming,
            'people': h.people, 'children': h.children, 'answered_at': h.answered_at, 'answered_how': h.answered_how,
            'call_asked_at': h.call_asked_at, 'honour': h.honour, 'title': h.title, 'table': h.table_id, 'group': h.group_id,
            'to_warn': h.id in to_warn}


def counts_json(event: Event, households: list[Household]) -> list[dict]:
    return [{'id': m.id, 'name': m.name, 'capacity': m.capacity, 'reserve': m.reserve, 'available': m.available,
             **vars(guests.count(m, households))} for m in event.moments]


def groups_json(event_id, households: list[Household]) -> list[dict]:
    return [{'id': g.id, 'name': g.name, 'quota': g.quota, **vars(groups.count(households, g.id))}
            for g in guest_service().groups(event_id)]


def requests_json(event_id, households: list[Household]) -> list[dict]:
    """Other phones waiting for an answer."""
    names = {h.id: h for h in households}
    return [{'id': p.id, 'person': p.person, 'household': names[p.household_id].name,
             'places': names[p.household_id].people or names[p.household_id].places, 'at': p.created_at}
            for p in invitation_service().requests(event_id) if p.household_id in names]


def plan_json(event: Event) -> dict:
    moment = seating.seated_moment(event)
    return {'seated_moment': moment and moment.id, 'zones': event.zones,
            'tables': [vars(t) for t in guest_service().tables(event.id)]}


class GuestView(EventView):
    def list(self, event_id, code=status.HTTP_200_OK) -> Response:
        found = guest_service().read(event_id)
        if found is None:
            return introuvable('Événement')
        event, households = found
        # Also once cancelled: its guests must be told
        guests.check_list(event)
        to_warn = guest_service().to_warn(event, households)
        return Response({'answers_until': guests.answers_until(event), 'moments': counts_json(event, households),
                         'households': [household_json(h, to_warn) for h in households],
                         'requests': requests_json(event_id, households), 'groups': groups_json(event_id, households), **plan_json(event)}, status=code)

    def saved(self, event_id, done: bool, what: str, code=status.HTTP_200_OK) -> Response:
        """Never the name of a guest: the journal is kept longer than the list."""
        if not done:
            return introuvable('Foyer')
        event = guest_service().read(event_id)[0]
        activity.record('billetterie_guests_saved', self.request, actor=self.request.user, id=str(event_id),
                        libelle=event.title, etat=what)
        return self.list(event_id, code)

    def entry(self, serializer, **options) -> dict:
        found = serializer(data=self.request.data, **options)
        found.is_valid(raise_exception=True)
        return dict(found.validated_data)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        return response


class GuestsView(GuestView):
    """GET: the whole list and its follow-up. POST: adds a household. PATCH {answers_until}: last day to answer."""

    def get(self, request, event_id):
        return self.list(event_id)

    def post(self, request, event_id):
        done = guest_service().add(event_id, self.entry(HouseholdInput), same_name=request.data.get('same_name') is True)
        return self.saved(event_id, done, 'foyer ajouté', status.HTTP_201_CREATED)

    def patch(self, request, event_id):
        event = guest_service().set_answers_until(event_id, self.entry(DeadlineInput)['answers_until'])
        return self.saved(event_id, event is not None, 'date limite')


class HouseholdView(GuestView):
    def patch(self, request, event_id, household_id):
        done = guest_service().change(event_id, household_id, self.entry(HouseholdInput, partial=True))
        return self.saved(event_id, done, 'foyer modifié')

    def delete(self, request, event_id, household_id):
        return self.saved(event_id, guest_service().remove(event_id, household_id), 'foyer retiré')


class AnswerView(GuestView):
    """PUT {coming, people, children, how}: answer given by phone or in person; `coming` null takes it back."""

    def put(self, request, event_id, household_id):
        return self.saved(event_id, guest_service().answer(event_id, household_id, **self.entry(AnswerInput)),
                          'réponse notée')


class SentView(GuestView):
    """POST: the team opened WhatsApp with the invitation of this household."""

    def post(self, request, event_id, household_id):
        return self.saved(event_id, guest_service().mark_sent(event_id, household_id), 'invitation envoyée')


class WarnedView(GuestView):
    """POST: this household was told of the new date, the new place or the cancellation."""

    def post(self, request, event_id, household_id):
        return self.saved(event_id, guest_service().mark_warned(event_id, household_id), 'foyer prévenu')


class RenewalView(GuestView):
    """POST: new link and new QR code; the former ones stop working."""

    def post(self, request, event_id, household_id):
        return self.saved(event_id, invitation_service().renew(event_id, household_id), 'lien refait')


class PhoneRequestView(GuestView):
    """PATCH {accepted}: another phone may show the QR code of a household, or not."""

    def patch(self, request, event_id, phone_id):
        accepted = serializers.BooleanField().to_internal_value(request.data.get('accepted'))
        return self.saved(event_id, invitation_service().decide(event_id, phone_id, accepted),
                          'téléphone accepté' if accepted else 'téléphone refusé')


def _row_json(row: Row) -> dict:
    return {'line': row.line, 'name': row.values['name'], 'places': row.values['places'], 'errors': row.errors,
            'duplicate': row.duplicate}


class GuestFileView(GuestView):
    """GET: the Excel file to fill in. POST (multipart `file`, `group`, `save`): reads a list, then adds its correct rows
    when `save` is 1. `group`: the one of the lines that name none. `refusal`: why the rows do not fit together."""
    parser_classes = [MultiPartParser]

    def get(self, request, event_id):
        found = guest_service().read(event_id)
        if found is None:
            return introuvable('Événement')
        response = HttpResponse(guest_file.template(found[0], guest_service().groups(event_id)), content_type=EXCEL)
        response['Content-Disposition'] = 'attachment; filename="invites.xlsx"'
        return response

    def post(self, request, event_id):
        found = guest_service().read(event_id)
        if found is None:
            return introuvable('Événement')
        upload = request.FILES.get('file')
        if upload is None or upload.size > guest_file.SIZE_MAX:
            raise EventRefused({'file': ['Choisissez un fichier de 2 Mo au maximum.']})
        known = guest_service().groups(event_id)
        group = next((g.id for g in known if str(g.id) == request.data.get('group')), None)
        try:
            rows = guest_file.read(upload.read(), found[0], known, group)
        except guest_file.UnreadableFile as refusal:
            raise EventRefused({'file': [str(refusal)]}) from None
        save = request.data.get('save') == '1'
        refusal = guest_service().import_rows(event_id, rows, save=save)
        if save:
            return self.saved(event_id, True, 'liste importée')
        return Response({'rows': [_row_json(row) for row in rows], 'refusal': refusal})


class GroupInput(serializers.Serializer):
    id = serializers.UUIDField(required=False, allow_null=True)
    name = serializers.CharField(max_length=200, allow_blank=True)
    quota = serializers.IntegerField()


class GroupsInput(serializers.Serializer):
    groups = GroupInput(many=True, max_length=50)


class MembersInput(serializers.Serializer):
    households = serializers.ListField(child=serializers.UUIDField(), max_length=guests.HOUSEHOLDS_MAX)
    group = serializers.UUIDField()


class GroupsView(GuestView):
    """PUT {groups}: all the groups with their quota; the households of a missing one stay, without a group.
    PATCH {households, group}: puts them in this group."""

    def put(self, request, event_id):
        wanted = [groups.Group(**g) for g in self.entry(GroupsInput)['groups']]
        return self.saved(event_id, guest_service().set_groups(event_id, wanted), 'groupes')

    def patch(self, request, event_id):
        data = self.entry(MembersInput)
        return self.saved(event_id, guest_service().join_group(event_id, data['households'], data['group']), 'groupe choisi')


class TableInput(serializers.Serializer):
    id = serializers.UUIDField(required=False, allow_null=True)
    number = serializers.IntegerField()
    seats = serializers.IntegerField()
    x = serializers.FloatField(min_value=0, max_value=100)
    y = serializers.FloatField(min_value=0, max_value=100)


class ZoneInput(serializers.Serializer):
    name = serializers.CharField(max_length=60)
    x = serializers.FloatField(min_value=0, max_value=100)
    y = serializers.FloatField(min_value=0, max_value=100)


class PlanInput(serializers.Serializer):
    tables = TableInput(many=True, max_length=seating.TABLES_MAX)
    zones = ZoneInput(many=True, max_length=seating.ZONES_MAX)


class SeatInput(serializers.Serializer):
    households = serializers.ListField(child=serializers.UUIDField(), max_length=guests.HOUSEHOLDS_MAX)
    table = serializers.UUIDField(allow_null=True)


class PlanView(GuestView):
    """PUT {tables, zones}: the whole plan. PATCH {households, table}: places them, `table` null takes them out.
    POST: places those who confirmed, `placed` lists them."""

    def put(self, request, event_id):
        data = self.entry(PlanInput)
        tables = [seating.Table(**t) for t in data['tables']]
        return self.saved(event_id, guest_service().set_plan(event_id, tables, data['zones']), 'plan de table')

    def patch(self, request, event_id):
        data = self.entry(SeatInput)
        return self.saved(event_id, guest_service().seat(event_id, data['households'], data['table']), 'table choisie')

    def post(self, request, event_id):
        placed = guest_service().propose_seats(event_id)
        response = self.saved(event_id, placed is not None, 'tables proposées')
        if placed is not None:
            response.data['placed'] = placed
        return response


class PrintView(GuestView):
    """GET: QR codes in use, for the paper cards and the list of the entrance."""

    def get(self, request, event_id):
        if guest_service().read(event_id) is None:
            return introuvable('Événement')
        return Response({'codes': [{'household': p.household_id, 'moment': p.moment_id, 'number': p.number, 'code': p.code,
                                    'places': p.places} for p in guest_service().codes(event_id)]})


class HostLinkView(EventView):
    """POST: opens the page of the host, or changes its address. DELETE: closes it."""

    def post(self, request, event_id):
        return self._set(request, event_id, secrets.token_urlsafe(32))

    def delete(self, request, event_id):
        return self._set(request, event_id, None)

    def _set(self, request, event_id, link):
        def change(event: Event) -> None:
            guests.check_private(event)
            event.host_link = link

        return self.answer(request, event_service().events.change(event_id, change), 'billetterie_event_saved')
