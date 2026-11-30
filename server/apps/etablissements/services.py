"""Establishment space (ADR-051): the holder's establishment, its team, the dashboard and the reception of the day.

Built on the data of the other modules, read through their api: listings and unit types (hebergements), paid bookings
(reservations), accounts (users). Nothing here changes a listing, a booking or a payment.
"""
import hashlib
import logging
import secrets
from datetime import date, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.hebergements import api as hebergements
from apps.reservations import api as reservations
from apps.users import api as users
from shared.activity import api as activity
from shared.language.api import current_language, in_language, supported, t
from shared.notifications.api import send_mail

from . import roles
from .models import ArriveeModel, EtablissementModel, MembreModel

logger = logging.getLogger(__name__)

# An invitation not accepted within this time must be sent again
DUREE_INVITATION = timedelta(days=14)
# Seats of a team (invited or active), the holder apart
MEMBRES_MAX = 30
# The reception reads the stays of a day at most this many days away from today: the travellers' contact details are
# only shown around their stay
FENETRE_RECEPTION = 7
# Arrivals counted as "coming" on the dashboard
JOURS_A_VENIR = 7


class Refus(Exception):
    """A refused action: `cle` is the text of the shared/language catalogue shown to the person."""

    def __init__(self, cle: str, statut: int = 400, **valeurs):
        super().__init__(cle)
        self.cle, self.statut, self.valeurs = cle, statut, valeurs


def _empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


# --- Access ---------------------------------------------------------------------------------------------------------

def peut_creer(user) -> bool:
    """A host account with at least one hotel room, residence or hostel, and no establishment yet."""
    return (user.role == 'hote' and not EtablissementModel.objects.filter(titulaire_id=user.pk).exists()
            and bool(hebergements.annonces_etablissement(user.pk)))


def role_de(etablissement: EtablissementModel, user) -> str | None:
    """The person's role in this establishment, None without access. Read at each request: a member taken out loses
    their access at once."""
    if not user.is_authenticated:
        return None
    if etablissement.titulaire_id == user.pk:
        return roles.TITULAIRE
    membre = etablissement.membres.actifs().filter(compte_id=user.pk).first()
    return membre.role if membre else None


def mes_etablissements(user) -> list[tuple[EtablissementModel, str]]:
    """The establishments the person holds or belongs to, with their role."""
    resultats = [(e, roles.TITULAIRE) for e in EtablissementModel.objects.filter(titulaire_id=user.pk)]
    membres = MembreModel.objects.actifs().filter(compte_id=user.pk).select_related('etablissement')
    resultats += [(m.etablissement, m.role) for m in membres]
    return sorted(resultats, key=lambda paire: paire[0].nom.lower())


def creer(user, nom: str, request=None) -> EtablissementModel:
    if user.role != 'hote' or not hebergements.annonces_etablissement(user.pk):
        raise Refus('etablissements.not_eligible', 403)
    try:
        with transaction.atomic():
            etablissement = EtablissementModel.objects.create(titulaire_id=user.pk, nom=nom.strip())
    except IntegrityError:
        raise Refus('etablissements.already_exists', 409) from None
    activity.record('etablissement_cree', request, actor=user, etablissement=etablissement.nom,
                    etablissement_id=str(etablissement.id))
    return etablissement


def renommer(etablissement: EtablissementModel, nom: str) -> EtablissementModel:
    etablissement.nom = nom.strip()
    etablissement.save(update_fields=['nom', 'modifie_le'])
    return etablissement


# --- Data shown -----------------------------------------------------------------------------------------------------

def donnees(etablissement: EtablissementModel, role: str) -> dict:
    titulaire = users.compte(etablissement.titulaire_id)
    annonces = hebergements.annonces_etablissement(etablissement.titulaire_id)
    ical = hebergements.etat_ical(ty['id'] for a in annonces for ty in a['types'])
    vide = {'export': False, 'sources': 0, 'erreurs': 0}
    return {
        'id': str(etablissement.id), 'nom': etablissement.nom, 'role': role, 'capacites': roles.capacites(role),
        'titulaire': titulaire.get_full_name() if titulaire else '',
        'annonces': [{
            'id': str(a['id']), 'nom': a['name'], 'type': a['type'], 'ville': a['city'], 'publiee': a['publiee'],
            'types': [{'id': str(ty['id']), 'nom': ty['nom'], 'quantite': ty['quantite'], 'capacite': ty['capacite'],
                       'ical': {k: ical.get(ty['id'], vide)[k] for k in vide}}
                      for ty in a['types']],
        } for a in annonces],
    }


