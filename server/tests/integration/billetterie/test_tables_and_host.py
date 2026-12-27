"""ADR-076: table plan, guests of honour, protocol and page of the host."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie.models import EntryDeviceModel, HouseholdModel, PassModel, TableModel
from tests.integration.billetterie.test_entrance import call, phone
from tests.integration.billetterie.test_guests import ADMIN, admin, event, invite, make_event, note  # noqa: F401
from tests.integration.billetterie.test_invitations import FIRST, SECOND, answer, ask, open_card  # noqa: F401

SPOT = {'x': 20, 'y': 30}


def plan(admin, event, *seats, zones=()):  # noqa: F811
    tables = [{'number': n, 'seats': s, **SPOT} for n, s in enumerate(seats, 1)]
    return admin.put(f'{ADMIN}{event.pk}/plan/', {'tables': tables, 'zones': list(zones)}, format='json')


def seat(admin, event, table, *households):  # noqa: F811
    return admin.patch(f'{ADMIN}{event.pk}/plan/', {'households': [str(h.pk) for h in households], 'table': table}, format='json')


def protocol(event) -> str:  # noqa: F811
    token = phone(event)
    assert EntryDeviceModel.objects.filter(token=token).update(role='protocol') == 1
    return token


def search(token, event, text):  # noqa: F811
    return APIClient().get(f'/api/v1/billetterie/entry/{token}/search/', {'moment': event.moments.get().pk, 'q': text}).data['results']


def test_the_table_is_told_at_the_entrance_and_never_on_the_card(admin, event):  # noqa: F811
    invite(admin, event, no_smartphone=True)
    household = HouseholdModel.objects.get()
    saved = plan(admin, event, 10, 10, zones=[{'name': 'Mariés', 'x': 50, 'y': 8}])
    assert saved.status_code == 200, saved.data
    assert [t['number'] for t in saved.data['tables']] == [1, 2] and saved.data['zones'][0]['name'] == 'Mariés'
    assert seat(admin, event, str(saved.data['tables'][1]['id']), household).status_code == 200
    note(admin, event, household, 4)
    token = phone(event)
    [found] = search(token, event, 'mensah')
    assert (found['table'], found['escort']) == (2, True)
    entered = call(token, 'readings', event, code=PassModel.objects.get().code).data
    assert entered['pass']['table'] == 2
    assert 'table' not in open_card(household).data


def test_a_table_taken_out_leaves_its_households_to_be_placed(admin, event):  # noqa: F811
    invite(admin, event)
    tables = plan(admin, event, 10, 8).data['tables']
    seat(admin, event, str(tables[0]['id']), HouseholdModel.objects.get())
    kept = admin.put(f'{ADMIN}{event.pk}/plan/', {'tables': [{**tables[1], 'id': str(tables[1]['id']), 'seats': 12}], 'zones': []}, format='json')
    assert [(t['id'], t['seats']) for t in kept.data['tables']] == [(tables[1]['id'], 12)]
    assert kept.data['households'][0]['table'] is None


def test_the_table_of_another_event_is_refused(admin, event):  # noqa: F811
    invite(admin, event)
    other = make_event()
    plan(admin, other, 10)
    assert seat(admin, event, str(TableModel.objects.get().pk), HouseholdModel.objects.get()).status_code == 404
    # Nor is a table of another event taken over by its identifier
    stolen = TableModel.objects.get()
    admin.put(f'{ADMIN}{event.pk}/plan/', {'tables': [{'id': str(stolen.pk), 'number': 9, 'seats': 9, **SPOT}], 'zones': []}, format='json')
    stolen.refresh_from_db()
    assert (stolen.event_id, stolen.number) == (other.pk, 1)


def test_the_proposal_lists_what_it_placed(admin, event):  # noqa: F811
    invite(admin, event, 'Famille Mensah', 4)
    invite(admin, event, 'Famille Kossi', 2)
    mensah = HouseholdModel.objects.get(name='Famille Mensah')
    note(admin, event, mensah, 4)
    plan(admin, event, 10)
    done = admin.post(f'{ADMIN}{event.pk}/plan/')
    assert done.data['placed'] == [mensah.pk]
    assert seat(admin, event, None, mensah).data['households'][0]['table'] is None


def test_a_guest_of_honour_is_expected_without_an_answer_and_hidden_from_the_reception(admin, event):  # noqa: F811
    added = invite(admin, event, 'Togbui Agbodjan', 5, honour=True, title='Chef traditionnel')
    assert added.data['moments'][0]['confirmed'] == 5 and added.data['moments'][0]['waiting'] == 0
    ticket = PassModel.objects.get()
    reception, received_by = phone(event), protocol(event)
    assert call(reception, 'readings', event, code=ticket.code).data['result'] == 'honour'
    assert call(reception, 'readings', event, code=ticket.code).data.get('pass') is None
    # A few letters tell nothing, the whole name only to call the protocol
    assert search(reception, event, 'agbo') == []
    assert [set(r) for r in search(reception, event, 'togbui agbodjan')] == [{'id', 'honour'}]
    refused = call(reception, 'entries', event, pass_id=str(ticket.pk), count=5, how='name').data
    assert refused['result'] == 'honour' and 'Togbui' not in str(refused)
    route = f'/api/v1/billetterie/entry/{{}}/honour/?moment={event.moments.get().pk}'
    assert APIClient().get(route.format(reception)).status_code == 409
    [guest] = APIClient().get(route.format(received_by)).data['results']
    assert (guest['holder'], guest['title'], guest['places']) == ('Togbui Agbodjan', 'Chef traditionnel', 5)
    assert call(received_by, 'entries', event, pass_id=str(ticket.pk), count=3, how='name').data['pass']['left'] == 2


def test_publishing_expects_the_guests_of_honour(admin):  # noqa: F811
    event = make_event(status='draft')  # noqa: F811
    invite(admin, event, 'Mme la Ministre', 3, honour=True)
    assert not PassModel.objects.exists()
    assert admin.post(f'{ADMIN}{event.pk}/publication/').status_code == 200
    assert PassModel.objects.get().places == 3


def test_a_guest_who_is_no_longer_of_honour_must_answer(admin, event):  # noqa: F811
    invite(admin, event, 'Mme la Ministre', 3, honour=True)
    household = HouseholdModel.objects.get()
    changed = admin.patch(f'{ADMIN}{event.pk}/guests/{household.pk}/', {'honour': False}, format='json')
    assert changed.status_code == 200, changed.data
    assert not PassModel.objects.filter(cancelled=False).exists()


def test_the_team_chooses_the_phone_of_the_protocol(admin, event):  # noqa: F811
    phone(event, authorized=False)
    device = EntryDeviceModel.objects.get()
    entrance = f'{ADMIN}{event.pk}/entrance/'
    admin.patch(f'{entrance}{device.pk}/', {'status': 'authorized', 'role': 'protocol'}, format='json')
    device.refresh_from_db()
    assert (device.status, device.role) == ('authorized', 'protocol')
    assert admin.patch(entrance, {'protocol_name': 'Afi', 'protocol_phone': '12'}, format='json').status_code == 400
    saved = admin.patch(entrance, {'protocol_name': 'Afi', 'protocol_phone': '90 11 22 33'}, format='json')
    assert saved.data['protocol_phone'] == '+22890112233'


def test_the_host_follows_without_numbers_codes_or_links(admin, event):  # noqa: F811
    event.answers_until = timezone.now() + timedelta(hours=1)
    event.save()
    invite(admin, event, phone='90 12 34 56')
    household = HouseholdModel.objects.get()
    link = admin.post(f'{ADMIN}{event.pk}/host/').data['host_link']
    answer(household, 3)
    shown = APIClient().get(f'/api/v1/billetterie/host/{link}/')
    assert shown.status_code == 200, shown.data
    assert shown.data['households'][0]['people'] == 3
    text = shown.content.decode()
    for secret in ('90123456', household.token, PassModel.objects.get().code):
        assert secret not in text
    assert ask(household, SECOND).status_code in (200, 201)
    [request] = APIClient().get(f'/api/v1/billetterie/host/{link}/').data['requests']
    done = APIClient().patch(f'/api/v1/billetterie/host/{link}/phones/{request["id"]}/', {'accepted': True}, format='json')
    assert done.status_code == 200 and done.data['requests'] == []


def test_the_page_of_the_host_closes_and_changes_address(admin, event):  # noqa: F811
    first = admin.post(f'{ADMIN}{event.pk}/host/').data['host_link']
    second = admin.post(f'{ADMIN}{event.pk}/host/').data['host_link']
    assert APIClient().get(f'/api/v1/billetterie/host/{first}/').status_code == 404
    assert APIClient().get(f'/api/v1/billetterie/host/{second}/').status_code == 200
    assert admin.delete(f'{ADMIN}{event.pk}/host/').data['host_link'] is None
    assert APIClient().get(f'/api/v1/billetterie/host/{second}/').status_code == 404


def test_the_prints_give_the_codes_to_the_team_only(admin, event):  # noqa: F811
    invite(admin, event)
    note(admin, event, HouseholdModel.objects.get(), 2)
    [code] = admin.get(f'{ADMIN}{event.pk}/prints/').data['codes']
    assert (code['code'], code['places']) == (PassModel.objects.get().code, 2)
    assert APIClient().get(f'{ADMIN}{event.pk}/prints/').status_code in (401, 403)


def test_the_manager_sees_the_entries_without_a_code_and_the_end_of_the_number(admin, event):  # noqa: F811
    invite(admin, event, phone='90 12 34 56')
    note(admin, event, HouseholdModel.objects.get(), 4)
    token = phone(event)
    [found] = search(token, event, 'mensah')
    assert found['phone_end'] == '456'
    call(token, 'entries', event, pass_id=str(found['id']), count=2, how='name')
    call(token, 'exceptions', event, name='Yao', count=1, reason='Oublié dans la liste', manager_code=event.manager_code)
    call(token, 'entries', event, pass_id=str(found['id']), count=1, how='code')
    seen = admin.get(f'{ADMIN}{event.pk}/entrance/').data['by_hand']
    assert [(e['name'], e['how'], e['count']) for e in seen] == [('Yao', 'exception', 1), ('Famille Mensah', 'name', 2)]
    assert seen[0]['person'] == 'Efua' and seen[0]['reason']
