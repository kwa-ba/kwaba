"""The team: invitation by email, roles, taking a member out (ADR-051)."""
from datetime import timedelta

from django.core import mail
from django.utils import timezone

from apps.etablissements.models import MembreModel
from shared.activity.models import ActivityEntryModel

from .conftest import BASE, url


def _inviter(client, etablissement, email, role, capture):
    with capture(execute=True):
        return client.post(url(etablissement['id'], 'membres/'), {'email': email, 'role': role}, format='json')


def test_the_holder_invites_by_email(client_for, titulaire, etablissement, lien_invitation,
                                     django_capture_on_commit_callbacks):
    reponse = _inviter(client_for(titulaire), etablissement, 'Ama@Test.Kwaba', 'reception',
                       django_capture_on_commit_callbacks)

    assert reponse.status_code == 201
    assert reponse.data['statut'] == 'invite'
    assert reponse.data['email'] == 'ama@test.kwaba'
    message = mail.outbox[-1]
    assert message.to == ['ama@test.kwaba']
    assert 'Hôtel du Lac' in message.subject
    assert 'Réception' in message.body
    assert lien_invitation('ama@test.kwaba')
    equipe = client_for(titulaire).get(url(etablissement['id'], 'membres/')).data
    assert [(m['email'], m['statut']) for m in equipe['results']] == [('ama@test.kwaba', 'invite')]
    assert ActivityEntryModel.objects.filter(action='etablissement_membre_invite').count() == 1


def test_the_email_follows_the_language_of_the_invited_account(client_for, titulaire, etablissement, make_user,
                                                               django_capture_on_commit_callbacks):
    make_user(email='kofi@test.kwaba', language='en')

    _inviter(client_for(titulaire), etablissement, 'kofi@test.kwaba', 'gerant', django_capture_on_commit_callbacks)

    message = mail.outbox[-1]
    assert message.subject.startswith('Invitation to join the team')
    assert 'Manager' in message.body
    assert '/en/pro/invitation/' in message.body


def test_accepting_gives_the_role(client_for, make_user, titulaire, etablissement, lien_invitation,
                                  django_capture_on_commit_callbacks):
    compte = make_user(email='ama@test.kwaba')
    _inviter(client_for(titulaire), etablissement, compte.email, 'reception', django_capture_on_commit_callbacks)
    jeton = lien_invitation(compte.email)
    client = client_for(compte)

    assert client.get(f'{BASE}invitations/{jeton}/').data == {
        'etablissement': 'Hôtel du Lac', 'role': 'reception', 'email': 'ama@test.kwaba', 'meme_email': True}
    accepte = client.post(f'{BASE}invitations/{jeton}/')

    assert accepte.status_code == 200
    assert client.get(BASE).data['results'] == [{'id': etablissement['id'], 'nom': 'Hôtel du Lac',
                                                 'role': 'reception'}]
    assert client.get(url(etablissement['id'])).data['role'] == 'reception'
    # The link works once
    assert client.post(f'{BASE}invitations/{jeton}/').status_code == 404


def test_another_account_cannot_accept(client_for, make_user, titulaire, etablissement, lien_invitation,
                                       django_capture_on_commit_callbacks):
    _inviter(client_for(titulaire), etablissement, 'ama@test.kwaba', 'gerant', django_capture_on_commit_callbacks)
    autre = client_for(make_user(email='intrus@test.kwaba'))
    jeton = lien_invitation('ama@test.kwaba')

    refus = autre.post(f'{BASE}invitations/{jeton}/')

    assert refus.status_code == 403
    assert refus.data['code'] == 'invitation_other_email'
    assert autre.get(f'{BASE}invitations/{jeton}/').data['meme_email'] is False


def test_an_unverified_account_cannot_accept(client_for, make_user, titulaire, etablissement, lien_invitation,
                                             django_capture_on_commit_callbacks):
    compte = make_user(email='ama@test.kwaba', is_verified=False)
    _inviter(client_for(titulaire), etablissement, compte.email, 'gerant', django_capture_on_commit_callbacks)

    assert client_for(compte).post(f'{BASE}invitations/{lien_invitation(compte.email)}/').status_code == 403