def donnees_membre(membre: MembreModel, comptes: dict) -> dict:
    compte = comptes.get(membre.compte_id)
    expiree = membre.statut == 'invite' and membre.invite_le < timezone.now() - DUREE_INVITATION
    return {
        'id': str(membre.id), 'email': membre.email, 'role': membre.role, 'statut': membre.statut,
        'nom': compte.get_full_name() if compte else '', 'invite_le': membre.invite_le.isoformat(),
        'accepte_le': membre.accepte_le.isoformat() if membre.accepte_le else None, 'invitation_expiree': expiree,
    }


def equipe(etablissement: EtablissementModel) -> list[dict]:
    membres = list(etablissement.membres.actifs())
    comptes = users.comptes(m.compte_id for m in membres if m.compte_id)
    return [donnees_membre(m, comptes) for m in membres]


# --- Team -----------------------------------------------------------------------------------------------------------

def _lien_invitation(jeton: str, langue: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}{'/en' if langue == 'en' else ''}/pro/invitation/{jeton}"


def _envoyer_invitation(etablissement: EtablissementModel, membre: MembreModel, jeton: str, par) -> None:
    """Email in the language of the invited account if it exists, else in the language of the person who invites."""
    compte = users.compte_par_email(membre.email)
    langue = (compte.language if compte else None) or supported(current_language()) or 'fr'
    contexte = {'etablissement': etablissement.nom, 'invite_par': par.get_full_name() or par.email,
                'role': t(f'etablissements.role_{membre.role}', language=langue),
                'url': _lien_invitation(jeton, langue), 'jours': DUREE_INVITATION.days}
    sujet = t('etablissements.subject_invitation', language=langue, etablissement=etablissement.nom)

    def envoyer():
        try:
            with in_language(langue):
                corps = render_to_string('emails/etablissements/invitation.txt', contexte)
            send_mail(sujet, corps, settings.DEFAULT_FROM_EMAIL, [membre.email])
        except Exception:
            logger.exception("Invitation d'établissement non envoyée")

    transaction.on_commit(envoyer)


def inviter(etablissement: EtablissementModel, par, email: str, role: str, request=None) -> MembreModel:
    email = email.strip().lower()
    if role not in roles.ROLES_MEMBRES:
        raise Refus('etablissements.unknown_role')
    titulaire = users.compte(etablissement.titulaire_id)
    if titulaire and titulaire.email.lower() == email:
        raise Refus('etablissements.holder_not_member')
    actifs = etablissement.membres.actifs()
    if actifs.filter(email__iexact=email).exists():
        raise Refus('etablissements.already_member', 409)
    if actifs.count() >= MEMBRES_MAX:
        raise Refus('etablissements.too_many_members', 409, maximum=MEMBRES_MAX)
    jeton = secrets.token_urlsafe(32)
    with transaction.atomic():
        membre = MembreModel.objects.create(etablissement=etablissement, email=email, role=role,
                                            jeton_hash=_empreinte(jeton), invite_par_id=par.pk,
                                            invite_le=timezone.now())
        _envoyer_invitation(etablissement, membre, jeton, par)
    activity.record('etablissement_membre_invite', request, actor=par, etablissement=etablissement.nom,
                    etablissement_id=str(etablissement.id), email_invite=email, role=role)
    return membre


def _membre(etablissement: EtablissementModel, membre_id) -> MembreModel:
    membre = etablissement.membres.actifs().filter(pk=membre_id).first()
    if membre is None:
        raise Refus('etablissements.member_not_found', 404)
    return membre


def renvoyer_invitation(etablissement: EtablissementModel, membre_id, par) -> MembreModel:
    """A new link (the previous one stops working), valid again for DUREE_INVITATION."""
    membre = _membre(etablissement, membre_id)
    if membre.accepte_le:
        raise Refus('etablissements.already_accepted', 409)
    jeton = secrets.token_urlsafe(32)
    with transaction.atomic():
        membre.jeton_hash, membre.invite_le, membre.invite_par_id = _empreinte(jeton), timezone.now(), par.pk
        membre.save(update_fields=['jeton_hash', 'invite_le', 'invite_par_id'])
        _envoyer_invitation(etablissement, membre, jeton, par)
    return membre


