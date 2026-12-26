"""ADR-072: the poster of an event."""
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.billetterie.models import EventModel

ADMIN = '/api/v1/admin/billetterie/events/'


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


@pytest.fixture
def event(db):
    return EventModel.objects.create(kind='public', title='Soirée', status='published')


def picture(size=800, name='affiche.png'):
    content = BytesIO()
    Image.new('RGB', (size, size), '#c8552b').save(content, 'PNG')
    return SimpleUploadedFile(name, content.getvalue(), content_type='image/png')


def send(admin, event, image, commit):
    with commit(execute=True):
        return admin.put(f'{ADMIN}{event.pk}/poster/', {'image': image}, format='multipart')


def test_the_poster_is_shown_replaced_then_taken_out(admin, event, tmp_path, django_capture_on_commit_callbacks):
    first = send(admin, event, picture(), django_capture_on_commit_callbacks).data['poster']
    assert first.startswith('http') and first.endswith('.jpg')
    assert APIClient().get(f'/api/v1/billetterie/events/{event.pk}/').data['poster'] == first

    second = send(admin, event, picture(), django_capture_on_commit_callbacks).data['poster']
    assert second != first
    assert len(list(tmp_path.rglob('*.jpg'))) == 1

    with django_capture_on_commit_callbacks(execute=True):
        assert admin.delete(f'{ADMIN}{event.pk}/poster/').data['poster'] is None
    assert not list(tmp_path.rglob('*.jpg'))


def test_a_file_that_is_not_a_picture_is_refused(admin, event, django_capture_on_commit_callbacks):
    fake = SimpleUploadedFile('affiche.png', b'<script>', content_type='image/png')
    for wrong in (fake, picture(size=200)):
        response = send(admin, event, wrong, django_capture_on_commit_callbacks)
        assert response.status_code == 400 and 'image' in response.data
    assert admin.put(f'{ADMIN}{event.pk}/poster/', {}, format='multipart').status_code == 400
    assert not EventModel.objects.get().poster


def test_only_the_team_changes_a_poster(client_for, make_user, event):
    assert client_for(make_user(role='voyageur')).delete(f'{ADMIN}{event.pk}/poster/').status_code == 403
