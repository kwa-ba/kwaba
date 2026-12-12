"""Shared queue of the field agents.

An agent takes a mission ("I'll handle it"): it disappears from the others' queue, and they alone can decide.
They can release it if they cannot handle it. An administrator does everything an agent does, and in addition
can release another agent's mission or decide in their place; the reverse does not exist (the back-office stays
reserved for administrators).
"""
import logging

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.users import api as users

from .models import MissionModel, NoteMissionModel
from .types import TYPES, TypeMission, a_faire, nom

ROLES_AGENTS = ('agent', 'admin')
# A follow-up within two weeks at most: beyond, the mission is better released
ATTENTE_MAX_JOURS = 14
logger = logging.getLogger(__name__)


class MissionErreur(Exception):
    """Message that can be shown to the agent."""

    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.code = code


def type_mission(code: str) -> TypeMission:
    if code not in TYPES:
        raise MissionErreur('Type de mission inconnu.', 404)
    return TYPES[code]


def nom_agent(mission: MissionModel) -> str:
    agent = users.compte(mission.agent_id)
    return nom(agent) if agent else 'Un agent'


def est_admin(utilisateur) -> bool:
    return utilisateur.role == 'admin'


def en_cours(code: str, cible: str) -> MissionModel | None:
    return MissionModel.objects.filter(type=code, cible=str(cible), statut='en_cours').first()


def prendre(code: str, cible: str, agent) -> MissionModel:
    """"I'll handle it": the mission belongs to this agent until their decision or until they release it."""
    tm = type_mission(code)
    objet = a_faire(tm, cible)
    if objet is None:
        raise MissionErreur("Cette mission n'est plus à faire (déjà traitée ou retirée).", 404)
    actuelle = en_cours(code, cible)
    if actuelle:
        if actuelle.agent_id == agent.pk:
            return actuelle
        raise MissionErreur(f"{nom_agent(actuelle)} s'en occupe déjà.", 409)
    resume = tm.resume(objet)
    try:
        with transaction.atomic():
            return MissionModel.objects.create(
                type=code, cible=str(cible), agent_id=agent.pk, titre=resume['titre'][:200],
                sous_titre=(resume.get('sous_titre') or '')[:200], ville=(resume.get('ville') or '')[:100])
    except IntegrityError:
        # Another agent took it at the same moment (uniqueness constraint of ongoing missions)
        raise MissionErreur("Un autre agent vient de la prendre.", 409) from None


def liberer(code: str, cible: str, utilisateur, motif: str = '') -> MissionModel:
    """Releases an ongoing mission: it goes back to the shared queue, with the reason for the next agent. An agent
    only releases their own."""
    type_mission(code)
    mission = en_cours(code, cible)
    if not mission:
        raise MissionErreur("Aucune mission en cours.", 404)
    if mission.agent_id != utilisateur.pk and not est_admin(utilisateur):
        raise MissionErreur(f"Seul {nom_agent(mission)} ou un administrateur peut relâcher cette mission.", 403)
    mission.statut, mission.terminee_le = 'liberee', timezone.now()
    mission.motif_liberation = ' '.join((motif or '').split())[:300]
    mission.save(update_fields=['statut', 'terminee_le', 'motif_liberation'])
    return mission


def dernier_motif(code: str, cible: str) -> str:
    """Why the last agent released this mission, shown to the next one."""
    derniere = (MissionModel.objects.filter(type=code, cible=str(cible), statut='liberee')
                .exclude(motif_liberation='').order_by('-terminee_le').first())
    return derniere.motif_liberation if derniere else ''


def confier(code: str, cible: str, utilisateur, agent_id) -> MissionModel:
    """Hands a mission over to a colleague: the agent who has it (or an administrator) gives it; an administrator
    can also give a free mission to an agent. The colleague gets an email."""
    tm = type_mission(code)
    objet = a_faire(tm, cible)
    if objet is None:
        raise MissionErreur("Cette mission n'est plus à faire (déjà traitée ou retirée).", 404)
    agent = users.compte(agent_id) if agent_id else None
    if agent is None or not agent.is_active or agent.role not in ROLES_AGENTS:
        raise MissionErreur('Choisissez un agent de terrain.', 400)
    mission = en_cours(code, cible)
    if mission is None:
        if not est_admin(utilisateur):
            raise MissionErreur("Prenez d'abord la mission pour la confier.", 403)
        resume = tm.resume(objet)
        mission = MissionModel(type=code, cible=str(cible), titre=resume['titre'][:200],
                               sous_titre=(resume.get('sous_titre') or '')[:200], ville=(resume.get('ville') or '')[:100])
    elif mission.agent_id != utilisateur.pk and not est_admin(utilisateur):
        raise MissionErreur(f"Seul {nom_agent(mission)} ou un administrateur peut confier cette mission.", 403)
    if mission.agent_id == agent.pk:
        raise MissionErreur(f"{nom(agent)} s'en occupe déjà.", 400)
    mission.agent_id, mission.confiee_par_id, mission.confiee_le = agent.pk, utilisateur.pk, timezone.now()
    try:
        with transaction.atomic():
            mission.save()
    except IntegrityError:
        raise MissionErreur("Un autre agent vient de la prendre.", 409) from None
    _prevenir_agent(agent, mission, par=utilisateur)
    return mission


