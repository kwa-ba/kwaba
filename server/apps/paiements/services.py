"""Life cycle of a booking's money.

Collection: FedaPay (Mobile Money, Visa/Mastercard card) or PayPal (in euros).
Payouts to hosts: always FedaPay (Mobile Money).

    "pending" booking (dates held 30 min)
        → successful FedaPay payment → "confirmed" booking + payout scheduled (arrival + 24 h)
        → the worker (manage.py traiter_paiements) sends the payout to the host when due
    cancellation → refund of the traveller according to the scale, payout reduced or cancelled

Golden rule: never trust the browser nor the content of a webhook. The status of a
transaction is always read again from FedaPay before acting.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.users import api as users
from config import prelancement

from . import fedapay, grand_livre, host_payout_profile, payout_changes, paypal, tarifs, versements
from .models import PaiementModel, ProfilVersementModel, RemboursementModel, VersementModel
from .registre import PRODUITS
from shared.language.api import t

logger = logging.getLogger('apps.paiements')

MAX_TENTATIVES = 5
# Delay before a new try after a failure: 15 min, 30 min, 1 h, 2 h (then manual handling)
DELAI_NOUVEL_ESSAI = timedelta(minutes=15)


def _peut_reessayer(ligne) -> bool:
    if not ligne.tentatives:
        return True
    attente = DELAI_NOUVEL_ESSAI * (2 ** (ligne.tentatives - 1))
    return timezone.now() - ligne.mis_a_jour_le >= attente


class PaiementErreur(Exception):
    """Error whose message can be shown as is to the user."""


INDISPONIBLE = "Le paiement en ligne est momentanément indisponible : la réservation n'est pas possible pour l'instant. Réessayez un peu plus tard."


# Method chosen by the traveller → provider that collects
MOYENS = {
    'mobile_money': 'fedapay',
    'carte': 'fedapay',
    'paypal': 'paypal',
}


def delai_paiement() -> timedelta:
    """Time given to pay a booking, a transfer or a rental: their dates are held meanwhile."""
    return timedelta(minutes=settings.FEDAPAY['EXPIRATION_MINUTES'])


def fedapay_actif() -> bool:
    return bool(settings.FEDAPAY['SECRET_KEY'])


def paypal_actif() -> bool:
    # PayPal is not open at launch: offered only with the switch of the not-yet-open methods
    return bool(settings.PAYPAL['CLIENT_ID'] and settings.PAYPAL['CLIENT_SECRET']
                and settings.MODULES['paiements_non_ouverts'])


def moyens_actifs() -> list[str]:
    actifs = {'fedapay': fedapay_actif(), 'paypal': paypal_actif()}
    return [moyen for moyen, prestataire in MOYENS.items() if actifs[prestataire]]


def paiement_actif() -> bool:
    return fedapay_actif() or paypal_actif()


def reservation_possible() -> bool:
    """A booking is paid online; without a configured provider, only in development (PAIEMENT_HORS_LIGNE)."""
    return paiement_actif() or settings.PAIEMENT_HORS_LIGNE


# --- Encaissement ------------------------------------------------------------------------

def creer_paiement(*, type_objet: str, objet_id, montant: int, moyen: str, description: str, url_retour: str,
                   voyageur, payeur=None) -> str:
    """Creates the transaction at the provider for the object (booking, transfer, rental or donation) and returns
    the address of the payment page. `url_retour`: page of the site the traveller comes back to. `payeur`: someone
    else than the traveller pays (payment by a third party); `voyageur` is then that payer, for the provider."""
    # Backstop: the views already refuse in pre-launch mode, no payment may ever be created before the opening
    if prelancement.actif():
        raise PaiementErreur(prelancement.MESSAGE)
    if moyen not in moyens_actifs():
        raise PaiementErreur(t('paiements.method_unavailable'))
    cible = {f'{type_objet}_id': objet_id, 'payeur_id': payeur.pk if payeur else None}

    if MOYENS[moyen] == 'paypal':
        paiement = PaiementModel(**cible, montant=montant, prestataire='paypal', montant_eur=paypal.en_euros(montant))
        try:
            paiement.transaction_id, paiement.url_paiement = paypal.client().creer_commande(
                montant_eur=paiement.montant_eur, description=description, reference=str(paiement.id),
                url_retour=url_retour, url_annulation=f"{url_retour}?annule=1",
            )
        except paypal.PayPalErreur:
            logger.exception("Création de la commande PayPal impossible pour %s", objet_id)
            raise PaiementErreur(t('paiements.paypal_unavailable'))
        paiement.save()
        return paiement.url_paiement

    try:
        transaction_id, url = fedapay.client().creer_transaction(
            montant=montant, description=description, callback_url=url_retour,
            client={
                'firstname': voyageur.first_name or 'Voyageur',
                'lastname': voyageur.last_name or 'Kwa-Ba',
                'email': voyageur.email,
            },
        )
    except fedapay.FedaPayErreur:
        logger.exception("Création de la transaction impossible pour %s", objet_id)
        raise PaiementErreur(t('paiements.provider_unavailable'))
    PaiementModel.objects.create(**cible, montant=montant, transaction_id=transaction_id, url_paiement=url)
    return url


def synchroniser_paiement(paiement: PaiementModel) -> str:
    """Reads the transaction again at the provider and applies its status. Returns the up-to-date internal status."""
    if paiement.statut != 'en_attente' or not paiement.transaction_id:
        return paiement.statut
    if paiement.prestataire == 'paypal':
        return _synchroniser_paypal(paiement)
    try:
        donnees = fedapay.client().lire_transaction(paiement.transaction_id)
    except fedapay.FedaPayErreur:
        return paiement.statut

    nouveau = fedapay.STATUTS_TRANSACTION.get(str(donnees.get('status', '')).lower())
    if nouveau == 'reussi':
        _paiement_reussi(paiement.pk, donnees)
    elif nouveau:
        PaiementModel.objects.filter(pk=paiement.pk, statut='en_attente').update(statut=nouveau)
    paiement.refresh_from_db()
    return paiement.statut


def _montant_paypal_attendu(capture: dict, paiement: PaiementModel) -> bool:
    montant = capture.get('amount')
    if not montant or paiement.montant_eur is None:
        return True  # nothing to compare: the order was created by the server with this amount
    from decimal import Decimal, InvalidOperation
    try:
        return montant.get('currency_code') == 'EUR' and Decimal(str(montant.get('value'))) == paiement.montant_eur
    except InvalidOperation:
        return False


def _synchroniser_paypal(paiement: PaiementModel) -> str:
    """Order approved by the traveller (APPROVED) → it is captured; COMPLETED → successful payment."""
    try:
        api = paypal.client()
        commande = api.lire_commande(paiement.transaction_id)
        if commande.get('status') == 'APPROVED':
            commande = api.capturer(paiement.transaction_id)
    except paypal.PayPalErreur:
        return paiement.statut

    nouveau = paypal.STATUTS_COMMANDE.get(commande.get('status'))
    if nouveau == 'reussi':
        # An order completed is not the money received: its capture can wait for a review at PayPal (PENDING), then
        # be refused. Only a completed capture, of the amount asked for, confirms the payment; meanwhile the payment
        # stays pending and is read again at the next pass.
        capture = paypal.capture(commande)
        if capture.get('status') in ('DECLINED', 'FAILED'):
            nouveau = 'echoue'
        elif capture.get('status') != 'COMPLETED':
            return paiement.statut
        elif not _montant_paypal_attendu(capture, paiement):
            logger.error("Capture PayPal %s d'un autre montant que le paiement %s : à vérifier", capture.get('id'), paiement.pk)
            return paiement.statut
    if nouveau == 'reussi':
        PaiementModel.objects.filter(pk=paiement.pk).update(capture_id=paypal.id_capture(commande))
        _paiement_reussi(paiement.pk, {'mode': 'paypal'})
    elif nouveau:
        PaiementModel.objects.filter(pk=paiement.pk, statut='en_attente').update(statut=nouveau)
    paiement.refresh_from_db()
    return paiement.statut


def _telephone(donnees: dict) -> tuple[str, str]:
    """Charged number (used for refunds), when FedaPay provides it."""
    for source in (donnees.get('payment_method'), (donnees.get('customer') or {}).get('phone_number')):
        if isinstance(source, dict) and source.get('number'):
            return str(source['number']), str(source.get('country') or '')[:2].upper()
    return '', ''


def _paiement_reussi(paiement_id, donnees: dict):
    with transaction.atomic():
        paiement = PaiementModel.objects.select_for_update().get(pk=paiement_id)
        if paiement.statut == 'reussi':
            return  # already processed (webhook received twice, or webhook + browser check)

        paiement.statut = 'reussi'
        paiement.mode = str(donnees.get('mode') or '')[:40]
        if paiement.prestataire == 'fedapay':
            paiement.telephone, paiement.pays_telephone = _telephone(donnees)
        paiement.save()
        logger.info("Paiement reçu : %s FCFA pour %s", paiement.montant, paiement.reference)
        # Ledger: a refund decided by the product right now (paid twice, cancelled meanwhile) classifies this money
        paiement.nouvel_encaissement = True

        # The module of the paid object handles it (confirmation, refund if paid twice or cancelled meanwhile…)
        PRODUITS[paiement.type_objet].paiement_recu(paiement)


def planifier_versement_hote(reservation):
    """Payout to the host of a paid stay (arrival + 24 h), from the booking's frozen amounts."""
    montants = tarifs.montants_de(reservation)
    VersementModel.objects.update_or_create(
        reservation_id=reservation.id,
        defaults={
            'hote_id': tarifs._annonce(reservation)['host_id'],
            'montant_brut': montants.prix_nuits + montants.frais_menage,
            'commission': montants.commission_hote,
            'montant': montants.montant_hote,
            'date_prevue': tarifs.date_versement(reservation),
            'statut': 'planifie',
        },
    )


