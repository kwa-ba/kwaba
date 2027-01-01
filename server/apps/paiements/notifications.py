"""Money-related emails, sent by the worker (never during a web request).

Each row carries a `notifie` flag: a failed sending (SMTP unavailable) is retried
at the next pass, and an email is never sent twice.
"""
import logging
import time

from django.conf import settings
from django.db.models import Q
from shared.notifications.api import push, send_mail
from apps.users import api as users
from django.template.loader import render_to_string
from django.utils import formats

from . import direct_deposit, tarifs
from .models import PaiementModel, ProfilVersementModel, RemboursementModel, VersementModel
from .operateurs import PAYS, nom_operateur
from shared.language.api import in_language, number, t

logger = logging.getLogger('apps.paiements.notifications')


def _fcfa(montant: int) -> str:
    """An amount the way of the active language (in_language of the recipient)."""
    return f'{number(montant)} FCFA'


def _langue(compte) -> str | None:
    """Language of the recipient's emails (ADR-046); French for someone without an account."""
    return getattr(compte, 'language', None)


def _date(valeur) -> str:
    return formats.date_format(valeur, 'j F Y')


def _envoyer(gabarit: str, sujet: str, destinataires: list[str], contexte: dict, pieces_jointes=None):
    # Test SMTPs (Mailtrap) and some providers limit the number of emails per second
    time.sleep(settings.PAIEMENTS_PAUSE_EMAIL)
    send_mail(
        subject=sujet,
        # `gabarit`: name in emails/paiements/, or full path (other modules, e.g. transfers)
        message=render_to_string(gabarit if '/' in gabarit else f'emails/paiements/{gabarit}.txt', contexte),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=destinataires,
        pieces_jointes=pieces_jointes,
    )


TYPES_OBJETS = {'ReservationModel': 'reservation', 'TransfertModel': 'transfert', 'LocationModel': 'location',
                'DonModel': 'don'}


def _pieces(type_objet: str, objet_id):
    """PDF voucher and receipt attached to the confirmation email."""
    from apps.documents.api import pieces_confirmation  # local import: documents depends on paiements
    return pieces_confirmation(type_objet, objet_id)


def _documents(objet):
    return _pieces(TYPES_OBJETS[type(objet).__name__], objet.pk)


def _admins() -> list[str]:
    return users.emails_actifs(['admin'])


def _sejour(r) -> dict:
    annonce = tarifs._annonce(r)
    return {
        'hebergement': annonce['name'], 'ville': annonce['city'], 'reference': r.reference,
        'arrivee': _date(r.check_in), 'depart': _date(r.check_out), 'voyageurs': r.guests_count,
    }


def _reservation(reservation_id):
    """The booking as a plain object (reservations.api), for the emails about its money."""
    from apps.reservations import api as reservations  # local import: reservations depends on paiements

    return reservations.objet(reservation_id)


def _direct_deposit(r) -> dict:
    """Deposit the traveller hands to the host (ADR-096), for the two confirmation emails."""
    return {'direct_deposit': _fcfa(r.direct_deposit_amount) if r.direct_deposit_amount else '',
            'return_hours': direct_deposit.scale().return_hours}


def nom_court(compte) -> str:
    """First name and initial of the surname ("Kofi M."), as the members of a group see each other."""
    if not compte:
        return ''
    return f"{compte.first_name} {compte.last_name[:1]}.".strip() if compte.last_name else compte.first_name


def reservation_payee_voyageur(paiement: PaiementModel):
    r = _reservation(paiement.reservation_id)
    voyageur = r.guest
    with in_language(_langue(voyageur)):
        _envoyer('reservation_payee_voyageur', t('paiements.email_stay_confirmed', name=tarifs._annonce(r)['name']),
                 [voyageur.email], {
                     **_sejour(r), **_direct_deposit(r), 'prenom': voyageur.first_name, 'montant': _fcfa(paiement.montant),
                     'paye_par': nom_court(paiement.payeur) if paiement.payeur_id else '',
                     'url': f"{settings.FRONTEND_URL}/reservation/confirmation/{r.id}",
                     'url_remboursement': f"{settings.FRONTEND_URL}/remboursement",
                     'politique': tarifs.texte_politique(r),
                 }, pieces_jointes=_pieces('reservation', r.id))
        push(voyageur.pk, category='bookings_payments', title=t('paiements.push_stay_confirmed'),
             body=tarifs._annonce(r)['name'], data={'screen': 'reservation', 'id': str(r.id)})