def _prevenir_agent(agent, mission: MissionModel, *, par) -> None:
    """Email to the agent who receives a mission (after the transaction; a failure never cancels it)."""
    from django.conf import settings
    from django.core.mail import send_mail
    from django.template.loader import render_to_string

    contexte = {'prenom': agent.first_name, 'par': nom(par), 'mission': mission,
                'type_libelle': TYPES[mission.type].libelle if mission.type in TYPES else mission.get_type_display(),
                'url': f"{settings.FRONTEND_URL}/agent/mission/{mission.type}/{mission.cible}"}

    def envoyer():
        try:
            send_mail(f'[Kwa-Ba] Mission confiée : {mission.titre}',
                      render_to_string('emails/terrain/mission_confiee.txt', contexte),
                      settings.DEFAULT_FROM_EMAIL, [agent.email])
        except Exception:
            logger.exception('Email mission_confiee non envoyé')

    if agent.email:
        transaction.on_commit(envoyer)


def verifier_peut_decider(code: str, cible: str, utilisateur) -> None:
    """Before a decision: refused if another agent took the mission (an administrator can always decide)."""
    mission = en_cours(code, cible)
    if mission and mission.agent_id != utilisateur.pk and not est_admin(utilisateur):
        raise MissionErreur(f"{nom_agent(mission)} s'occupe de cette mission : lui seul peut décider.", 409)


def terminer(code: str, cible: str, utilisateur, *, decision: str, titre: str, sous_titre: str = '', ville: str = ''):
    """After the decision (in the same transaction): the ongoing mission is closed, or created closed if nobody
    had taken it, so that the agent's history is complete."""
    mission = en_cours(code, cible) or MissionModel(type=code, cible=str(cible), agent_id=utilisateur.pk, titre=titre[:200],
                                                     sous_titre=sous_titre[:200], ville=ville[:100])
    # The one who decides (an administrator can decide on an agent's mission)
    mission.agent_id = utilisateur.pk
    mission.statut, mission.decision, mission.terminee_le = 'terminee', decision, timezone.now()
    mission.save()
    return mission


def _ma_mission(code: str, cible: str, utilisateur) -> MissionModel:
    type_mission(code)
    mission = en_cours(code, cible)
    if not mission:
        raise MissionErreur("Prenez d'abord la mission.", 404)
    if mission.agent_id != utilisateur.pk and not est_admin(utilisateur):
        raise MissionErreur(f"Seul {nom_agent(mission)} ou un administrateur peut faire cela.", 403)
    return mission


def mettre_en_attente(code: str, cible: str, utilisateur, *, motif: str, relance_le) -> MissionModel:
    """Waiting for the partner until a follow-up day: the mission is not overdue meanwhile, then it asks to follow up."""
    mission = _ma_mission(code, cible, utilisateur)
    motif = ' '.join((motif or '').split())[:300]
    if len(motif) < 3:
        raise MissionErreur('Indiquez ce que vous attendez.', 400)
    aujourd_hui = timezone.localdate()
    if relance_le is None or relance_le <= aujourd_hui:
        raise MissionErreur('Choisissez un jour de relance à venir.', 400)
    if (relance_le - aujourd_hui).days > ATTENTE_MAX_JOURS:
        raise MissionErreur(f'Relance dans {ATTENTE_MAX_JOURS} jours au plus : au-delà, relâchez la mission.', 400)
    mission.attente_motif, mission.relance_le = motif, relance_le
    mission.save(update_fields=['attente_motif', 'relance_le'])
    return mission


def reprendre(code: str, cible: str, utilisateur) -> MissionModel:
    """The partner answered: the mission is no longer waiting."""
    mission = _ma_mission(code, cible, utilisateur)
    mission.attente_motif, mission.relance_le = '', None
    mission.save(update_fields=['attente_motif', 'relance_le'])
    return mission


def ajouter_note(code: str, cible: str, utilisateur, texte: str) -> NoteMissionModel:
    """Any agent can leave a note on a check still to do (directions, who to call, what is missing)."""
    tm = type_mission(code)
    if a_faire(tm, cible) is None:
        raise MissionErreur("Cette mission n'est plus à faire (déjà traitée ou retirée).", 404)
    texte = (texte or '').strip()[:1000]
    if len(texte) < 2:
        raise MissionErreur('La note est vide.', 400)
    return NoteMissionModel.objects.create(type=code, cible=str(cible), auteur_id=utilisateur.pk, texte=texte)


def notes(code: str, cible: str, limite: int = 30) -> list[NoteMissionModel]:
    return list(NoteMissionModel.objects.filter(type=code, cible=str(cible))[:limite])


def en_attente(mission: MissionModel | None, aujourd_hui=None) -> dict | None:
    """{motif, relance_le, a_relancer}: the waiting of an ongoing mission, `a_relancer` once the day has come."""
    if mission is None or mission.relance_le is None:
        return None
    aujourd_hui = aujourd_hui or timezone.localdate()
    return {'motif': mission.attente_motif, 'relance_le': mission.relance_le,
            'a_relancer': mission.relance_le <= aujourd_hui}
