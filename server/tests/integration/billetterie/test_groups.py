"""ADR-082: quotas by group of guests."""
import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.models import GroupModel, HouseholdModel
from tests.integration.billetterie.test_guests import (  # noqa: F401
    ADMIN,
    admin,
    event,
    excel,
    invite,
    make_event,
    note,
    send,
)
from tests.integration.billetterie.test_invitations import FIRST


def save_groups(admin, event, *groups):  # noqa: F811
    return admin.put(f'{ADMIN}{event.pk}/groups/', {'groups': [
        {'name': name, 'quota': quota, **({'id': str(pk)} if pk else {})} for name, quota, pk in groups]}, format='json')


@pytest.fixture
def sides(admin, event):  # noqa: F811
    done = save_groups(admin, event, ('Famille de la mariée', 8, None), ('Famille du marié', 6, None))
    assert done.status_code == 200, done.data
    return [str(g['id']) for g in done.data['groups']]


def test_a_group_never_passes_its_quota_even_with_free_places(admin, event, sides):  # noqa: F811
    hers, his = sides
    assert invite(admin, event, 'Famille Mensah', 5, group=his).status_code == 201
    refused = invite(admin, event, 'Famille Agbeko', 2, group=his)
    assert refused.status_code == 400
    assert refused.data == {'places': ['Famille du marié : 7 places pour un quota de 6.']}
    done = invite(admin, event, 'Famille Agbeko', 2, group=hers)
    assert done.status_code == 201
    assert [(g['name'], g['quota'], g['given'], g['waiting'], g['households']) for g in done.data['groups']] == [
        ('Famille de la mariée', 8, 2, 2, 1), ('Famille du marié', 6, 5, 5, 1)]
    # Nor by changing its places, nor by changing its group
    agbeko = HouseholdModel.objects.get(name='Famille Agbeko')
    assert admin.patch(f'{ADMIN}{event.pk}/guests/{agbeko.pk}/', {'group': his}, format='json').status_code == 400
    assert admin.patch(f'{ADMIN}{event.pk}/guests/{agbeko.pk}/', {'places': 9}, format='json').status_code == 400


def test_places_given_back_return_to_the_group(admin, event, sides):  # noqa: F811
    his = sides[1]
    invite(admin, event, 'Famille Mensah', 6, group=his)
    mensah = HouseholdModel.objects.get()
    assert note(admin, event, mensah, 4).status_code == 200
    assert invite(admin, event, 'Yao', 2, group=his).status_code == 201
    # Given to someone else since
    assert 'places' in note(admin, event, mensah, 5).data
    assert note(admin, event, mensah, 0, coming=False).data['groups'][1]['given'] == 2


def test_a_guest_only_learns_that_the_places_are_gone(admin, event, sides):  # noqa: F811
    invite(admin, event, 'Famille Mensah', 6, group=sides[1])
    mensah = HouseholdModel.objects.get()
    note(admin, event, mensah, 0, coming=False)
    invite(admin, event, 'Yao', 6, group=sides[1])
    event.answers_until = timezone.now() + timedelta(hours=1)
    event.save()
    moments = [str(m.pk) for m in event.moments.all()]
    refused = APIClient().put(f'/api/v1/billetterie/invitations/{mensah.token}/answer/', {'coming': moments, 'people': 2, 'phone': FIRST}, format='json')
    assert (refused.status_code, refused.json()) == (409, {'code': 'full'})


def test_once_there_are_groups_a_new_household_has_one(admin, event):  # noqa: F811
    invite(admin, event, 'Avant', 2)
    [group] = save_groups(admin, event, ('Amis', 10, None)).data['groups']
    assert 'group' in invite(admin, event, 'Après', 2).data
    assert 'group' in invite(admin, event, 'Après', 2, group=str(uuid.uuid4())).data
    before = HouseholdModel.objects.get()
    url = f'{ADMIN}{event.pk}/guests/{before.pk}/'
    # The older one can still be corrected, then never leaves its group for none
    assert admin.patch(url, {'places': 3, 'group': None}, format='json').status_code == 200
    joined = admin.patch(f'{ADMIN}{event.pk}/groups/', {'households': [str(before.pk)], 'group': group['id']}, format='json')
    assert joined.data['groups'][0]['given'] == 3
    assert 'group' in admin.patch(url, {'group': None}, format='json').data


