"""Morning reminder of the field agents (point 6 of the agent space): once a day, from 7 a.m., each agent gets what
needs them among their ongoing missions — follow-ups due, overdue ones, and the ones that have not moved for 48 hours.
Run by the agenda worker (registered in apps.py); nothing is sent when nothing needs the agent."""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.users import api as users

from . import services
from .models import MissionModel, NoteMissionModel, RappelAgentModel
from .types import TYPES, cle, delai_heures, urgence

logger = logging.getLogger(__name__)

HEURE_DU_RAPPEL = 7
# A mission taken (or handed over) that has not moved since: no note, no waiting, no decision
IMMOBILE_HEURES = 48


def _ligne(mission: MissionModel, motif: str) -> dict:
    return {'titre': mission.titre, 'ville': mission.ville, 'motif': motif,
            'type_libelle': TYPES[mission.type].libelle if mission.type in TYPES else mission.get_type_display(),
            'url': f"{settings.FRONTEND_URL}/agent/mission/{mission.type}/{mission.cible}"}


def a_signaler(agent_id, maintenant) -> list[dict]:
    """The ongoing missions of an agent that need them this morning, most pressing first."""
    aujourd_hui = timezone.localdate(maintenant)
    missions = list(MissionModel.objects.filter(agent_id=agent_id, statut='en_cours'))
    if not missions:
        return []
    par_type: dict[str, dict] = {}
    for code in {m.type for m in missions if m.type in TYPES}:
        tm = TYPES[code]
        heures = delai_heures(tm)
        par_type[code] = {cle(tm, objet): urgence(tm.resume(objet).get('date'), heures, maintenant)['en_retard']
                          for objet in tm.a_faire()}
    derniere_note = {}
    for note in NoteMissionModel.objects.filter(auteur_id=agent_id, cible__in=[m.cible for m in missions]):
        derniere_note.setdefault((note.type, note.cible), note.cree_le)
    relances, retards, immobiles = [], [], []
    for m in missions:
        if m.cible not in par_type.get(m.type, {}):
            continue  # already decided or removed: nothing to do
        attente = services.en_attente(m, aujourd_hui)
        if attente:
            if attente['a_relancer']:
                relances.append(_ligne(m, f"À relancer : {m.attente_motif}"))
            continue  # waiting for the partner: neither overdue nor idle
        if par_type[m.type][m.cible]:
            retards.append(_ligne(m, 'En retard'))
            continue
        depuis = max(d for d in (m.prise_le, m.confiee_le, derniere_note.get((m.type, m.cible))) if d)
        if maintenant - depuis > timedelta(hours=IMMOBILE_HEURES):
            immobiles.append(_ligne(m, f"Sans nouvelle depuis {(maintenant - depuis).days} jours"))
    return relances + retards + immobiles


def rappel_du_matin() -> dict | None:
    """Agenda worker task: from 7 a.m. (Lomé), each agent with something to do gets one email a day."""
    maintenant = timezone.now()
    if timezone.localtime(maintenant).hour < HEURE_DU_RAPPEL:
        return None
    jour = timezone.localdate(maintenant)
    deja = set(RappelAgentModel.objects.filter(jour=jour).values_list('agent_id', flat=True))
    envoyes = 0
    agents = users.comptes(set(MissionModel.objects.filter(statut='en_cours').values_list('agent_id', flat=True)) - deja)
    for agent in agents.values():
        if not agent.is_active or agent.role not in services.ROLES_AGENTS or not agent.email:
            continue
        lignes = a_signaler(agent.id, maintenant)
        if not lignes:
            continue
        try:
            with transaction.atomic():
                RappelAgentModel.objects.create(agent_id=agent.id, jour=jour)
        except IntegrityError:
            continue  # another pass sent it
        try:
            send_mail(f"[Kwa-Ba] {len(lignes)} mission{'s' if len(lignes) > 1 else ''} à reprendre aujourd'hui",
                      render_to_string('emails/terrain/rappel_du_matin.txt',
                                       {'prenom': agent.first_name, 'lignes': lignes,
                                        'url': f"{settings.FRONTEND_URL}/agent/missions"}),
                      settings.DEFAULT_FROM_EMAIL, [agent.email])
            envoyes += 1
        except Exception:
            logger.exception('Rappel du matin non envoyé')
    return {'rappels_agents': envoyes} if envoyes else None