def changer_role(etablissement: EtablissementModel, membre_id, role: str, par, request=None) -> MembreModel:
    membre = _membre(etablissement, membre_id)
    if role not in roles.ROLES_MEMBRES:
        raise Refus('etablissements.unknown_role')
    avant = membre.role
    if role != avant:
        membre.role = role
        membre.save(update_fields=['role'])
        activity.record('etablissement_membre_role', request, actor=par, etablissement=etablissement.nom,
                        etablissement_id=str(etablissement.id), email_membre=membre.email, avant=avant, apres=role)
    return membre


def retirer(etablissement: EtablissementModel, membre_id, par, request=None) -> None:
    """The member loses their access at once (checked at each request); the row stays for the history."""
    membre = _membre(etablissement, membre_id)
    membre.retire_le, membre.retire_par_id, membre.jeton_hash = timezone.now(), par.pk, ''
    membre.save(update_fields=['retire_le', 'retire_par_id', 'jeton_hash'])
    activity.record('etablissement_membre_retire', request, actor=par, etablissement=etablissement.nom,
                    etablissement_id=str(etablissement.id), email_membre=membre.email, role=membre.role)


def _invitation(jeton: str) -> MembreModel:
    membre = (MembreModel.objects.actifs().filter(jeton_hash=_empreinte(jeton), accepte_le__isnull=True)
              .select_related('etablissement').first()) if jeton else None
    if membre is None or membre.invite_le < timezone.now() - DUREE_INVITATION:
        raise Refus('etablissements.invitation_invalid', 404)
    return membre


def lire_invitation(jeton: str, user) -> dict:
    membre = _invitation(jeton)
    return {'etablissement': membre.etablissement.nom, 'role': membre.role, 'email': membre.email,
            'meme_email': user.email.lower() == membre.email.lower()}


def accepter(jeton: str, user, request=None) -> EtablissementModel:
    membre = _invitation(jeton)
    if user.email.lower() != membre.email.lower():
        raise Refus('etablissements.invitation_other_email', 403, email=membre.email)
    if not user.is_verified:
        raise Refus('etablissements.email_not_verified', 403)
    if membre.etablissement.titulaire_id == user.pk:
        raise Refus('etablissements.holder_not_member')
    membre.compte_id, membre.accepte_le, membre.jeton_hash = user.pk, timezone.now(), ''
    membre.save(update_fields=['compte_id', 'accepte_le', 'jeton_hash'])
    activity.record('etablissement_invitation_acceptee', request, actor=user, etablissement=membre.etablissement.nom,
                    etablissement_id=str(membre.etablissement_id), role=membre.role)
    return membre.etablissement


# --- Dashboard and reception ----------------------------------------------------------------------------------------

def lire_jour(texte: str | None) -> date:
    """The day asked (YYYY-MM-DD, today by default), within FENETRE_RECEPTION days of today."""
    aujourd_hui = timezone.localdate()
    if not texte:
        return aujourd_hui
    try:
        jour = date.fromisoformat(texte)
    except ValueError:
        raise Refus('etablissements.invalid_day') from None
    if abs((jour - aujourd_hui).days) > FENETRE_RECEPTION:
        raise Refus('etablissements.day_out_of_range', jours=FENETRE_RECEPTION)
    return jour


def _ids_annonces(etablissement: EtablissementModel) -> list:
    return [a['id'] for a in hebergements.annonces_etablissement(etablissement.titulaire_id)]


def tableau(etablissement: EtablissementModel, jour: date) -> dict:
    """Counts of the day and rooms free tonight, without any traveller's name (every role reads it)."""
    annonces = hebergements.annonces_etablissement(etablissement.titulaire_id)
    ids = [a['id'] for a in annonces]
    sejours = reservations.sejours_confirmes(ids, jour, jour + timedelta(days=JOURS_A_VENIR))
    arrivees = [s for s in sejours if s['check_in'] == jour]
    pointees = set(ArriveeModel.objects.filter(reservation_id__in=[s['id'] for s in arrivees])
                   .values_list('reservation_id', flat=True))
    noms = {a['id']: a['name'] for a in annonces}
    unites = hebergements.unites_libres(ids, jour)
    semaine = hebergements.occupation_par_nuit(ids, jour, jour + timedelta(days=JOURS_A_VENIR))
    ical = hebergements.etat_ical(u['id'] for u in unites).values()
    lectures = [e['derniere_synchro'] for e in ical if e['derniere_synchro']]
    return {
        'jour': jour.isoformat(),
        'semaine': [{'jour': n['nuit'].isoformat(), 'unites': n['unites'], 'occupees': n['unites'] - n['libres']}
                    for n in semaine],
        'canaux': {'types': len(unites), 'connectes': sum(1 for e in ical if e['export'] or e['sources']),
                   'calendriers': sum(e['sources'] for e in ical), 'erreurs': sum(e['erreurs'] for e in ical),
                   'derniere_synchro': max(lectures).isoformat() if lectures else None},
        'arrivees': len(arrivees),
        'arrivees_pointees': len(pointees),
        'departs': sum(1 for s in sejours if s['check_out'] == jour),
        'en_sejour': sum(1 for s in sejours if s['check_in'] <= jour < s['check_out']),
        'a_venir': sum(1 for s in sejours if jour < s['check_in'] <= jour + timedelta(days=JOURS_A_VENIR)),
        'unites': sum(u['quantite'] for u in unites),
        'unites_libres': sum(u['libres'] for u in unites),
        'types': [{'id': str(u['id']), 'nom': u['nom'], 'annonce': noms.get(u['hebergement_id'], ''),
                   'quantite': u['quantite'], 'libres': u['libres']} for u in unites],
        'annonces': len(annonces),
        'annonces_publiees': sum(1 for a in annonces if a['publiee']),
    }


