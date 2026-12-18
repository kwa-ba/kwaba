"""Verification of hosts and listings, in this order:

1. the host sends their identity document, checked remotely by an agent or an admin;
2. only once the identity is verified, the host books the visit of their listings in the agents' agenda;
3. the agent visits the listing and publishes (or refuses) it.

No travel is therefore asked for a host whose identity has not been checked.
"""
import logging
import math
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.agenda import api as agenda
from apps.contrats import api as contrats
from apps.hebergements import api as hebergements
from shared.notifications.api import send_mail
from shared.activity import api as activity
from apps.users import api as users

from . import obstacles, positions
from .fichiers import image_normalisee
from .models import PhotoVisiteModel, PieceIdentiteModel, VisitInvitationModel, VisiteModel
from shared.language.api import in_language, t

logger = logging.getLogger('apps.verifications')

ROLES_VERIFICATEURS = ('agent', 'admin')
MAX_PHOTOS_VISITE = 10
# What the agent ticks before validating a check made from a distance (the visit has VisiteModel.CONTROLES)
CONTROLES_PIECE = {
    'lisible': 'Le document est net, entier et lisible',
    'validite': 'Il est en cours de validité',
    'nom': "Il est au nom de l'hôte (nom du compte)",
    'versement': 'Le titulaire du compte de versement est la même personne',
}
CONTROLES_PHOTOS = {
    'logement': 'Chaque photo gardée montre bien ce logement',
    'prive': "Aucune personne, plaque d'immatriculation ni document privé n'est reconnaissable",
    'contact': "Aucun numéro de téléphone, lien ni publicité n'apparaît",
}


def controles_coches(attendus: dict, controles: dict | None) -> dict | None:
    """The ticks sent by the agent, all required; None when none were sent (older app: the check is then the agent's
    word, as before). Raises VerificationErreur when one is missing."""
    if controles is None:
        return None
    coches = {cle: bool(controles.get(cle)) for cle in attendus}
    if not all(coches.values()):
        raise VerificationErreur('Cochez chaque contrôle avant de valider.')
    return coches
# Unverified listings a host may have while their identity is not verified (against abuse)
MAX_ANNONCES_HOTE_NON_VERIFIE = 3


class VerificationErreur(Exception):
    """Message that can be shown to the agent."""


def _envoyer(gabarit: str, sujet: str, destinataires: list[str], contexte: dict, language: str | None = None) -> None:
    """After the transaction is committed; a sending failure never cancels the verification. The template is the one
    of `language` (the recipient's), French for the team."""
    def envoyer():
        try:
            with in_language(language):
                corps = render_to_string(f'emails/verifications/{gabarit}.txt', contexte)
            send_mail(sujet, corps, settings.DEFAULT_FROM_EMAIL, destinataires)
        except Exception:
            logger.exception("Email %s non envoyé", gabarit)

    if destinataires:
        transaction.on_commit(envoyer)


def send_to_host(template: str, subject_key: str, host, context: dict, **subject_values) -> None:
    """An email in the host's language (ADR-046): subject `subject_key`, template of their language."""
    _envoyer(template, t(subject_key, language=host.language, **subject_values), [host.email], context,
             language=host.language)


def _verificateurs() -> list[str]:
    return users.emails_actifs(ROLES_VERIFICATEURS)


def contrats_disponibles() -> bool:
    """The host agreement becomes required as soon as Kwa-Ba is registered (RCCM and NIF filled in)."""
    return obstacles.agreement_required()


def contrat_manquant(hote) -> bool:
    return contrats_disponibles() and not contrats.hote_a_signe(hote.pk)


def pieces_a_controler():
    """Identity documents sent by hosts and not checked yet, oldest first (agent space and counters)."""
    return PieceIdentiteModel.objects.filter(statut='soumise').order_by('soumise_le')


def annonces_a_visiter(ville: str = '') -> list[dict]:
    """Listings an agent can visit now, oldest first: waiting and host identity verified (the agreement only keeps a
    validated listing offline). Same list in the agent space and in the counters."""
    hotes = set(PieceIdentiteModel.objects.filter(statut='verifiee').values_list('hote_id', flat=True))
    return hebergements.annonces_en_attente(obstacles.hosts_ready_for_visit(hotes), ville)