def _par_carte(paiement) -> bool:
    return paiement.description['moyen'] == 'carte' or 'card' in paiement.mode.lower()


def rembourser(paiement, montant: int, motif: str):
    """Schedules the refund of `montant` on this payment (then sent by the worker)."""
    if montant <= 0:
        return None
    logger.info("Remboursement de %s FCFA prévu pour %s : %s", montant, paiement.reference, motif)
    statut, erreur = 'a_envoyer', ''
    if paiement.prestataire == 'fedapay' and not paiement.telephone and not _par_carte(paiement):
        if paiement.payeur_id:
            # Paid by a third party: the money is theirs, the account is never asked to the traveller (who could give
            # their own). The administrators ask the payer, by email.
            statut, erreur = 'a_traiter', "Payé par un tiers, numéro débité inconnu : demander son compte Mobile Money au payeur."
        else:
            # Mobile Money: FedaPay does not give the charged number, it is asked to the traveller
            statut = 'attente_numero'
    with transaction.atomic():
        remboursement = RemboursementModel.objects.create(
            reservation_id=paiement.reservation_id, transfert_id=paiement.transfert_id, location_id=paiement.location_id,
            paiement=paiement, montant=montant, motif=motif, statut=statut, derniere_erreur=erreur,
        )
        # The money is owed to the traveller from now on (ledger, T05)
        grand_livre.du_au_voyageur(remboursement)
        # An invoiced sale given back is neutralised by a credit note quoting the invoice (GL-8), never deleted
        from apps.documents import api as documents  # local import: documents loads the paid products
        documents.regulariser_avoirs(paiement.type_objet, remboursement.objet_id, motif=motif)
    return remboursement


