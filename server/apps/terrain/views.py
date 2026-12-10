from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.activity import api as activity
from shared.securite.permissions import agent_space_access
from apps.users import api as users

from . import services
from .models import MissionModel
from .types import TYPES, a_faire, cle, delai_heures, urgence

VUES = ('a_faire', 'miennes', 'equipe')
LIMITE = 200


class EstAgent(IsAuthenticated):
    """Field agents and administrators: role read from the database at every request."""
    message = "Réservé aux agents de terrain."

    def has_permission(self, request, view):
        if not (super().has_permission(request, view) and request.user.role in services.ROLES_AGENTS):
            return False
        return agent_space_access(request)


def _personne(utilisateur) -> dict | None:
    if utilisateur is None:
        return None
    return {'id': str(utilisateur.pk), 'nom': services.nom(utilisateur)}


def _mission_json(mission: MissionModel | None, moi, agents: dict | None = None) -> dict | None:
    if mission is None:
        return None
    agent = agents.get(mission.agent_id) if agents is not None else users.compte(mission.agent_id)
    return {
        'id': str(mission.id), 'statut': mission.statut, 'decision': mission.decision, 'agent': _personne(agent),
        'moi': mission.agent_id == moi.pk, 'prise_le': mission.prise_le, 'terminee_le': mission.terminee_le,
    }


def _en_cours_par_type(codes) -> dict[str, dict[str, MissionModel]]:
    missions = MissionModel.objects.filter(type__in=codes, statut='en_cours')
    par_type: dict[str, dict[str, MissionModel]] = {code: {} for code in codes}
    for m in missions:
        par_type[m.type][m.cible] = m
    return par_type


def _codes(request) -> list[str]:
    demande = request.query_params.get('type', '')
    return [demande] if demande in TYPES else list(TYPES)


class TableauView(APIView):
    """GET: home of the agent space. Per type: free missions, mine, those of the other agents, and how many of
    them are past their deadline (`en_retard`: free ones, `miennes_en_retard`: mine)."""
    permission_classes = [EstAgent]

    def get(self, request):
        codes = list(TYPES)
        en_cours = _en_cours_par_type(codes)
        maintenant = timezone.now()
        types = []
        for code in codes:
            tm = TYPES[code]
            heures = delai_heures(tm)
            retard = {cle(tm, objet): urgence(tm.resume(objet).get('date'), heures, maintenant)['en_retard']
                      for objet in tm.a_faire()}
            prises = {cible: m for cible, m in en_cours[code].items() if cible in retard}
            miennes = [cible for cible, m in prises.items() if m.agent_id == request.user.pk]
            types.append({'type': code, 'libelle': tm.libelle, 'libres': len(retard) - len(prises),
                          'miennes': len(miennes), 'equipe': len(prises) - len(miennes), 'delai_heures': heures,
                          'en_retard': sum(1 for cible, tard in retard.items() if tard and cible not in prises),
                          'miennes_en_retard': sum(1 for cible in miennes if retard[cible])})
        debut_mois = timezone.localdate().replace(day=1)
        faites = MissionModel.objects.filter(agent_id=request.user.pk, statut='terminee', terminee_le__date__gte=debut_mois)
        return Response({
            'types': types,
            'faites_ce_mois': faites.count(),
            'admin': services.est_admin(request.user),
        })