def statut_piece(hote) -> str:
    piece = PieceIdentiteModel.objects.filter(hote_id=hote.pk).first()
    return piece.statut if piece else 'absente'


def hotes_verifies(hote_ids) -> set:
    return set(PieceIdentiteModel.objects.filter(hote_id__in=list(hote_ids), statut='verifiee').values_list('hote_id', flat=True))


def identite_verifiee(hote) -> bool:
    return PieceIdentiteModel.objects.filter(hote_id=hote.pk, statut='verifiee').exists()


def verifier_limite_annonces(hote) -> None:
    """Before a new listing: phone required (the agent must be able to reach the host), and no more than
    MAX_ANNONCES_HOTE_NON_VERIFIE pending listings while the identity is not verified."""
    if hote.role == 'admin':
        return
    if not hote.phone:
        raise VerificationErreur(
            t('verifications.phone_for_visit'))
    if identite_verifiee(hote):
        return
    en_attente = hebergements.nb_annonces_non_verifiees(hote.pk)
    if en_attente >= MAX_ANNONCES_HOTE_NON_VERIFIE:
        raise VerificationErreur(
            t('verifications.too_many_pending_listings', count=en_attente))


def visite_a_planifier(hebergement_id, modification: bool = False) -> None:
    """Tells the agents that a listing waits for a visit (new, or changed after verification).

    Only if the host's identity is verified: otherwise, their listings will be sent to them at that moment
    (decider_piece). The agreement is not needed for the visit, only for the listing to go online."""
    annonce = hebergements.fiche(hebergement_id)
    if annonce:
        _visite_a_planifier(annonce, users.compte(annonce['host_id']), modification)


def _visite_a_planifier(annonce: dict, hote, modification: bool = False) -> None:
    if not identite_verifiee(hote):
        return
    VisitInvitationModel.objects.update_or_create(
        listing_id=annonce['id'],
        defaults={'host_id': hote.pk, 'invited_at': timezone.now(), 'reminded_at': None, 'alerted_at': None})
    send_to_host('book_visit', 'verifications.email_book_visit', hote, {
        'first_name': hote.first_name, 'modification': modification, 'listing': annonce['name'],
        'city': annonce['city'], 'url': f"{settings.FRONTEND_URL}/hote/espace/visite",
    }, name=annonce['name'])


def photos_a_controler(hebergement_id, nombre: int) -> None:
    """Tells the agents that a host added photos to a verified listing: online at once, to check from a distance."""
    annonce = hebergements.fiche(hebergement_id)
    if not annonce:
        return
    hote = users.compte(annonce['host_id'])
    _envoyer('photos_a_controler', f"[Kwa-Ba] Photos à contrôler : {annonce['name']} ({annonce['city']})",
             _verificateurs(), {
                 'hebergement': annonce['name'], 'ville': annonce['city'], 'nombre': nombre,
                 'hote': f"{hote.first_name} {hote.last_name}".strip() if hote else '',
                 'url': f"{settings.FRONTEND_URL}/agent/mission/photos/{hebergement_id}",
             })


def annonces_photos_a_controler() -> list[dict]:
    """Verified listings with photos added since the visit (agent space and counters)."""
    return hebergements.photos_ajoutees()