def indiquer_numero_remboursement(type_objet: str, objet_id, pays: str, operateur: str, numero: str) -> int:
    """Saves the traveller's Mobile Money account on the pending refunds of the object
    (booking, transfer or rental). Returns their number."""
    # Never the refund of a payment made by a third party: its money goes back to the payer
    return RemboursementModel.objects.filter(**{f'{type_objet}_id': objet_id}, statut='attente_numero',
                                             paiement__payeur_id__isnull=True).update(
        pays=pays, operateur=operateur, numero=numero, statut='a_envoyer', derniere_erreur='',
    )


# --- Annulation --------------------------------------------------------------------------

def annuler_paiement_reservation(reservation, par: str) -> int:
    """Money of a cancelled stay: the traveller's refund according to the scale, the host's payout reduced or
    cancelled. `par`: voyageur, hote or plateforme. Returns the amount refunded (0 if never paid)."""
    paiement = PaiementModel.objects.filter(reservation_id=reservation.id, statut='reussi').order_by('cree_le').first()
    if not paiement:
        return 0
    montants = tarifs.montants_de(reservation)
    if par == 'voyageur':
        bareme = tarifs.bareme_voyageur(montants, reservation)
        motif = "Annulation par le voyageur"
    else:
        bareme = tarifs.full_refund(montants)
        motif = "Annulation par l'hôte" if par == 'hote' else "Annulation par Kwa-Ba"

    versement = VersementModel.objects.select_for_update().filter(reservation_id=reservation.id).first()
    if versement and versement.statut in ('planifie', 'echoue'):
        # What it withheld for an older recovery goes back to it, withheld again on the payout that really leaves
        versements.liberer_retenues(versement)
        if bareme.nuits_retenues:
            versement.montant_brut = bareme.nuits_retenues
            versement.commission = bareme.commission_hote
            versement.montant = bareme.montant_hote
            versement.statut = 'planifie'
        else:
            versement.statut = 'annule'
        versement.save()
    elif versement and versement.statut in ('en_cours', 'envoye'):
        # Paid (or being paid) before the cancellation: the host's next payouts give it back (GL-23, FF-04)
        versements.ouvrir_recuperation(versement, bareme.montant_hote if bareme.nuits_retenues else 0,
                                       motif=f"{motif} après le versement ({reservation.reference})")

    # Ledger: what is given back leaves the host's money and the fees, then is owed to the traveller (rembourser)
    grand_livre.annulation_sejour(reservation, paiement, bareme,
                                  commission_constatee=bool(getattr(reservation, 'commission_constatee_le', None)))
    rembourser(paiement, bareme.rembourse_voyageur, motif)
    return bareme.rembourse_voyageur


