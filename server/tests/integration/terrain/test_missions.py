"""Field agent space: shared queue (take, release, decide) and rights shared between agents and admins.

An administrator does everything an agent does (and can release or decide on another one's mission); an agent
never does what an administrator does.
"""
import json

import pytest

from apps.terrain.models import MissionModel
from apps.verifications.models import PieceIdentiteModel

TABLEAU = '/api/v1/agent/tableau/'
MISSIONS = '/api/v1/agent/missions/'
VISITES = '/api/v1/verifications/visites/'
IDENTITES = '/api/v1/verifications/identites/'
TOUT_CONFORME = {'identite': True, 'adresse': True, 'photos': True, 'equipements': True}


@pytest.fixture
def agents(make_user):
    return make_user(role='agent', first_name='Kofi', last_name='Mensah'), make_user(role='agent', first_name='Afi')


@pytest.fixture
def admin(make_user):
    return make_user(role='admin')


@pytest.fixture
def annonce(make_user, make_hebergement):
    """Listing ready for a visit: host identity verified."""
    hote = make_user(role='hote', phone='+22890000001')
    PieceIdentiteModel.objects.create(hote_id=hote.pk, type_piece='cni', statut='verifiee')
    return make_hebergement(host=hote, name='Villa des cocotiers', statut_verification='en_attente', city='Lomé')


@pytest.fixture
def piece(make_user):
    hote = make_user(role='hote', phone='+22890000002', first_name='Ama', last_name='Koffi')
    return PieceIdentiteModel.objects.create(hote_id=hote.pk, type_piece='passeport', statut='soumise')


def _url(type_mission, cible, action=''):
    return f'{MISSIONS}{type_mission}/{cible}/{action + "/" if action else ""}'


def _cibles(client, vue):
    return [(r['type'], r['cible']) for r in client.get(MISSIONS, {'vue': vue}).data['results']]


def _valider(client, annonce):
    return client.post(f'{VISITES}{annonce.id}/decision/',
                       {'decision': 'validee', 'controles': json.dumps(TOUT_CONFORME), 'commentaire': ''}, format='multipart')


class TestDroits:
    @pytest.mark.parametrize('role', ['voyageur', 'hote'])
    def test_agent_space_is_for_agents_and_admins_only(self, client_for, make_user, api_client, role):
        assert client_for(make_user(role=role)).get(TABLEAU).status_code == 403
        assert client_for(make_user(role=role)).get(MISSIONS).status_code == 403
        assert api_client.get(TABLEAU).status_code == 401

    def test_admin_does_everything_an_agent_does(self, client_for, admin, annonce):
        client = client_for(admin)
        assert client.get(TABLEAU).status_code == 200
        assert client.post(_url('logement', annonce.id, 'prendre')).status_code == 200
        assert _valider(client, annonce).status_code == 201

    @pytest.mark.parametrize('url', ['/api/v1/admin/hebergements/', '/api/v1/admin/users/'])
    def test_agent_never_reaches_the_back_office(self, client_for, agents, url):
        assert client_for(agents[0]).get(url).status_code == 403