def decider_photos(hebergement_id, agent, *, retirer: list[str], motif: str = '', controles: dict | None = None) -> dict:
    """The agent has checked the added photos from a distance: the ones in `retirer` leave the listing, and the host
    is told why. Nobody checks the photos of their own listing."""
    annonce = hebergements.fiche(hebergement_id)
    if not annonce:
        raise VerificationErreur("Annonce introuvable.")
    if annonce['host_id'] == agent.pk:
        raise VerificationErreur("Vous ne pouvez pas contrôler les photos de votre propre annonce : un autre agent doit le faire.")
    motif = motif.strip()
    if retirer and not motif:
        raise VerificationErreur("Indiquez à l'hôte pourquoi ces photos sont retirées.")
    controles_coches(CONTROLES_PHOTOS, controles)
    resultat = hebergements.controler_photos(hebergement_id, retirer)
    if resultat is None:
        raise VerificationErreur("Cette annonce n'a plus de photos à contrôler.")
    if resultat['retirees']:
        hote = users.compte(annonce['host_id'])
        send_to_host('photos_retirees', 'verifications.email_photos_removed', hote, {
            'prenom': hote.first_name, 'hebergement': annonce['name'], 'nombre': len(resultat['retirees']),
            'motif': motif, 'url': f"{settings.FRONTEND_URL}/hote/espace",
        }, name=annonce['name'])
    return resultat


def contrat_hote_signe(hote) -> None:
    """The host has just signed their agreement: their pending listings not offered yet are offered to the agents (the
    visit no longer waits for the agreement: most were offered when the identity was verified)."""
    invitees = set(VisitInvitationModel.objects.filter(host_id=hote.pk).values_list('listing_id', flat=True))
    for annonce in hebergements.annonces_en_attente([hote.pk]):
        if annonce['id'] not in invitees:
            _visite_a_planifier(annonce, hote)


def piece_a_controler(piece) -> None:
    """Tells the agents that an identity document has just been sent (or replaced)."""
    hote = users.compte(piece.hote_id)
    _envoyer('piece_a_controler', f"[Kwa-Ba] Pièce d'identité à contrôler : {hote.first_name} {hote.last_name}".strip(),
             _verificateurs(), {
                 'hote': f"{hote.first_name} {hote.last_name}".strip(), 'email': hote.email,
                 'telephone': hote.phone or '-', 'type_piece': piece.get_type_piece_display(),
                 'url': f"{settings.FRONTEND_URL}/agent",
             })


@transaction.atomic
def decider_piece(hote, verificateur, *, decision: str, motif: str = '', controles: dict | None = None) -> PieceIdentiteModel:
    """Remote check of the identity document. Verified: the document is kept (the agent compares it with the person
    met at the visit) and the host's pending listings are sent to the agents for a visit. Refused: it is deleted."""
    if hote.pk == verificateur.pk:
        raise VerificationErreur("Vous ne pouvez pas contrôler votre propre pièce d'identité : un autre agent doit le faire.")
    piece = PieceIdentiteModel.objects.select_for_update().filter(hote_id=hote.pk).first()
    if not piece or piece.statut != 'soumise':
        raise VerificationErreur("Aucune pièce d'identité à contrôler pour cet hôte.")
    motif = motif.strip()
    contexte = {'prenom': hote.first_name, 'url_espace': f"{settings.FRONTEND_URL}/hote/espace"}

    if decision == 'verifiee':
        controles_coches(CONTROLES_PIECE, controles)
        piece.statut, piece.verifiee_le, piece.verifiee_par_id, piece.motif_refus = (
            'verifiee', timezone.now(), verificateur.pk, '')
        piece.save()
        annonces = hebergements.annonces_en_attente([hote.pk])
        for annonce in annonces:
            _visite_a_planifier(annonce, hote)
        send_to_host('identite_verifiee', 'verifications.email_identity_verified', hote,
                     {**contexte, 'nb_annonces': len(annonces), 'contrat_a_signer': contrat_manquant(hote)})
    elif decision == 'refusee':
        if len(motif) < 10:
            raise VerificationErreur("Expliquez le motif du refus à l'hôte (10 caractères au moins).")
        piece.statut, piece.motif_refus = 'refusee', motif
        if piece.fichier:
            piece.fichier.delete(save=False)
        piece.save()
        send_to_host('identite_refusee', 'verifications.email_identity_refused', hote, {**contexte, 'motif': motif})
    else:
        raise VerificationErreur("Décision inconnue.")
    return piece


# A phone's GPS outdoors is within 5 to 20 m: beyond this, the position would mislead the travellers
PRECISION_MAX_M = 150