# --- Payouts and refunds (worker) -----------------------------------------------

def _client_payout(utilisateur, numero: str, pays: str, titulaire: str = '') -> dict:
    prenom, _, nom = (titulaire or '').strip().partition(' ')
    return {
        'firstname': prenom or utilisateur.first_name or 'Client',
        'lastname': nom or utilisateur.last_name or 'Kwa-Ba',
        'email': utilisateur.email,
        'phone_number': {'number': numero, 'country': pays.lower()},
    }


def _reserver(modele, pk, de: str) -> bool:
    """Takes hold of a row (avoids a double sending if two workers run)."""
    return modele.objects.filter(pk=pk, statut=de).update(statut='en_cours') == 1


def _still_in_progress(line) -> bool:
    """Locks the row and reads it again, once the provider has answered: another process may have settled it, or sent a
    new payout, in the meantime. The answer read then no longer concerns it. Inside a transaction."""
    payout_id = line.payout_id
    line.refresh_from_db(from_queryset=type(line).objects.select_for_update())
    return line.statut == 'en_cours' and line.payout_id == payout_id


def _lancer_payout(ligne, *, mode: str, client: dict, compte: dict | None = None):
    """Creates the row's payout if it has none yet, then starts it.

    The payout id is saved before the start: if FedaPay's answer to the start is lost, the next try reads this payout
    again instead of creating a second one, which would pay twice. A payout never started has paid nothing: it is
    started again, or replaced when the account it was made for (`compte`, fields of the row) has changed since.
    """
    api = fedapay.client()
    if ligne.payout_id:
        statut = str(api.lire_versement(ligne.payout_id).get('status', '')).lower()
        if statut == fedapay.PAYOUT_NON_LANCE:
            if all(getattr(ligne, champ) == valeur for champ, valeur in (compte or {}).items()):
                api.lancer_payout(ligne.payout_id)
                return
        elif fedapay.STATUTS_PAYOUT.get(statut) != 'echoue':
            return  # already started: its outcome comes through the synchronisation
    ligne.payout_id = api.creer_payout(montant=ligne.montant, mode=mode, client=client)
    for champ, valeur in (compte or {}).items():
        setattr(ligne, champ, valeur)
    ligne.save(update_fields=['payout_id', *(compte or {})])
    api.lancer_payout(ligne.payout_id)