def test_households_join_a_group_together_or_not_at_all(admin, event):  # noqa: F811
    for name in ('Ama', 'Kofi', 'Yao'):
        invite(admin, event, name, 3)
    [group] = save_groups(admin, event, ('Amis', 8, None)).data['groups']
    everyone = [str(pk) for pk in HouseholdModel.objects.values_list('pk', flat=True)]
    url = f'{ADMIN}{event.pk}/groups/'
    assert 'places' in admin.patch(url, {'households': everyone, 'group': group['id']}, format='json').data
    assert not HouseholdModel.objects.filter(group__isnull=False).exists()
    assert admin.patch(url, {'households': everyone[:2], 'group': group['id']}, format='json').status_code == 200
    other = GroupModel.objects.create(event=make_event(), name='Autre', quota=9, position=0)
    assert admin.patch(url, {'households': everyone[:1], 'group': str(other.pk)}, format='json').status_code == 404


def test_the_groups_change_without_losing_a_guest(admin, event, sides):  # noqa: F811
    invite(admin, event, 'Famille Mensah', 5, group=sides[1])
    low = save_groups(admin, event, ('Mariée', 8, sides[0]), ('Marié', 4, sides[1]))
    assert low.data == {'groups': ['Marié : 5 places déjà données, le quota ne peut pas être de 4.']}
    renamed = save_groups(admin, event, ('Marié', 5, sides[1]), ('Mariée', 8, sides[0])).data
    assert [g['name'] for g in renamed['groups']] == ['Marié', 'Mariée'] and renamed['households'][0]['group'] == uuid.UUID(sides[1])
    left = save_groups(admin, event, ('Mariée', 8, sides[0])).data
    assert left['households'][0]['group'] is None and len(left['groups']) == 1
    for wrong in ([('Amis', 5, None), ('amis', 5, None)], [('A', 5, None)], [('Amis', 0, None)],
                  [(f'Groupe {n}', 5, None) for n in range(9)]):
        assert 'groups' in save_groups(admin, event, *wrong).data


@pytest.mark.django_db(transaction=True)
def test_two_additions_at_once_never_share_the_last_places(admin):  # noqa: F811
    event = make_event(capacity=50)  # noqa: F811
    group = save_groups(admin, event, ('Amis', 4, None)).data['groups'][0]['id']

    def add(name):
        try:
            return invite(admin, event, name, 3, group=group).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(add, ['Ama', 'Kofi', 'Yao', 'Efua']))
    assert codes == [201, 400, 400, 400]


def test_a_list_is_imported_for_one_group_or_line_by_line(admin, event, sides):  # noqa: F811
    hers, his = sides
    content = excel(['Nom', 'Places', 'Côté'], ['Ama', 2, None], ['Kofi', 3, 'famille du marie'], ['Yao', 1, 'Voisins'])
    rows = send(admin, event, content).data['rows']
    assert [bool(r['errors']) for r in rows] == [True, False, True]
    checked = send(admin, event, content, group=hers).data
    assert [bool(r['errors']) for r in checked['rows']] == [False, False, True] and checked['refusal'] == []
    assert send(admin, event, content, group=hers, save='1').status_code == 200
    assert {h.name: str(h.group_id) for h in HouseholdModel.objects.all()} == {'Ama': hers, 'Kofi': his}
    # Too many for the group: told before saving, and nothing is added
    long = excel(['Nom', 'Places'], ['Efua', 4], ['Koffi', 4])
    assert send(admin, event, long, group=hers).data['refusal'] == ['Famille de la mariée : 10 places pour un quota de 8.']
    assert send(admin, event, long, group=hers, save='1').status_code == 400
    assert HouseholdModel.objects.count() == 2


def test_the_file_to_fill_in_names_the_groups(admin, event, sides):  # noqa: F811
    book = load_workbook(io.BytesIO(admin.get(f'{ADMIN}{event.pk}/guests/file/').content))
    assert book.worksheets[0].cell(1, 9).value == 'Groupe'
    assert 'Famille du marié' in str([[c.value for c in row] for row in book.worksheets[1]])


def test_the_host_follows_the_groups(admin, event, sides):  # noqa: F811
    invite(admin, event, 'Famille Mensah', 5, group=sides[1])
    link = admin.post(f'{ADMIN}{event.pk}/host/').data['host_link']
    shown = APIClient().get(f'/api/v1/billetterie/host/{link}/').data
    assert [(g['quota'], g['given']) for g in shown['groups']] == [(8, 0), (6, 5)]


def test_the_groups_are_erased_with_the_list(admin, event, sides):  # noqa: F811
    invite(admin, event, 'Famille Mensah', 5, group=sides[1])
    event.moments.update(starts_at=timezone.now() - timedelta(days=32), ends_at=timezone.now() - timedelta(days=31))
    api.passe()
    assert not GroupModel.objects.exists()