def test_an_old_invitation_expires_and_can_be_sent_again(client_for, make_user, titulaire, etablissement,
                                                         lien_invitation, django_capture_on_commit_callbacks):
    compte = make_user(email='ama@test.kwaba')
    invite = _inviter(client_for(titulaire), etablissement, compte.email, 'gerant', django_capture_on_commit_callbacks)
    ancien = lien_invitation(compte.email)
    MembreModel.objects.filter(pk=invite.data['id']).update(invite_le=timezone.now() - timedelta(days=15))

    assert client_for(compte).post(f'{BASE}invitations/{ancien}/').status_code == 404
    equipe = client_for(titulaire).get(url(etablissement['id'], 'membres/')).data['results']
    assert equipe[0]['invitation_expiree'] is True

    with django_capture_on_commit_callbacks(execute=True):
        renvoi = client_for(titulaire).post(url(etablissement['id'], f"membres/{invite.data['id']}/renvoi/"))
    assert renvoi.status_code == 204
    nouveau = lien_invitation(compte.email)
    assert nouveau != ancien
    assert client_for(compte).post(f'{BASE}invitations/{nouveau}/').status_code == 200


def test_refused_invitations(client_for, titulaire, etablissement, django_capture_on_commit_callbacks):
    client = client_for(titulaire)

    assert _inviter(client, etablissement, titulaire.email, 'gerant',
                    django_capture_on_commit_callbacks).data['code'] == 'holder_not_member'
    assert _inviter(client, etablissement, 'ama@test.kwaba', 'directeur',
                    django_capture_on_commit_callbacks).data['code'] == 'unknown_role'
    assert _inviter(client, etablissement, 'pas-une-adresse', 'gerant',
                    django_capture_on_commit_callbacks).status_code == 400
    assert _inviter(client, etablissement, 'ama@test.kwaba', 'gerant',
                    django_capture_on_commit_callbacks).status_code == 201
    assert _inviter(client, etablissement, 'AMA@test.kwaba', 'reception',
                    django_capture_on_commit_callbacks).status_code == 409


def test_what_each_role_may_do_with_the_team(client_for, etablissement, membre):
    gerant, reception, comptable = membre('gerant'), membre('reception'), membre('comptabilite')
    equipe = url(etablissement['id'], 'membres/')

    assert client_for(gerant).get(equipe).status_code == 200
    assert client_for(gerant).post(equipe, {'email': 'x@test.kwaba', 'role': 'reception'},
                                   format='json').status_code == 403
    assert client_for(reception).get(equipe).status_code == 403
    assert client_for(comptable).get(equipe).status_code == 403


def test_the_holder_changes_a_role(client_for, titulaire, etablissement, membre):
    compte = membre('reception')
    membre_id = MembreModel.objects.get(compte_id=compte.pk).id

    reponse = client_for(titulaire).patch(url(etablissement['id'], f'membres/{membre_id}/'), {'role': 'gerant'},
                                          format='json')

    assert reponse.status_code == 200
    assert client_for(compte).get(url(etablissement['id'])).data['role'] == 'gerant'
    entree = ActivityEntryModel.objects.get(action='etablissement_membre_role')
    assert (entree.details['avant'], entree.details['apres']) == ('reception', 'gerant')


def test_a_member_taken_out_loses_access_at_once(client_for, titulaire, etablissement, membre):
    compte = membre('gerant')
    membre_id = MembreModel.objects.get(compte_id=compte.pk).id
    client = client_for(compte)
    assert client.get(url(etablissement['id'], 'tableau/')).status_code == 200

    assert client_for(titulaire).delete(url(etablissement['id'], f'membres/{membre_id}/')).status_code == 204

    assert client.get(url(etablissement['id'], 'tableau/')).status_code == 404
    assert client.get(BASE).data['results'] == []
    assert client_for(titulaire).get(url(etablissement['id'], 'membres/')).data['results'] == []
    assert MembreModel.objects.filter(pk=membre_id, retire_le__isnull=False).exists()
    assert ActivityEntryModel.objects.filter(action='etablissement_membre_retire').count() == 1


def test_a_deleted_account_leaves_the_team(etablissement, membre, delete_account):
    compte = membre('reception')

    assert delete_account(compte).status_code == 204

    assert not MembreModel.objects.filter(email=compte.email).exists()