def envoyer_payout(ligne, *, mode: str, numero: str, pays: str, email: str, titulaire: str) -> bool:
    """Sends a Mobile Money payout for a scheduled row (payout to a host or to a driver).

    The row must have the fields statut, tentatives, payout_id, mode, numero, derniere_erreur.
    Returns True if FedaPay accepted the sending.
    """
    if not _peut_reessayer(ligne) or not _reserver(type(ligne), ligne.pk, 'planifie'):
        return False
    ligne.refresh_from_db()  # its amount may have changed since the worker listed the payouts due
    prenom, _, nom = titulaire.strip().partition(' ')
    ligne.tentatives += 1
    try:
        _lancer_payout(ligne, mode=mode, compte={'mode': mode, 'numero': numero}, client={
            'firstname': prenom or 'Client', 'lastname': nom or 'Kwa-Ba', 'email': email,
            'phone_number': {'number': numero, 'country': pays.lower()},
        })
        ligne.statut, ligne.derniere_erreur = 'en_cours', ''
    except fedapay.FedaPayErreur as exc:
        ligne.derniere_erreur = str(exc)
        ligne.statut = 'echoue' if ligne.tentatives >= MAX_TENTATIVES else 'planifie'
    ligne.save()
    return ligne.statut == 'en_cours'


def synchroniser_payout(ligne):
    """Reads again from FedaPay the status of an ongoing payout (host or driver)."""
    try:
        donnees = fedapay.client().lire_versement(ligne.payout_id)
    except fedapay.FedaPayErreur:
        return
    statut = fedapay.STATUTS_PAYOUT.get(str(donnees.get('status', '')).lower())
    if statut is None:
        return
    with transaction.atomic():
        if not _still_in_progress(ligne):
            return
        if statut == 'envoye':
            ligne.statut, ligne.envoye_le = 'envoye', timezone.now()
            logger.info("Versement de %s FCFA envoyé (%s)", ligne.montant, ligne.pk)
        else:
            ligne.derniere_erreur = str(donnees.get('last_error_code') or 'Versement refusé par FedaPay')
            ligne.statut = 'echoue' if ligne.tentatives >= MAX_TENTATIVES else 'planifie'
            # Its stay was cancelled meanwhile: nothing was paid, nothing to recover, never sent again in full
            if isinstance(ligne, VersementModel) and versements.versement_echoue_apres_annulation(ligne):
                return
        ligne.save()
        if statut == 'envoye' and isinstance(ligne, VersementModel):
            paiement = PaiementModel.objects.filter(reservation_id=ligne.reservation_id, statut='reussi').order_by(
                'cree_le').first()
            if paiement:
                grand_livre.versement_hote_envoye(ligne, paiement)


COMPTE_DESACTIVE = "Compte de l'hôte désactivé : versement suspendu tant que le compte n'est pas réactivé."


EN_ATTENTE_VALIDATION = "En attente de la double validation : deux personnes doivent l'accepter (Finance → Validations)."
REFUSE_EN_VALIDATION = "Refusé en double validation : à reprendre avec l'équipe finance."