def paiement_tiers_recu(paiement: PaiementModel):
    """Receipt of the third party who paid a stay in the traveller's place: the stay, never its address nor the host."""
    from .documents import recu_paiement  # local import: documents loads the documents app

    r = _reservation(paiement.reservation_id)
    payeur = paiement.payeur
    with in_language(_langue(payeur)):
        _envoyer('paiement_tiers_recu', t('paiements.email_third_party_paid', guest=r.guest.first_name), [payeur.email], {
            **_sejour(r), 'prenom': payeur.first_name, 'voyageur': r.guest.first_name,
            'montant': _fcfa(paiement.montant),
        }, pieces_jointes=[(f"recu-{r.reference}.pdf", recu_paiement(paiement), 'application/pdf')])


def reservation_payee_hote(paiement: PaiementModel):
    r = _reservation(paiement.reservation_id)
    annonce = tarifs._annonce(r)
    voyageur, hote = r.guest, users.compte(annonce['host_id'])
    montants = tarifs.montants_de(r)
    with in_language(_langue(hote)):
        _envoyer('reservation_payee_hote', t('paiements.email_new_booking_paid', name=annonce['name']), [hote.email], {
            **_sejour(r), **_direct_deposit(r), 'prenom': hote.first_name, 'voyageur': f"{voyageur.first_name} {voyageur.last_name}".strip(),
            'message': r.message, 'montant_hote': _fcfa(montants.montant_hote),
            # What the host receives, with no fee of the traveller nor commission of Kwa-Ba
            'frais_menage': _fcfa(montants.frais_menage) if montants.frais_menage else '',
            'date_versement': _date(tarifs.date_versement(r)),
            'profil_complet': ProfilVersementModel.objects.filter(hote_id=hote.pk).exists(),
            'url_revenus': f"{settings.FRONTEND_URL}/hote/espace?onglet=revenus",
            'url_reservations': f"{settings.FRONTEND_URL}/hote/espace?onglet=reservations",
        })
        push(hote.pk, category='bookings_payments', title=t('paiements.push_new_booking'), body=annonce['name'],
             data={'screen': 'host'})


def versement_envoye(v: VersementModel):
    r = _reservation(v.reservation_id)
    indicatif = next((p['indicatif'] for p in PAYS.values() if any(c == v.mode for c, _ in p['operateurs'])), '')
    with in_language(_langue(v.hote)):
        _envoyer('versement_envoye', t('paiements.email_payout_sent', amount=_fcfa(v.montant)), [v.hote.email], {
            'prenom': v.hote.first_name, 'montant': _fcfa(v.montant), 'montant_brut': _fcfa(v.montant_brut),
            'commission': _fcfa(v.commission), 'operateur': nom_operateur(v.mode),
            'numero': f"+{indicatif} {v.numero}" if indicatif else v.numero,
            'voyageur': r.guest.first_name, 'hebergement': tarifs._annonce(r)['name'], 'reference': r.reference,
            'stay_cancelled': r.status == 'cancelled',
            'url_revenus': f"{settings.FRONTEND_URL}/hote/espace?onglet=revenus",
        })


def remboursement_envoye(rb: RemboursementModel):
    if not rb.payeur.email:
        return  # tickets whose unpaid order was erased before its late payment: nobody left to write to
    with in_language(_langue(rb.payeur)):
        if rb.paiement.prestataire == 'paypal':
            destination = t('paiements.refund_to_paypal')
        elif rb.numero:
            destination = t('paiements.refund_to_mobile_money', operator=nom_operateur(rb.operateur),
                            number=f"+{PAYS[rb.pays]['indicatif']} {rb.numero}")
        else:
            destination = ''
        _envoyer('remboursement_envoye', t('paiements.email_refund_sent', amount=_fcfa(rb.montant)), [rb.payeur.email], {
            'prenom': rb.payeur.first_name, 'montant': _fcfa(rb.montant), 'reference': rb.reference,
            'hebergement': rb.libelle, 'destination': destination,
        })