class MissionsView(APIView):
    """GET ?vue=a_faire|miennes|equipe|historique&type=&q=: the shared queue, my missions, the team's, or
    the history (mine; everybody's for an administrator). Most urgent first (nearest deadline, overdue ones on
    top), except for the history, newest first. Each mission carries its `echeance` and whether it is `en_retard`."""
    permission_classes = [EstAgent]

    def get(self, request):
        vue = request.query_params.get('vue', 'a_faire')
        q = request.query_params.get('q', '').strip().lower()
        if vue == 'historique':
            return Response(self._historique(request, q))
        if vue not in VUES:
            return Response({'vue': ['Vue inconnue.']}, status=status.HTTP_400_BAD_REQUEST)

        codes = _codes(request)
        en_cours = _en_cours_par_type(codes)
        agents = users.comptes(m.agent_id for par_cible in en_cours.values() for m in par_cible.values())
        resultats = []
        maintenant = timezone.now()
        for code in codes:
            tm = TYPES[code]
            heures = delai_heures(tm)
            for objet in tm.a_faire()[:LIMITE]:
                cible = cle(tm, objet)
                mission = en_cours[code].get(cible)
                if vue == 'a_faire' and mission:
                    continue
                if vue == 'miennes' and (not mission or mission.agent_id != request.user.pk):
                    continue
                if vue == 'equipe' and (not mission or mission.agent_id == request.user.pk):
                    continue
                resume = tm.resume(objet)
                if q and q not in f"{resume['titre']} {resume.get('ville', '')} {resume.get('adresse', '')}".lower():
                    continue
                resultats.append({'type': code, 'type_libelle': tm.libelle, 'cible': cible, **resume,
                                  **urgence(resume.get('date'), heures, maintenant),
                                  'mission': _mission_json(mission, request.user, agents)})
        resultats.sort(key=lambda r: (r['echeance'] is None, r['echeance'] or r['date']))
        return Response({'results': resultats, 'count': len(resultats)})

    def _historique(self, request, q: str) -> dict:
        qs = MissionModel.objects.filter(statut='terminee').order_by('-terminee_le')
        if not services.est_admin(request.user) or request.query_params.get('agent') == 'moi':
            qs = qs.filter(agent_id=request.user.pk)
        codes = _codes(request)
        qs = qs.filter(type__in=codes)
        if q:
            qs = qs.filter(titre__icontains=q) | qs.filter(ville__icontains=q)
        missions = list(qs[:LIMITE])
        agents = users.comptes(m.agent_id for m in missions)
        resultats = [{
            'type': m.type, 'type_libelle': TYPES[m.type].libelle if m.type in TYPES else m.get_type_display(),
            'cible': m.cible, 'titre': m.titre, 'sous_titre': m.sous_titre, 'ville': m.ville,
            'date': m.terminee_le, 'mission': _mission_json(m, request.user, agents),
        } for m in missions]
        return {'results': resultats, 'count': len(resultats)}


class MissionView(APIView):
    """GET: page of a mission to do (what is needed for the check) and what I can do on it."""
    permission_classes = [EstAgent]

    def get(self, request, type_mission, cible):
        try:
            tm = services.type_mission(type_mission)
        except services.MissionErreur as exc:
            return Response({'detail': str(exc)}, status=exc.code)
        objet = a_faire(tm, cible)
        if objet is None:
            return Response({'detail': "Cette mission n'est plus à faire (déjà traitée ou retirée)."},
                            status=status.HTTP_404_NOT_FOUND)
        mission = services.en_cours(type_mission, cible)
        moi, admin = request.user, services.est_admin(request.user)
        a_moi = bool(mission and mission.agent_id == moi.pk)
        return Response({
            'type': type_mission, 'type_libelle': tm.libelle, 'cible': cible, **tm.resume(objet), **tm.detail(objet),
            'mission': _mission_json(mission, moi),
            'droits': {
                'prendre': mission is None,
                'liberer': bool(mission) and (a_moi or admin),
                # Free or mine; an administrator can always decide
                'decider': mission is None or a_moi or admin,
            },
        })


class _ActionMission(APIView):
    permission_classes = [EstAgent]
    action = ''

    def post(self, request, type_mission, cible):
        try:
            mission = getattr(services, self.action)(type_mission, cible, request.user)
        except services.MissionErreur as exc:
            return Response({'detail': str(exc)}, status=exc.code)
        activity.record(f'mission_{"prise" if self.action == "prendre" else "relachee"}', request, actor=request.user,
                        target=activity.Target('account' if type_mission == 'piece' else 'listing', str(cible),
                                               mission.titre),
                        type=type_mission, cible=str(cible), agent=str(mission.agent_id or ''))
        return Response(_mission_json(mission, request.user))


class PrendreView(_ActionMission):
    """POST: "I'll handle it" (409 if another agent already took it)."""
    action = 'prendre'


class LibererView(_ActionMission):
    """POST: release the mission, which goes back to the shared queue (mine; any of them for an admin)."""
    action = 'liberer'