def _versement_autorise(versement) -> bool:
    """A payout from the threshold leaves only once two people have approved it (GL-10); the worker asks for it once
    and waits. Below the threshold, or without a threshold decided, it leaves as before."""
    from apps.finance import api as finance  # local import: finance is read at the worker's pass only

    if not finance.validation_requise(versement.montant):
        return True
    statut = finance.statut_validation('versement_hote', 'versement', versement.pk)
    if statut == 'executee':
        return True
    if statut is None:
        nom = versement.hote.get_full_name() if versement.hote else ''
        finance.demander_validation('versement_hote', objet_type='versement', objet_id=versement.pk,
                                    montant=versement.montant, motif=f"Versement automatique à l'hôte {nom}".strip(),
                                    donnees={'versement_id': str(versement.pk), 'beneficiaire': nom,
                                             'reservation_id': str(versement.reservation_id)})
    erreur = REFUSE_EN_VALIDATION if statut in ('refusee', 'echouee') else EN_ATTENTE_VALIDATION
    if versement.derniere_erreur != erreur:
        versement.derniere_erreur = erreur
        versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    return False


def autoriser_versement(donnees: dict) -> str:
    """Approval of a payout by two people: it leaves at the worker's next pass."""
    versement = VersementModel.objects.get(pk=donnees['versement_id'])
    if versement.statut not in ('planifie', 'echoue'):
        raise PaiementErreur(f"Ce versement n'est plus à envoyer ({versement.get_statut_display()}).")
    versement.derniere_erreur = ''
    versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    return f"Versement de {versement.montant} F CFA autorisé : il part au prochain passage du worker des paiements."


def envoyer_versements_dus() -> int:
    if not fedapay_actif():
        return 0  # payouts to hosts go through FedaPay
    envoyes = 0
    from apps.reservations import api as reservations  # local import: reservations depends on paiements

    dus = users.attacher(VersementModel.objects.filter(statut='planifie', date_prevue__lte=timezone.now()), 'hote')
    confirmees = reservations.ids_confirmees(v.reservation_id for v in dus)
    for versement in [v for v in dus if v.reservation_id in confirmees][:50]:
        if not (versement.hote and versement.hote.is_active):
            # Account closed or banned: the payout waits, and leaves by itself if an administrator reactivates the account
            if versement.derniere_erreur != COMPTE_DESACTIVE:
                versement.derniere_erreur = COMPTE_DESACTIVE
                versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
            continue
        if not _versement_autorise(versement):
            continue
        profil = ProfilVersementModel.objects.filter(hote_id=versement.hote_id).first()
        if not profil:
            if not versement.derniere_erreur:
                versement.derniere_erreur = "L'hôte n'a pas encore indiqué où recevoir son argent."
                versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
            continue
        if payout_changes.holds_payout(versement, host_payout_profile.HOST, versement.hote_id):
            continue
        # What the host still owes on a stay cancelled after its payout is withheld first (GL-23)
        if not versements.retenir(versement):
            continue
        envoyes += envoyer_payout(
            versement, mode=profil.operateur, numero=profil.numero, pays=profil.pays,
            email=versement.hote.email, titulaire=profil.titulaire or versement.hote.get_full_name(),
        )
    return envoyes


def synchroniser_versement(versement: VersementModel):
    synchroniser_payout(versement)