def reception(etablissement: EtablissementModel, jour: date) -> dict:
    """Arrivals, departures and stays under way that day, with the traveller's name and phone (paid bookings only)."""
    annonces = hebergements.annonces_etablissement(etablissement.titulaire_id)
    noms = {a['id']: a['name'] for a in annonces}
    sejours = reservations.sejours_confirmes(noms.keys(), jour, jour)
    noms_types = hebergements.noms_types(s['type_logement_id'] for s in sejours)
    arrivees = {a.reservation_id: a for a in ArriveeModel.objects.filter(reservation_id__in=[s['id'] for s in sejours])}
    pointeurs = users.comptes(a.pointee_par_id for a in arrivees.values() if a.pointee_par_id)

    def ligne(s: dict) -> dict:
        arrivee = arrivees.get(s['id'])
        pointeur = pointeurs.get(arrivee.pointee_par_id) if arrivee else None
        return {
            'reservation_id': str(s['id']), 'reference': s['reference'], 'annonce': noms.get(s['hebergement_id'], ''),
            'type': noms_types.get(s['type_logement_id'], ''), 'nb_unites': s['nb_unites'],
            'check_in': s['check_in'].isoformat(), 'check_out': s['check_out'].isoformat(), 'nuits': s['nuits'],
            'voyageurs': s['voyageurs'], 'voyageur': {'nom': s['voyageur_nom'], 'telephone': s['voyageur_telephone']},
            'message': s['message'],
            'arrivee': {'pointee_le': arrivee.pointee_le.isoformat(),
                        'par': pointeur.get_full_name() if pointeur else ''} if arrivee else None,
        }

    return {
        'jour': jour.isoformat(),
        'arrivees': [ligne(s) for s in sejours if s['check_in'] == jour],
        'departs': [ligne(s) for s in sejours if s['check_out'] == jour],
        'en_sejour': [ligne(s) for s in sejours if s['check_in'] < jour < s['check_out']],
    }


def _sejour_du_jour(etablissement: EtablissementModel, reservation_id) -> dict:
    """The paid stay of this establishment under way today (arrival day included, departure day excluded)."""
    aujourd_hui = timezone.localdate()
    for sejour in reservations.sejours_confirmes(_ids_annonces(etablissement), aujourd_hui, aujourd_hui):
        if str(sejour['id']) == str(reservation_id) and sejour['check_in'] <= aujourd_hui < sejour['check_out']:
            return sejour
    raise Refus('etablissements.stay_not_today', 404)


def pointer_arrivee(etablissement: EtablissementModel, reservation_id, par, request=None) -> ArriveeModel:
    sejour = _sejour_du_jour(etablissement, reservation_id)
    arrivee, cree = ArriveeModel.objects.get_or_create(
        reservation_id=sejour['id'], defaults={'etablissement': etablissement, 'pointee_par_id': par.pk})
    if cree:
        activity.record('etablissement_arrivee', request, actor=par, etablissement=etablissement.nom,
                        reservation=str(sejour['id']), reference=sejour['reference'], pointee=True)
    return arrivee