def _position(position: dict | None) -> tuple | None:
    """(latitude, longitude, precision) of the position measured on site, checked; None if none was measured."""
    if not position:
        return None
    if 'precision' in position and position['precision'] in (None, ''):
        raise VerificationErreur("Précision du GPS inconnue : reprenez la position.")
    try:
        latitude = Decimal(str(position['latitude'])).quantize(Decimal('0.000001'))
        longitude = Decimal(str(position['longitude'])).quantize(Decimal('0.000001'))
        precision = int(round(float(position.get('precision') or 0)))
    except (KeyError, InvalidOperation, ValueError, TypeError):
        raise VerificationErreur("Position illisible : reprenez-la.")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180) or precision < 0:
        raise VerificationErreur("Position illisible : reprenez-la.")
    if precision > PRECISION_MAX_M:
        raise VerificationErreur(f"Position trop imprécise (± {precision} m) : sortez à découvert et reprenez-la.")
    return latitude, longitude, precision


def _distance_m(a: tuple, b: tuple) -> int:
    """Distance in metres between two (latitude, longitude) points (haversine)."""
    lat1, lng1, lat2, lng2 = (math.radians(float(x)) for x in (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return int(round(2 * 6_371_000 * math.asin(math.sqrt(h))))


def planned_visit(hebergement_id):
    appointment = next(iter(agenda.confirmed_for_targets([hebergement_id])), None)
    if appointment is None:
        return None, False
    others_waiting = False
    for target in appointment.targets:
        if target.id == str(hebergement_id):
            continue
        other = hebergements.fiche(target.id)
        others_waiting = others_waiting or bool(other and other['statut_verification'] == 'en_attente')
    return appointment, others_waiting


def early_visit(hebergement_id):
    appointment, others_waiting = planned_visit(hebergement_id)
    if appointment and not others_waiting and appointment.start > timezone.now():
        return appointment
    return None


@transaction.atomic
def decider(hebergement_id, agent, *, decision: str, controles: dict, commentaire: str, photos: list,
            position: dict | None = None, early_reason: str = '') -> VisiteModel:
    """Saves the visit and publishes (or refuses) the listing. Validating requires every check to be ticked.

    `position` ({latitude, longitude, precision}): measured on site with the agent's phone; once the listing is
    validated, it replaces the point placed by the host."""
    annonce = hebergements.verrouiller_fiche(hebergement_id)
    if not annonce or annonce['statut_verification'] != 'en_attente':
        raise VerificationErreur("Cette annonce n'attend pas de visite.")
    controles = {cle: bool(controles.get(cle)) for cle in VisiteModel.CONTROLES}
    commentaire = commentaire.strip()
    if len(photos) > MAX_PHOTOS_VISITE:
        raise VerificationErreur(f"{MAX_PHOTOS_VISITE} photos au plus.")

    hote = users.compte(annonce['host_id'])
    if hote and hote.pk == agent.pk:
        raise VerificationErreur("Vous ne pouvez pas décider de votre propre annonce : un autre agent doit la vérifier.")
    piece = PieceIdentiteModel.objects.select_for_update().filter(hote_id=hote.pk).first()
    if decision == 'validee':
        if not all(controles.values()):
            raise VerificationErreur("Pour valider, tous les points de contrôle doivent être vérifiés.")
        if not piece or piece.statut != 'verifiee':
            raise VerificationErreur("L'identité de l'hôte doit être vérifiée avant de valider son logement.")
        if hote.candidature_hote == 'refusee':
            raise VerificationErreur("La candidature de cet hôte a été refusée par l'équipe.")
    elif decision == 'refusee':
        if len(commentaire) < 10:
            raise VerificationErreur("Expliquez le motif du refus à l'hôte (10 caractères au moins).")
    else:
        raise VerificationErreur("Décision inconnue.")

    appointment, others_waiting = planned_visit(hebergement_id)
    early_reason = ' '.join(early_reason.split())
    if appointment and not others_waiting and appointment.start > timezone.now() and len(early_reason) < 5:
        raise VerificationErreur("Une visite est prévue plus tard avec l'hôte : indiquez pourquoi vous décidez avant "
                                 "(5 caractères au moins). Le créneau sera libéré.")

    mesure = _position(position)
    contenus = [image_normalisee(photo) for photo in photos]  # before any write: an invalid photo stops everything
    visite = VisiteModel.objects.create(hebergement_id=hebergement_id, agent_id=agent.pk, decision=decision,
                                        controles=controles, commentaire=commentaire)
    if mesure:
        visite.latitude, visite.longitude, visite.precision_m = mesure
        if decision == 'validee':
            avant = hebergements.enregistrer_position(hebergement_id, mesure[0], mesure[1])
            visite.ecart_m = _distance_m(avant, mesure[:2]) if avant else None
        visite.save(update_fields=['latitude', 'longitude', 'precision_m', 'ecart_m'])
    for contenu in contenus:
        photo = PhotoVisiteModel(visite=visite)
        photo.image.save('visite.jpg', contenu, save=False)
        photo.save()

    if piece and decision == 'refusee' and not controles['identite']:
        # The person met does not match the document: the host will have to prove their identity again. Only verified
        # documents are kept
        piece.statut, piece.motif_refus = 'refusee', commentaire
        if piece.fichier:
            piece.fichier.delete(save=False)
        piece.save(update_fields=['statut', 'motif_refus', 'fichier'])

    contexte = {'prenom': hote.first_name, 'hebergement': annonce['name'],
                'url_espace': f"{settings.FRONTEND_URL}/hote/espace",
                'url_annonce': f"{settings.FRONTEND_URL}/hebergements/{hebergement_id}"}
    hebergements.enregistrer_verification(hebergement_id, decision == 'validee', commentaire)
    if appointment and not others_waiting:
        agenda.close(appointment.id, early_reason)
    VisitInvitationModel.objects.filter(listing_id=hebergement_id).delete()
    if decision == 'validee':
        # A first validated listing is what makes someone a host
        if users.passer_hote(hote.pk):
            activity.record('role_modifie', actor=agent, target=activity.Target('account', str(hote.pk), hote.email),
                            avant='voyageur', apres='hote', annonce_id=str(hebergement_id), annonce=annonce['name'])
        send_to_host('annonce_verifiee', 'verifications.email_listing_verified', hote, contexte, name=annonce['name'])
    else:
        send_to_host('annonce_refusee', 'verifications.email_listing_not_published', hote,
                     {**contexte, 'motif': commentaire}, name=annonce['name'])
    return visite


# Where a corrected position comes from (audit log)
SOURCES_POSITION = ('gps', 'texte')


def lire_position(texte: str) -> tuple:
    """(latitude, longitude) of a pasted Google Maps link, WhatsApp location or coordinates."""
    try:
        return positions.lire(texte)
    except positions.PositionIllisible as exc:
        raise VerificationErreur(str(exc))


@transaction.atomic
def corriger_position(hebergement_id, agent, *, latitude, longitude, precision=None, source: str) -> dict:
    """An agent (or an admin) corrects the position of a verified listing: it stays online, the point is replaced.

    `source`: 'gps' (measured on site, `precision` required) or 'texte' (pasted link or coordinates)."""
    if source not in SOURCES_POSITION:
        raise VerificationErreur("Origine de la position inconnue.")
    annonce = hebergements.verrouiller_fiche(hebergement_id)
    if not annonce or annonce['statut_verification'] != 'verifiee':
        raise VerificationErreur("Seule une annonce vérifiée se corrige ici : les autres reçoivent leur position à la visite.")
    if annonce['host_id'] == agent.pk:
        raise VerificationErreur("Vous ne pouvez pas corriger la position de votre propre annonce.")
    mesure = _position({'latitude': latitude, 'longitude': longitude,
                        **({'precision': precision} if source == 'gps' else {})})
    avant = hebergements.enregistrer_position(hebergement_id, mesure[0], mesure[1])
    return {
        'latitude': mesure[0], 'longitude': mesure[1], 'precision_m': mesure[2] if source == 'gps' else None,
        'ecart_m': _distance_m(avant, mesure[:2]) if avant else None,
    }