def envoyer_remboursements() -> int:
    envoyes = 0
    for remboursement in RemboursementModel.objects.filter(statut='a_envoyer').select_related('paiement')[:50]:
        if not _peut_reessayer(remboursement):
            continue
        paiement = remboursement.paiement
        if paiement.prestataire == 'paypal':
            envoyes += _rembourser_paypal(remboursement)
            continue
        # Account given by the traveller, otherwise charged number if known
        if remboursement.numero:
            mode, numero, pays = remboursement.operateur, remboursement.numero, remboursement.pays
        else:
            mode, numero, pays = paiement.mode, paiement.telephone, paiement.pays_telephone
        if not (mode and numero) or not fedapay_actif():
            # Bank card: manual refund from the FedaPay dashboard
            remboursement.statut = 'a_traiter'
            remboursement.derniere_erreur = "Paiement par carte ou compte inconnu : rembourser depuis le tableau de bord FedaPay."
            remboursement.save()
            continue
        if not _reserver(RemboursementModel, remboursement.pk, 'a_envoyer'):
            continue
        remboursement.tentatives += 1
        try:
            _lancer_payout(remboursement, mode=mode, client=_client_payout(remboursement.payeur, numero, pays))
            remboursement.statut, remboursement.derniere_erreur = 'en_cours', ''
            envoyes += 1
        except fedapay.FedaPayErreur as exc:
            remboursement.derniere_erreur = str(exc)
            remboursement.statut = 'a_traiter' if remboursement.tentatives >= MAX_TENTATIVES else 'a_envoyer'
        remboursement.save()
    return envoyes


def _rembourser_paypal(remboursement: RemboursementModel) -> int:
    """Refund to the traveller's card or PayPal account, pro rata in euros."""
    paiement = remboursement.paiement
    if not paiement.capture_id or not paypal_actif():
        remboursement.statut = 'a_traiter'
        remboursement.derniere_erreur = "Encaissement PayPal introuvable : rembourser depuis le compte PayPal."
        remboursement.save()
        return 0
    if not _reserver(RemboursementModel, remboursement.pk, 'a_envoyer'):
        return 0
    plafond = paiement.montant_eur or paypal.en_euros(paiement.montant)
    montant_eur = min(paypal.en_euros(remboursement.montant), plafond)
    remboursement.tentatives += 1
    try:
        reponse = paypal.client().rembourser(paiement.capture_id, montant_eur, reference=str(remboursement.id))
        remboursement.payout_id = reponse.get('id', '')
        if reponse.get('status') == 'COMPLETED':
            remboursement.statut, remboursement.envoye_le = 'envoye', timezone.now()
        else:
            remboursement.statut = 'en_cours'
        remboursement.derniere_erreur = ''
    except paypal.PayPalErreur as exc:
        remboursement.derniere_erreur = str(exc)
        remboursement.statut = 'a_traiter' if remboursement.tentatives >= MAX_TENTATIVES else 'a_envoyer'
    with transaction.atomic():
        remboursement.save()
        if remboursement.statut == 'envoye':
            grand_livre.remboursement_envoye(remboursement)
    return 1 if remboursement.statut in ('en_cours', 'envoye') else 0


def synchroniser_remboursement(remboursement: RemboursementModel):
    try:
        if remboursement.paiement.prestataire == 'paypal':
            statut, erreur = _statut_remboursement_paypal(remboursement)
        else:
            statut, erreur = _statut_remboursement_fedapay(remboursement)
    except (paypal.PayPalErreur, fedapay.FedaPayErreur):
        return
    if statut is None:
        return
    with transaction.atomic():
        if not _still_in_progress(remboursement):
            return
        if statut == 'envoye':
            remboursement.statut, remboursement.envoye_le = 'envoye', timezone.now()
        else:
            remboursement.statut, remboursement.derniere_erreur = 'a_traiter', erreur
        remboursement.save()
        if statut == 'envoye':
            grand_livre.remboursement_envoye(remboursement)


def _statut_remboursement_paypal(remboursement: RemboursementModel) -> tuple[str | None, str]:
    """(envoye, echoue or None while it is not settled, error to show)."""
    statut = paypal.client().lire_remboursement(remboursement.payout_id).get('status')
    interne = {'COMPLETED': 'envoye', 'FAILED': 'echoue', 'CANCELLED': 'echoue'}.get(statut)
    return interne, f"Remboursement PayPal {statut}"