def annuler_arrivee(etablissement: EtablissementModel, reservation_id, par, request=None) -> None:
    sejour = _sejour_du_jour(etablissement, reservation_id)
    supprimees, _ = ArriveeModel.objects.filter(reservation_id=sejour['id'], etablissement=etablissement).delete()
    if supprimees:
        activity.record('etablissement_arrivee', request, actor=par, etablissement=etablissement.nom,
                        reservation=str(sejour['id']), reference=sejour['reference'], pointee=False)


# --- Monthly statement (lot 3) --------------------------------------------------------------------------------------

# Months that can be read back
MOIS_RELEVES = 24


def lire_mois(texte: str | None) -> date:
    """The month asked (YYYY-MM, the current one by default), first day; at most MOIS_RELEVES months back."""
    aujourd_hui = timezone.localdate()
    courant = aujourd_hui.replace(day=1)
    if not texte:
        return courant
    try:
        annee, mois = (int(x) for x in texte.split('-'))
        demande = date(annee, mois, 1)
    except (TypeError, ValueError):
        raise Refus('etablissements.invalid_month') from None
    ecart = (courant.year - demande.year) * 12 + courant.month - demande.month
    if not 0 <= ecart < MOIS_RELEVES:
        raise Refus('etablissements.month_out_of_range', mois=MOIS_RELEVES)
    return demande


def _mois_suivant(mois: date) -> date:
    return date(mois.year + mois.month // 12, mois.month % 12 + 1, 1)


def releve(etablissement: EtablissementModel, mois: date) -> dict:
    """Stays whose departure falls in the month, with the amounts frozen at booking: price of the nights, Kwa-Ba's
    commission, cleaning fee and the establishment's share. No traveller's name (accounting reads it). The payouts'
    state stays in the host space until the payments module exposes it."""
    annonces = hebergements.annonces_etablissement(etablissement.titulaire_id)
    noms = {a['id']: a['name'] for a in annonces}
    sejours = reservations.sejours_partis_entre(noms.keys(), mois, _mois_suivant(mois))
    noms_types = hebergements.noms_types(s['type_logement_id'] for s in sejours)
    lignes = [{
        'reference': s['reference'], 'annonce': noms.get(s['hebergement_id'], ''),
        'type': noms_types.get(s['type_logement_id'], ''), 'nb_unites': s['nb_unites'],
        'check_in': s['check_in'].isoformat(), 'check_out': s['check_out'].isoformat(), 'nuits': s['nuits'],
        'voyageurs': s['voyageurs'], 'prix_nuits': s['prix_nuits'], 'commission': s['commission'],
        'frais_menage': s['frais_menage'], 'part_hote': s['part_hote'],
    } for s in sejours]
    somme = lambda cle: sum(ligne[cle] for ligne in lignes)  # noqa: E731
    return {
        'mois': mois.strftime('%Y-%m'), 'etablissement': etablissement.nom,
        'lignes': lignes,
        'totaux': {'sejours': len(lignes), 'nuits': sum(ligne['nuits'] * ligne['nb_unites'] for ligne in lignes),
                   'prix_nuits': somme('prix_nuits'), 'commission': somme('commission'),
                   'frais_menage': somme('frais_menage'), 'part_hote': somme('part_hote')},
    }


COLONNES_CSV = ('reference', 'annonce', 'type', 'nb_unites', 'check_in', 'check_out', 'nuits', 'voyageurs',
                'prix_nuits', 'commission', 'frais_menage', 'part_hote')


# --- Acting on the holder's listings (hebergements, lot 1b) ----------------------------------------------------------

def delegation(user, hote_id, action: str) -> bool:
    """Registered in hebergements: is this person a member (invitation accepted) of the establishment of this host
    (of any host when hote_id is None) with a role allowing the action? Never while the module is hidden."""
    from config.site import module_actif

    if not module_actif('etablissements') or action not in (roles.ANNONCES, roles.FERMETURES):
        return False
    membres = MembreModel.objects.actifs().filter(compte_id=user.pk, accepte_le__isnull=False,
                                                  role__in=roles.roles_pouvant(action))
    if hote_id is not None:
        membres = membres.filter(etablissement__titulaire_id=hote_id)
    return membres.exists()


# --- Account deletion (ADR-039) -------------------------------------------------------------------------------------

def effacer_compte(user_id) -> None:
    """The holder's establishment and team go with the account; a member's seats are erased; the arrivals they marked
    stay, without their name."""
    EtablissementModel.objects.filter(titulaire_id=user_id).delete()
    MembreModel.objects.filter(compte_id=user_id).delete()
    ArriveeModel.objects.filter(pointee_par_id=user_id).update(pointee_par_id=None)