def alerte_admin(type_: str, ligne, beneficiaire: str, *, reference: str, libelle: str, section: str = 'paiements'):
    destinataires = _admins()
    if not destinataires:
        logger.error("%s à traiter (%s) mais aucun administrateur à prévenir", type_, ligne.pk)
        return
    _envoyer('alerte_admin', f"[Kwa-Ba] {type_} à traiter : {reference}", destinataires, {
        'type': type_, 'reference': reference, 'hebergement': libelle, 'montant': _fcfa(ligne.montant),
        'beneficiaire': beneficiaire, 'erreur': ligne.derniere_erreur or '-',
        'url_admin': f"{settings.BACKEND_URL}/admin/{section}/",
    })


def _traiter(qs, fonction, drapeau='notifie'):
    envoyes = 0
    lignes = list(qs[:50])
    if getattr(qs, 'model', None) is VersementModel:
        users.attacher(lignes, 'hote')
    for ligne in lignes:
        try:
            fonction(ligne)
        except Exception:
            logger.exception("Email non envoyé pour %s %s (nouvel essai à la prochaine passe)", type(ligne).__name__, ligne.pk)
            continue
        type(ligne).objects.filter(pk=ligne.pk).update(**{drapeau: True})
        envoyes += 1
    return envoyes


def envoyer_notifications() -> int:
    from apps.reservations import api as reservations  # local import: reservations depends on paiements

    a_notifier = (PaiementModel.objects.filter(statut='reussi', reservation_id__isnull=False)
                  .filter(Q(notifie=False) | Q(notifie_hote=False) | Q(payeur_id__isnull=False, notifie_payeur=False))
                  .values_list('reservation_id', flat=True))
    payes = PaiementModel.objects.filter(statut='reussi', reservation_id__in=reservations.ids_confirmees(a_notifier))
    total = _traiter(payes.filter(notifie=False), reservation_payee_voyageur)
    total += _traiter(payes.filter(notifie_hote=False), reservation_payee_hote, drapeau='notifie_hote')
    total += _traiter(payes.filter(payeur_id__isnull=False, notifie_payeur=False), paiement_tiers_recu,
                      drapeau='notifie_payeur')
    total += _traiter(
        VersementModel.objects.filter(statut='envoye', notifie=False),
        versement_envoye,
    )
    total += _traiter(
        VersementModel.objects.filter(statut='echoue', notifie=False),
        lambda v: alerte_admin('Versement à un hôte', v, f"{v.hote.email} ({nom_operateur(v.mode)} {v.numero})",
                               reference=_reservation(v.reservation_id).reference,
                               libelle=tarifs._annonce(_reservation(v.reservation_id))['name']),
    )
    total += _traiter(
        RemboursementModel.objects.filter(statut='envoye', notifie=False).select_related('paiement'),
        remboursement_envoye,
    )
    total += _traiter(
        RemboursementModel.objects.filter(statut='a_traiter', notifie=False).select_related('paiement'),
        lambda rb: alerte_admin('Remboursement', rb, rb.payeur.email, reference=rb.reference, libelle=rb.libelle),
    )
    return total


def demande_remboursement_hote(recuperation, hote):
    """GL-23: the host was paid for a stay cancelled afterwards and no payout is coming to withhold it from."""
    r = _reservation(recuperation.reservation_id)
    with in_language(_langue(hote)):
        _envoyer('demande_remboursement_hote', t('paiements.email_host_refund_asked', reference=r.reference if r else ''),
                 [hote.email], {'prenom': hote.first_name, 'reference': r.reference if r else '',
                                'montant': _fcfa(recuperation.reste), 'motif': recuperation.motif,
                                'url_revenus': f"{settings.FRONTEND_URL}/hote/espace?onglet=revenus"})


def versements_en_retard(en_retard: int, echoues: int, url: str):
    """GL-11: once a day, how many partner payouts are late or failed (no amount, no name)."""
    destinataires = users.emails_admins_section('finances') or _admins()
    if not destinataires:
        logger.error('Versements en retard (%s) ou en échec (%s), aucun administrateur à prévenir', en_retard, echoues)
        return
    _envoyer('versements_en_retard', '[Kwa-Ba Finance] Versements aux partenaires à traiter', destinataires,
             {'en_retard': en_retard, 'echoues': echoues, 'url': url})