class TestFileCommune:
    def test_a_mission_taken_by_an_agent_leaves_the_shared_queue(self, client_for, agents, annonce, piece):
        kofi, afi = (client_for(a) for a in agents)
        assert set(_cibles(afi, 'a_faire')) == {('logement', str(annonce.id)), ('piece', str(piece.hote_id))}

        reponse = kofi.post(_url('logement', annonce.id, 'prendre'))
        assert reponse.status_code == 200 and reponse.data['moi'] is True

        assert _cibles(afi, 'a_faire') == [('piece', str(piece.hote_id))]
        assert _cibles(afi, 'equipe') == [('logement', str(annonce.id))]
        assert _cibles(kofi, 'miennes') == [('logement', str(annonce.id))]
        # Taking one's own mission twice changes nothing
        assert kofi.post(_url('logement', annonce.id, 'prendre')).status_code == 200
        assert MissionModel.objects.filter(statut='en_cours').count() == 1

    def test_only_the_agent_who_took_it_can_decide(self, client_for, agents, annonce):
        kofi, afi = (client_for(a) for a in agents)
        kofi.post(_url('logement', annonce.id, 'prendre'))

        refus = afi.post(_url('logement', annonce.id, 'prendre'))
        assert refus.status_code == 409 and 'Kofi Mensah' in refus.data['detail']
        assert _valider(afi, annonce).status_code == 409
        annonce.refresh_from_db()
        assert annonce.statut_verification == 'en_attente'

        assert _valider(kofi, annonce).status_code == 201
        mission = MissionModel.objects.get()
        assert (mission.statut, mission.decision, mission.agent_id) == ('terminee', 'validee', agents[0].id)
        assert _cibles(kofi, 'historique') == [('logement', str(annonce.id))]
        assert _cibles(afi, 'historique') == []

    def test_an_agent_releases_only_his_missions_and_an_admin_any(self, client_for, agents, admin, annonce):
        kofi, afi = (client_for(a) for a in agents)
        kofi.post(_url('logement', annonce.id, 'prendre'))

        assert afi.post(_url('logement', annonce.id, 'liberer')).status_code == 403
        assert client_for(admin).post(_url('logement', annonce.id, 'liberer')).status_code == 200
        assert _cibles(afi, 'a_faire') == [('logement', str(annonce.id))]

        afi.post(_url('logement', annonce.id, 'prendre'))
        assert afi.post(_url('logement', annonce.id, 'liberer')).status_code == 200
        assert list(MissionModel.objects.values_list('statut', flat=True)) == ['liberee', 'liberee']

    def test_an_admin_can_decide_on_an_agent_mission(self, client_for, agents, admin, annonce):
        client_for(agents[0]).post(_url('logement', annonce.id, 'prendre'))
        assert _valider(client_for(admin), annonce).status_code == 201
        assert MissionModel.objects.get().agent_id == admin.id

    def test_deciding_without_taking_the_mission_still_fills_the_history(self, client_for, agents, piece):
        kofi = client_for(agents[0])
        assert kofi.post(f'{IDENTITES}{piece.hote_id}/decision/', {'decision': 'verifiee'}).status_code == 200
        mission = MissionModel.objects.get()
        assert (mission.type, mission.titre, mission.decision, mission.statut) == ('piece', 'Ama Koffi', 'validee', 'terminee')
        assert _cibles(kofi, 'historique') == [('piece', str(piece.hote_id))]

    def test_an_admin_sees_everyone_history(self, client_for, agents, admin, piece):
        client_for(agents[0]).post(f'{IDENTITES}{piece.hote_id}/decision/', {'decision': 'verifiee'})
        assert _cibles(client_for(admin), 'historique') == [('piece', str(piece.hote_id))]
        assert client_for(admin).get(MISSIONS, {'vue': 'historique', 'agent': 'moi'}).data['count'] == 0


class TestFiche:
    def test_the_card_says_what_i_can_do(self, client_for, agents, admin, annonce):
        kofi, afi = (client_for(a) for a in agents)
        libre = afi.get(_url('logement', annonce.id)).data
        assert libre['droits'] == {'prendre': True, 'liberer': False, 'confier': False, 'attendre': False, 'decider': True}
        assert libre['titre'] == 'Villa des cocotiers' and set(libre['controles']) == set(TOUT_CONFORME)

        kofi.post(_url('logement', annonce.id, 'prendre'))
        assert afi.get(_url('logement', annonce.id)).data['droits'] == {
            'prendre': False, 'liberer': False, 'confier': False, 'attendre': False, 'decider': False}
        assert kofi.get(_url('logement', annonce.id)).data['droits'] == {
            'prendre': False, 'liberer': True, 'confier': True, 'attendre': True, 'decider': True}
        assert client_for(admin).get(_url('logement', annonce.id)).data['droits'] == {
            'prendre': False, 'liberer': True, 'confier': True, 'attendre': True, 'decider': True}

    def test_unknown_or_finished_missions(self, client_for, agents, make_hebergement):
        kofi = client_for(agents[0])
        assert kofi.get(_url('vehicule', '1')).status_code == 404
        assert kofi.get(_url('logement', 'pas-un-uuid')).status_code == 404
        publiee = make_hebergement()  # already verified: nothing left to do
        assert kofi.get(_url('logement', publiee.id)).status_code == 404
        assert kofi.post(_url('logement', publiee.id, 'prendre')).status_code == 404