def _statut_remboursement_fedapay(remboursement: RemboursementModel) -> tuple[str | None, str]:
    donnees = fedapay.client().lire_versement(remboursement.payout_id)
    interne = fedapay.STATUTS_PAYOUT.get(str(donnees.get('status', '')).lower())
    return interne, str(donnees.get('last_error_code') or 'Remboursement refusé par FedaPay')


def passe() -> dict:
    """One pass of the worker. Also catches up on lost webhooks (and their absence locally)."""
    recents = PaiementModel.objects.filter(statut='en_attente', cree_le__gte=timezone.now() - timedelta(hours=2))[:50]
    for paiement in recents:
        synchroniser_paiement(paiement)
    for versement in VersementModel.objects.filter(statut='en_cours').exclude(payout_id='')[:50]:
        synchroniser_versement(versement)
    for remboursement in RemboursementModel.objects.filter(statut='en_cours').exclude(payout_id='').select_related('paiement')[:50]:
        synchroniser_remboursement(remboursement)
    from . import notifications  # local import: notifications imports the models and the rates

    from . import damage_payouts  # local import: damage_payouts sends through this module

    stats = {
        # Before the payouts: a number whose delay is over serves in this same pass (ADR-056)
        'changements_numero': payout_changes.apply_due_changes(),
        'versements_envoyes': envoyer_versements_dus(),
        'remboursements_envoyes': envoyer_remboursements(),
        **damage_payouts.passe(),
    }
    for produit in PRODUITS.values():
        if produit.passe:
            stats.update(produit.passe())
    try:
        # Late or failed partner payouts: the finance team is told once a day (GL-11)
        stats['versements_en_retard'] = versements.alerter_retards()
    except Exception:
        logger.exception('Alerte des versements en retard en échec')
    from . import relances
    # After the expiries: the "cancelled for lack of payment" email goes in the same pass
    stats['relances'] = relances.envoyer_relances()
    stats['emails'] = notifications.envoyer_notifications()
    from . import rapprochement  # local import: the reconciliation reads the models and the ledger writer
    try:
        # Once a day: the finished days reconciled with FedaPay (GL-12); never blocks the payments
        stats['jours_rapproches'] = rapprochement.importer_si_du()
    except Exception:
        logger.exception('Rapprochement FedaPay en échec')
    from apps.finance import api as finance  # local import: finance is read at the worker's pass only
    try:
        # The allocations of the finished months to the guarantee fund (GL-17), once an hour at most
        stats['dotations_fonds_garantie'] = finance.doter_fonds_garantie_si_du()
    except Exception:
        logger.exception('Dotation du fonds de garantie en échec')
    try:
        # Service fees of the stays not started yet, outside the result of the finished months (ADR-034)
        stats['cut_off'] = finance.regulariser_cut_off_si_du()
    except Exception:
        logger.exception('Cut-off des frais de service en échec')
    try:
        # Monthly amortisation of the Solution, for the finished months (ADR-037)
        stats['amortissement'] = finance.amortir_si_du()
    except Exception:
        logger.exception('Amortissement de la Solution en échec')
    return {k: v for k, v in stats.items() if v}


def traiter_evenement(evenement: dict):
    """FedaPay webhook: only the id is used, then the object is read again from FedaPay."""
    nom = str(evenement.get('name', ''))
    identifiant = str((evenement.get('entity') or {}).get('id', ''))
    if not identifiant:
        return
    if nom.startswith('transaction.'):
        paiement = PaiementModel.objects.filter(transaction_id=identifiant).first()
        if paiement:
            synchroniser_paiement(paiement)
    elif nom.startswith('payout.'):
        for versement in VersementModel.objects.filter(payout_id=identifiant, statut='en_cours'):
            synchroniser_versement(versement)
        for produit in PRODUITS.values():
            for versement in (produit.versements(identifiant) if produit.versements else []):
                synchroniser_payout(versement)
        for remboursement in RemboursementModel.objects.filter(payout_id=identifiant, statut='en_cours'):
            synchroniser_remboursement(remboursement)