def test_dashboard_counts_free_mine_and_team(client_for, agents, annonce, piece):
    kofi, afi = (client_for(a) for a in agents)
    kofi.post(_url('logement', annonce.id, 'prendre'))
    par_type = {t['type']: t for t in afi.get(TABLEAU).data['types']}
    assert (par_type['logement']['libres'], par_type['logement']['miennes'], par_type['logement']['equipe']) == (0, 0, 1)
    assert (par_type['piece']['libres'], par_type['piece']['miennes'], par_type['piece']['equipe']) == (1, 0, 0)
    assert {t['type']: t['miennes'] for t in kofi.get(TABLEAU).data['types']}['logement'] == 1


def test_each_mission_has_a_deadline_and_overdue_ones_come_first(client_for, agents, annonce, piece):
    """Deadline = request + the type's delay (identity document 24 h, visit 72 h); overdue ones on top."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.hebergements.models import HebergementModel

    kofi = client_for(agents[0])
    # The visit request is 4 days old (past its 72 h), the document was sent 2 hours ago (22 h left)
    HebergementModel.objects.filter(pk=annonce.pk).update(created_at=timezone.now() - timedelta(days=4))
    PieceIdentiteModel.objects.filter(pk=piece.pk).update(soumise_le=timezone.now() - timedelta(hours=2))

    resultats = kofi.get(MISSIONS, {'vue': 'a_faire'}).data['results']

    assert [(r['type'], r['en_retard']) for r in resultats] == [('logement', True), ('piece', False)]
    piece_json = resultats[1]
    assert abs(piece_json['echeance'] - (piece_json['date'] + timedelta(hours=24))) < timedelta(seconds=1)
    par_type = {t['type']: t for t in kofi.get(TABLEAU).data['types']}
    assert (par_type['logement']['en_retard'], par_type['logement']['delai_heures']) == (1, 72)
    assert (par_type['piece']['en_retard'], par_type['piece']['delai_heures']) == (0, 24)

    # Once taken, an overdue mission counts in « mine » and leaves the shared queue's count
    kofi.post(_url('logement', annonce.id, 'prendre'))
    logement = {t['type']: t for t in kofi.get(TABLEAU).data['types']}['logement']
    assert (logement['en_retard'], logement['miennes_en_retard']) == (0, 1)


def test_the_team_changes_a_deadline_in_the_parameters(client_for, agents, piece):
    from datetime import timedelta

    from django.utils import timezone

    from apps.finance import api as finance

    PieceIdentiteModel.objects.filter(pk=piece.pk).update(soumise_le=timezone.now() - timedelta(hours=2))
    finance.modifier_parametre('terrain_delai_piece_heures', 1, motif='Contrôle plus rapide', par_id=None)

    resultats = client_for(agents[0]).get(MISSIONS, {'vue': 'a_faire'}).data['results']

    assert resultats[0]['en_retard'] is True


class TestRendreEtConfier:
    """Point 4 of the agent space: release with a reason, hand over to a colleague, an administrator gives a mission."""

    def test_the_reason_of_a_release_is_shown_to_the_next_agent(self, client_for, agents, piece):
        kofi, afi = (client_for(a) for a in agents)
        kofi.post(_url('piece', piece.hote_id, 'prendre'))
        reponse = kofi.post(_url('piece', piece.hote_id, 'liberer'), {'motif': '  Hôte injoignable   depuis lundi '},
                            format='json')
        assert reponse.status_code == 200
        assert afi.get(_url('piece', piece.hote_id)).data['dernier_motif_liberation'] == 'Hôte injoignable depuis lundi'

    def test_an_agent_hands_their_mission_over_to_a_colleague(self, client_for, agents, piece, mailoutbox,
                                                              django_capture_on_commit_callbacks):
        kofi, afi = (client_for(a) for a in agents)
        kofi.post(_url('piece', piece.hote_id, 'prendre'))
        equipe = kofi.get('/api/v1/agent/equipe/').data['results']
        assert {p['id'] for p in equipe} >= {str(agents[0].pk), str(agents[1].pk)}

        with django_capture_on_commit_callbacks(execute=True):
            reponse = kofi.post(_url('piece', piece.hote_id, 'confier'), {'agent': str(agents[1].pk)}, format='json')

        assert reponse.status_code == 200 and reponse.data['agent']['id'] == str(agents[1].pk)
        assert _cibles(afi, 'miennes') == [('piece', str(piece.hote_id))]
        assert mailoutbox[-1].to == [agents[1].email] and 'Mission confiée' in mailoutbox[-1].subject
        fiche = afi.get(_url('piece', piece.hote_id)).data
        assert fiche['mission']['confiee_par']['id'] == str(agents[0].pk) and fiche['droits']['decider']
        # Kofi no longer has it: he cannot hand it over again
        assert kofi.post(_url('piece', piece.hote_id, 'confier'), {'agent': str(agents[0].pk)},
                         format='json').status_code == 403

    def test_only_an_admin_gives_a_free_mission_and_only_to_an_agent(self, client_for, agents, admin, piece, make_user):
        kofi = client_for(agents[0])
        url = _url('piece', piece.hote_id, 'confier')
        assert kofi.post(url, {'agent': str(agents[1].pk)}, format='json').status_code == 403
        assert client_for(admin).post(url, {'agent': str(make_user(role='hote').pk)}, format='json').status_code == 400
        assert client_for(admin).post(url, {'agent': 'n-importe'}, format='json').status_code == 400

        reponse = client_for(admin).post(url, {'agent': str(agents[0].pk)}, format='json')

        assert reponse.status_code == 200 and _cibles(kofi, 'miennes') == [('piece', str(piece.hote_id))]
        assert client_for(admin).post(url, {'agent': str(agents[0].pk)}, format='json').status_code == 400


class TestNotesEtAttente:
    """Point 5 of the agent space: notes kept on the check, and waiting for the partner until a follow-up day."""

    def test_notes_stay_on_the_check_for_the_next_agent(self, client_for, agents, piece):
        kofi, afi = (client_for(a) for a in agents)
        url = _url('piece', piece.hote_id, 'notes')
        assert kofi.post(url, {'texte': ' '}, format='json').status_code == 400
        reponse = kofi.post(url, {'texte': 'Appeler après 18 h, elle travaille.'}, format='json')
        assert reponse.status_code == 201 and reponse.data['results'][0]['auteur']['id'] == str(agents[0].pk)
        [note] = afi.get(_url('piece', piece.hote_id)).data['notes']
        assert note['texte'] == 'Appeler après 18 h, elle travaille.'

    def test_a_mission_waiting_for_the_partner_is_not_overdue_until_the_follow_up_day(self, client_for, agents, piece):
        from datetime import timedelta

        from django.utils import timezone

        kofi, afi = (client_for(a) for a in agents)
        PieceIdentiteModel.objects.filter(pk=piece.pk).update(soumise_le=timezone.now() - timedelta(days=3))
        url = _url('piece', piece.hote_id, 'attente')
        demain = str(timezone.localdate() + timedelta(days=1))
        assert kofi.post(url, {'motif': 'Pièce renvoyée', 'relance_le': demain}, format='json').status_code == 404

        kofi.post(_url('piece', piece.hote_id, 'prendre'))
        assert afi.post(url, {'motif': 'Pièce renvoyée', 'relance_le': demain}, format='json').status_code == 403
        assert kofi.post(url, {'motif': 'Pièce renvoyée', 'relance_le': str(timezone.localdate())},
                         format='json').status_code == 400
        assert kofi.post(url, {'motif': 'Pièce renvoyée',
                               'relance_le': str(timezone.localdate() + timedelta(days=20))}, format='json').status_code == 400
        reponse = kofi.post(url, {'motif': "L'hôte renvoie une pièce lisible", 'relance_le': demain}, format='json')
        assert reponse.status_code == 200 and reponse.data['attente']['a_relancer'] is False

        [ligne] = kofi.get(MISSIONS, {'vue': 'miennes'}).data['results']
        assert ligne['en_retard'] is False and ligne['mission']['attente']['motif'] == "L'hôte renvoie une pièce lisible"
        piece_tableau = {t['type']: t for t in kofi.get(TABLEAU).data['types']}['piece']
        assert (piece_tableau['miennes_en_retard'], piece_tableau['miennes_a_relancer']) == (0, 0)

        # The follow-up day has come: to follow up, and overdue again
        from apps.terrain.models import MissionModel
        MissionModel.objects.filter(statut='en_cours').update(relance_le=timezone.localdate())
        [ligne] = kofi.get(MISSIONS, {'vue': 'miennes'}).data['results']
        assert ligne['en_retard'] is True and ligne['mission']['attente']['a_relancer'] is True
        assert {t['type']: t for t in kofi.get(TABLEAU).data['types']}['piece']['miennes_a_relancer'] == 1

        assert kofi.delete(url).status_code == 200
        assert kofi.get(_url('piece', piece.hote_id)).data['mission']['attente'] is None


class TestRappelDuMatin:
    """Point 6 of the agent space: from 7 a.m., one email a day to each agent with missions that need them."""

    def _a(self, heure):
        from datetime import datetime, timezone as tz

        from django.utils import timezone

        jour = timezone.localdate()
        return datetime(jour.year, jour.month, jour.day, heure, 0, tzinfo=tz.utc)

    def test_overdue_idle_and_follow_up_missions_are_sent_once_a_day(self, client_for, agents, annonce, piece,
                                                                     monkeypatch, mailoutbox):
        from datetime import timedelta

        from django.utils import timezone

        from apps.terrain import rappels
        from apps.terrain.models import MissionModel

        kofi = client_for(agents[0])
        kofi.post(_url('logement', annonce.id, 'prendre'))
        kofi.post(_url('piece', piece.hote_id, 'prendre'))
        # The visit was taken 3 days ago and has not moved since; the document is waiting, to follow up today
        MissionModel.objects.filter(type='logement').update(prise_le=self._a(8) - timedelta(days=3))
        MissionModel.objects.filter(type='piece').update(attente_motif='Pièce lisible', relance_le=timezone.localdate())

        six, huit = self._a(6), self._a(8)
        monkeypatch.setattr(rappels.timezone, 'now', lambda: six)
        assert rappels.rappel_du_matin() is None and not mailoutbox  # before 7 a.m.

        monkeypatch.setattr(rappels.timezone, 'now', lambda: huit)
        assert rappels.rappel_du_matin() == {'rappels_agents': 1}
        [email] = mailoutbox
        assert email.to == [agents[0].email] and '2 missions' in email.subject
        assert email.body.index('À relancer : Pièce lisible') < email.body.index('Sans nouvelle depuis 3 jours')

        assert rappels.rappel_du_matin() is None and len(mailoutbox) == 1  # once a day

    def test_nothing_is_sent_when_nothing_needs_the_agent(self, client_for, agents, piece, monkeypatch, mailoutbox):
        from apps.terrain import rappels

        client_for(agents[0]).post(_url('piece', piece.hote_id, 'prendre'))
        client_for(agents[0]).post(_url('piece', piece.hote_id, 'notes'), {'texte': 'Appelée ce matin'}, format='json')
        huit = self._a(8)
        monkeypatch.setattr(rappels.timezone, 'now', lambda: huit)
        assert rappels.rappel_du_matin() is None and not mailoutbox
