"""Life cycle of an airport transfer.

    transfer booking → "en_attente_paiement" (30 min to pay)
        → payment received → "confirme": the administrators are notified to assign a driver
        → driver assigned (admin) → "chauffeur_assigne": the traveller receives their contact details
          and the driver's payout is scheduled (arrival + 24 h)
        → the worker pays the driver and sets the transfer to "termine"
    cancellation by the traveller: full refund until 24 h before arrival, nothing afterwards
    cancellation by Kwa-Ba (no driver available…): full refund
"""
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.legal import api as legal
from apps.mobilite import api as mobilite
from apps.paiements import api as paiements

from . import driver_payout_account, event_return_rides, tarifs, trips
from .cancellation import CancellationTerms
from .exceptions import TransfertErreur
from .models import (
    AeroportModel, ChauffeurModel, PrixVehiculeTransfertModel, TarifTransfertModel, TransfertModel, TripType,
    VersementChauffeurModel, VersementProprietaireTransfertModel,
)
from shared.language.api import t

PAYS_KWABA = 'TG'  # transfers abroad need a cleared driver (T-H15)
logger = logging.getLogger('apps.transferts')


def heure_locale(aeroport: AeroportModel, arrivee_naive: datetime) -> datetime:
    """Time typed by the traveller (local time of the airport) → timezone-aware datetime."""
    return arrivee_naive.replace(tzinfo=ZoneInfo(aeroport.fuseau))


def devis(aeroport: AeroportModel, arrivee: datetime, passagers: int, bagages: int,
          zone: str = tarifs.GREATER_LOME) -> list[dict]:
    """Vehicle options with their price, for a given arrival (timezone-aware datetime) and arrival zone (F-04): none
    when the zone is not open from this airport; a range without price is not offered."""
    if not tarifs.zone_ouverte(aeroport, zone):
        return []
    options = []
    for tarif in TarifTransfertModel.objects.filter(aeroport=aeroport, zone=zone, actif=True):
        cat = tarifs.vehicle(tarif.categorie)
        prix = tarifs.calculer(tarif.prix)
        motif = tarifs.capacite_suffisante(tarif.categorie, passagers, bagages)
        options.append({
            'categorie': tarif.categorie, 'nom': cat['nom'], 'description': cat['description'],
            'passagers': cat['passagers'], 'bagages': cat['bagages'],
            'prix': prix.prix, 'disponible': motif is None, 'motif': motif or '',
        })
    return sorted(options, key=lambda o: o['prix'])


def creer(*, voyageur, aeroport: AeroportModel, arrivee: datetime, categorie: str, passagers: int, bagages: int,
          zone: str = tarifs.GREATER_LOME, night_bonus: int = 0, **champs) -> TransfertModel:
    if arrivee - timezone.now() < tarifs.DELAI_MIN_RESERVATION:
        heures = int(tarifs.DELAI_MIN_RESERVATION.total_seconds() // 3600)
        raise TransfertErreur(t('transferts.book_hours_before', hours=heures))
    if not tarifs.zone_ouverte(aeroport, zone):
        raise TransfertErreur(t('transferts.zone_closed'))
    tarif = TarifTransfertModel.objects.filter(aeroport=aeroport, zone=zone, categorie=categorie, actif=True).first()
    if not tarif:
        raise TransfertErreur(t('transferts.vehicle_not_at_airport'))
    motif = tarifs.capacite_suffisante(categorie, passagers, bagages)
    if motif:
        raise TransfertErreur(t('transferts.vehicle_unsuitable', reason=motif))

    if not paiements.reservation_possible():
        raise TransfertErreur(paiements.INDISPONIBLE)
    prix = tarifs.calculer(tarif.prix)
    en_ligne = paiements.paiement_actif()
    etranger = (aeroport.pays or 'TG').upper() != PAYS_KWABA
    # The amount is frozen at the booking (F-04): a price changed later never changes this transfer
    snapshot = {'zone': zone, 'prix_reference': tarif.prix, 'commission_pct': float(tarifs.commission_chauffeur() * 100),
                'part_chauffeur_zone': None if etranger else tarifs.part_chauffeur_zone(zone)}
    return TransfertModel.objects.create(
        voyageur_id=voyageur.pk, aeroport=aeroport, arrivee=arrivee, categorie=categorie, passagers=passagers,
        bagages=bagages, prix=prix.prix + night_bonus, night_bonus=night_bonus, commission=prix.commission, zone=zone, tarifs_snapshot=snapshot,
        code_fin=mobilite.code_fin(),
        statut='en_attente_paiement' if en_ligne else 'confirme',
        # Abroad, an agent sets the driver's board and lodging before the payment (F-08): no payment deadline yet
        expire_le=timezone.now() + paiements.delai_paiement() if en_ligne and not etranger else None,
        # Terms of sale the traveller accepts now (CGV art. 23.1)
        terms_of_sale_version_id=legal.version_in_force_id(legal.TERMS_OF_SALE),
        **champs,
    )


def fixer_logement(transfert: TransfertModel, *, nuitees: int, montant: int) -> TransfertModel:
    """Abroad (R7, F-08): the agent sets the driver's nights and board and lodging before the payment. The amount is
    added to the price paid by the traveller and goes in full to the driver; Kwa-Ba's commission does not change."""
    with transaction.atomic():
        transfert = TransfertModel.objects.select_for_update().get(pk=transfert.pk)
        if not transfrontalier(transfert):
            raise TransfertErreur("Le logement et les repas se fixent pour un trajet vers ou depuis l'étranger seulement.")
        if transfert.statut != 'en_attente_paiement':
            raise TransfertErreur("Le logement et les repas se fixent avant le paiement du voyageur.")
        nuitees, montant = max(0, int(nuitees)), max(0, int(montant))
        base = transfert.prix - transfert.logement_repas
        transfert.prix, transfert.logement_repas, transfert.nuitees = base + montant, montant, nuitees
        transfert.logement_fixe = True
        transfert.expire_le = timezone.now() + paiements.delai_paiement()
        transfert.tarifs_snapshot = {**(transfert.tarifs_snapshot or {}), 'logement_repas': montant, 'nuitees': nuitees}
        transfert.save(update_fields=['prix', 'logement_repas', 'nuitees', 'logement_fixe', 'expire_le',
                                      'tarifs_snapshot'])
    return transfert


def demarrer_paiement(transfert: TransfertModel, moyen: str, *, to_app: bool = False) -> str:
    """`to_app`: started from the mobile app, which the provider sends back to (ADR-041)."""
    if transfert.statut != 'en_attente_paiement':
        raise paiements.PaiementErreur(t('transferts.not_awaiting_payment'))
    if transfrontalier(transfert) and not transfert.logement_fixe:
        raise paiements.PaiementErreur(t('transferts.lodging_to_set'))
    if trips.is_event_return(transfert) and not event_return_rides.is_event_open(transfert):
        raise paiements.PaiementErreur(t('transferts.return_not_offered'))
    if transfert.expire_le and transfert.expire_le <= timezone.now():
        raise paiements.PaiementErreur(t('transferts.payment_time_over'))
    if transfert.moyen != moyen:
        transfert.moyen = moyen
        transfert.save(update_fields=['moyen'])
    return paiements.creer_paiement(
        type_objet='transfert', objet_id=transfert.id, montant=transfert.prix, moyen=moyen, voyageur=transfert.voyageur,
        pay_before=transfert.expire_le,
        description=f"Kwa-Ba {transfert.reference}, {trips.checkout_label(transfert)}",
        url_retour=paiements.return_address(f"/transfert/{transfert.id}", to_app=to_app),
    )


def paiement_recu(paiement):
    """Called by apps.paiements, in its transaction, when a transfer payment succeeds."""
    transfert = TransfertModel.objects.select_for_update().get(pk=paiement.transfert_id)
    if paiements.autre_paiement_reussi('transfert', transfert.pk, paiement):
        paiements.rembourser(paiement, paiement.montant, "Paiement reçu en double")
        return
    if transfert.statut == 'annule' and transfert.annule_par != 'expiration':
        paiements.rembourser(paiement, paiement.montant, "Transfert annulé avant la confirmation du paiement")
        return
    refusal = event_return_rides.link_to_event(transfert) if trips.is_event_return(transfert) else None
    if refusal:
        paiements.rembourser(paiement, paiement.montant, refusal)
        if transfert.statut != 'annule':
            transfert.statut, transfert.annule_par, transfert.annule_le = 'annule', 'plateforme', timezone.now()
            transfert.save(update_fields=['statut', 'annule_par', 'annule_le'])
        return
    transfert.statut, transfert.expire_le = 'confirme', None
    transfert.annule_par, transfert.annule_le = '', None
    transfert.save(update_fields=['statut', 'expire_le', 'annule_par', 'annule_le'])
    logger.info("Transfert %s payé : chauffeur à attribuer", transfert.reference)


def chauffeurs_disponibles(transfert: TransfertModel):
    """Active drivers of this airport, published by the mobility workflow (record checked, contract B5 signed: T-H7),
    with a large enough vehicle. From an airport abroad (T-H15): only a driver cleared for that country, whose vehicle
    record is insured there."""
    adaptees = tarifs.gammes_assez_grandes(transfert.categorie)
    # Without a profile photo validated by the team, a driver receives no ride (decision of 19 November 2026)
    # One of the ranges they drive is large enough (the main one, or another listed on their record)
    gamme_adaptee = Q(categorie__in=adaptees)
    for code in adaptees:
        gamme_adaptee |= Q(gammes__contains=[code])
    qs = (ChauffeurModel.objects.filter(gamme_adaptee, actif=True, photo_validee=True, aeroports=transfert.aeroport)
          .exclude(pk__in=mobilite.hors_ligne('chauffeur')))
    pays = transfert.aeroport.pays
    if pays and pays.upper() != PAYS_KWABA:
        habilites = [c.pk for c in qs.filter(pk__in=mobilite.habilites(pays))
                     if mobilite.assurance_couvre(c.vehicule_id, pays)]
        qs = qs.filter(pk__in=habilites)
    return qs


def transfrontalier(transfert: TransfertModel) -> bool:
    pays = transfert.aeroport.pays
    return bool(pays) and pays.upper() != PAYS_KWABA


def prix_vehicule(vehicule_id, aeroport, zone: str) -> int | None:
    """The owner's price of this vehicle for this route (T-H25, F-06), or None: the fare of the booked range."""
    if not vehicule_id:
        return None
    return PrixVehiculeTransfertModel.objects.filter(vehicule_id=vehicule_id, aeroport=aeroport, zone=zone).values_list(
        'prix', flat=True).first()


def repartition(transfert: TransfertModel, chauffeur: ChauffeurModel, *, jours: int = 1,
                nuitees: int = 0) -> tarifs.Repartition:
    """How the price of this transfer would be split if this driver (and their vehicle) drove it (T-H14)."""
    return tarifs.repartir(transfert.prix,
                           prix_vehicule=prix_vehicule(chauffeur.vehicule_id, transfert.aeroport, transfert.zone),
                           vehicule_lie=bool(chauffeur.vehicule_id), transfrontalier=transfrontalier(transfert),
                           excellence=chauffeur.excellence, jours=jours, nuitees=nuitees, zone=transfert.zone,
                           logement_repas=transfert.logement_repas, night_bonus=transfert.night_bonus)


def assigner_chauffeur(transfert: TransfertModel, chauffeur: ChauffeurModel, *, jours: int | None = None,
                       nuitees: int | None = None):
    """Assigns (or changes) the driver, freezes the split of the price by role (T-H14) and schedules the payouts: the
    driver's pay, and the owner's income on a line of its own when the driver drives a vehicle record."""
    from apps.locations import api as locations  # local import: the vehicles are in the module locations

    with transaction.atomic():
        transfert = TransfertModel.objects.select_for_update().get(pk=transfert.pk)
        if transfert.statut not in ('confirme', 'chauffeur_assigne'):
            raise TransfertErreur("Un chauffeur ne peut être attribué qu'à un transfert payé et non annulé.")
        if not chauffeur.photo_validee:
            raise TransfertErreur("Ce chauffeur n'a pas de photo validée : il ne peut pas recevoir de course.")
        jours = transfert.jours_mission if jours is None else max(1, int(jours))
        nuitees = transfert.nuitees if nuitees is None else max(0, int(nuitees))
        try:
            r = repartition(transfert, chauffeur, jours=jours, nuitees=nuitees)
        except tarifs.RepartitionImpossible as exc:
            raise TransfertErreur(str(exc)) from exc
        vehicule = locations.vehicule(chauffeur.vehicule_id) if chauffeur.vehicule_id else None
        changement = transfert.chauffeur_id not in (None, chauffeur.pk)
        transfert.chauffeur, transfert.statut = chauffeur, 'chauffeur_assigne'
        transfert.vehicule_id = chauffeur.vehicule_id
        transfert.proprietaire_id = vehicule['proprietaire_id'] if vehicule else None
        transfert.prix_vehicule = prix_vehicule(chauffeur.vehicule_id, transfert.aeroport, transfert.zone)
        transfert.commission, transfert.part_chauffeur = r.commission, r.part_chauffeur
        transfert.part_proprietaire, transfert.jours_mission, transfert.nuitees = r.part_proprietaire, jours, nuitees
        if changement:
            # The traveller receives the new driver's contact details, and the driver the ride details
            transfert.chauffeur_notifie = transfert.course_envoyee_chauffeur = False
        transfert.save(update_fields=['chauffeur', 'statut', 'chauffeur_notifie', 'course_envoyee_chauffeur',
                                      'vehicule_id', 'proprietaire_id', 'prix_vehicule', 'commission', 'part_chauffeur',
                                      'part_proprietaire', 'jours_mission', 'nuitees'])
        date_prevue = transfert.arrivee + tarifs.DELAI_VERSEMENT
        VersementChauffeurModel.objects.update_or_create(
            transfert=transfert,
            defaults={
                'chauffeur': chauffeur, 'montant_brut': transfert.prix, 'commission': transfert.prix - r.part_chauffeur,
                'montant': r.part_chauffeur, 'date_prevue': date_prevue, 'statut': 'planifie',
            },
        )
        if r.part_proprietaire and transfert.proprietaire_id:
            VersementProprietaireTransfertModel.objects.update_or_create(
                transfert=transfert,
                defaults={'proprietaire_id': transfert.proprietaire_id, 'montant_brut': transfert.prix,
                          'commission': transfert.prix - r.part_proprietaire, 'montant': r.part_proprietaire,
                          'date_prevue': date_prevue, 'statut': 'planifie'},
            )
        else:
            VersementProprietaireTransfertModel.objects.filter(transfert=transfert, statut__in=('planifie', 'echoue')).delete()
    logger.info("Chauffeur %s attribué au transfert %s", chauffeur.pk, transfert.reference)


def _cancellation_terms(transfert: TransfertModel, par: str) -> CancellationTerms:
    if trips.is_event_return(transfert):
        return event_return_rides.cancellation_terms(transfert, par)
    # Less than 24 h before arrival: the driver is already on the way, they are still paid
    refunded = par != 'voyageur' or transfert.arrivee - timezone.now() > tarifs.DELAI_ANNULATION_GRATUITE
    return CancellationTerms(
        refund=transfert.prix if refunded else 0, driver_paid=not refunded,
        reason="Annulation par le voyageur" if par == 'voyageur' else "Annulation par Kwa-Ba")


def annuler(transfert: TransfertModel, par: str, terms: CancellationTerms | None = None) -> int:
    """Cancels the transfer; returns the amount refunded to the traveller. `terms`: already decided by the ticketing
    module for a return from an event, else the usual rules."""
    with transaction.atomic():
        transfert = TransfertModel.objects.select_for_update().get(pk=transfert.pk)
        if transfert.statut in ('annule', 'termine'):
            raise TransfertErreur(t('transferts.cannot_cancel'))
        if par == 'voyageur' and transfert.arrivee <= timezone.now():
            raise TransfertErreur(t('transferts.return_cannot_cancel_departed' if trips.is_event_return(transfert)
                                    else 'transferts.cannot_cancel_arrival_passed'))

        rembourse = 0
        if paiements.paiement_reussi('transfert', transfert.pk):
            terms = terms or _cancellation_terms(transfert, par)
            rembourse = terms.refund
            if not terms.driver_paid:
                VersementChauffeurModel.objects.filter(transfert=transfert, statut__in=('planifie', 'echoue')).update(
                    statut='annule',
                )
                VersementProprietaireTransfertModel.objects.filter(
                    transfert=transfert, statut__in=('planifie', 'echoue')).update(statut='annule')
            paiements.rembourser_en_partie('transfert', transfert.pk, rembourse, terms.reason)

        transfert.statut, transfert.annule_par, transfert.annule_le = 'annule', par, timezone.now()
        transfert.save(update_fields=['statut', 'annule_par', 'annule_le'])
        return rembourse


# --- Worker ------------------------------------------------------------------------------

def expirer() -> int:
    expires = 0
    maintenant = timezone.now()
    for transfert in TransfertModel.objects.filter(statut='en_attente_paiement', expire_le__lte=maintenant):
        paiements.synchroniser_paiements_en_attente('transfert', transfert.pk)
        expires += TransfertModel.objects.filter(pk=transfert.pk, statut='en_attente_paiement').update(
            statut='annule', annule_par='expiration', annule_le=maintenant,
        )
    return expires


# --- End of the ride (F-12, decision 16) -------------------------------------------------------------------------

def _liberer_versements(transfert: TransfertModel) -> None:
    """The ride is over (code, or confirmed by an agent): its payouts go at the next pass (within 48 h)."""
    maintenant = timezone.now()
    for modele in (VersementChauffeurModel, VersementProprietaireTransfertModel):
        modele.objects.filter(transfert=transfert, statut='planifie', date_prevue__gt=maintenant).update(date_prevue=maintenant)


def _check_driver_code(transfert: TransfertModel, code) -> None:
    """The driver ends the ride from its planned time, with a limited number of tries (ADR-087)."""
    if transfert.arrivee > timezone.now():
        raise TransfertErreur(t('transferts.not_started'))
    try:
        right = mobilite.end_code_is_right(transfert.pk, transfert.reference, transfert.code_fin, code)
    except mobilite.EndCodeBlocked as exc:
        raise TransfertErreur(str(exc)) from exc
    if not right:
        raise TransfertErreur(t('transferts.end_code_wrong'))


def terminer(transfert: TransfertModel, code, *, par_agent: bool = False) -> TransfertModel:
    """The mission end code, given by the traveller: « Terminée », the invoice and the payouts follow."""
    if not par_agent and transfert.statut == 'chauffeur_assigne':
        _check_driver_code(transfert, code)
    with transaction.atomic():
        transfert = TransfertModel.objects.select_for_update().get(pk=transfert.pk)
        if transfert.statut != 'chauffeur_assigne':
            raise TransfertErreur(t('transferts.not_in_progress'))
        if not mobilite.code_fin_valide(transfert.code_fin, code):
            raise TransfertErreur(t('transferts.end_code_wrong'))
        transfert.statut, transfert.termine_le = 'termine', timezone.now()
        transfert.cloture = 'agent' if par_agent else 'code'
        transfert.save(update_fields=['statut', 'termine_le', 'cloture'])
        _liberer_versements(transfert)
    logger.info("Transfert %s terminé avec le code de fin de mission", transfert.reference)
    return transfert


def fin_prevue(transfert: TransfertModel):
    return transfert.arrivee + timedelta(days=max(transfert.jours_mission - 1, 0))


def cloturer_sans_code() -> int:
    """A ride still running `cloture_auto_heures` (24) after its planned end is closed « Terminée » with an alert to
    the team: the invoice is issued, the payouts wait in « Versements à confirmer » (decision 16)."""
    from . import notifications

    limite = timezone.now() - timedelta(hours=mobilite.cloture_auto_heures())
    closes = 0
    # A return whose driver is reported absent waits for the answer of the team (ADR-083)
    running = TransfertModel.objects.filter(statut='chauffeur_assigne', arrivee__lte=limite).exclude(
        guarantee_claim__status='reported')
    for transfert in running.select_related('aeroport'):
        if fin_prevue(transfert) > limite:
            continue
        if TransfertModel.objects.filter(pk=transfert.pk, statut='chauffeur_assigne').update(
                statut='termine', termine_le=timezone.now(), cloture='auto', fin_a_confirmer=True):
            closes += 1
            try:
                notifications.fin_a_confirmer(transfert)
            except Exception:
                logger.exception("Alerte de clôture automatique du transfert %s en échec", transfert.reference)
    return closes


def confirmer_fin(transfert: TransfertModel, *, par_id=None, litige: str = '') -> TransfertModel:
    """The agent confirms a ride closed without its code (after a call to the traveller or the driver): the payouts
    go. Or reports it in dispute: they stay blocked, with the reason."""
    with transaction.atomic():
        transfert = TransfertModel.objects.select_for_update().get(pk=transfert.pk)
        if not transfert.fin_a_confirmer:
            raise TransfertErreur("Ce transfert n'a pas de versement à confirmer.")
        if litige.strip():
            transfert.fin_litige = litige.strip()[:2000]
            transfert.save(update_fields=['fin_litige'])
            return transfert
        transfert.fin_a_confirmer, transfert.fin_litige = False, ''
        transfert.fin_confirmee_le, transfert.fin_confirmee_par_id = timezone.now(), par_id
        transfert.save(update_fields=['fin_a_confirmer', 'fin_litige', 'fin_confirmee_le', 'fin_confirmee_par_id'])
        _liberer_versements(transfert)
    return transfert


def payable() -> Q:
    """F-12: only a finished ride (code, or confirmed by an agent) is paid. A return cancelled too late is paid too: its
    payouts are still scheduled only when they stay due (ADR-083)."""
    finished = Q(transfert__statut='termine', transfert__fin_a_confirmer=False)
    return finished | Q(transfert__statut='annule', transfert__trip_type=TripType.EVENT_RETURN)


def envoyer_versements_chauffeurs() -> int:
    if not paiements.fedapay_actif():
        return 0
    envoyes = 0
    dus = VersementChauffeurModel.objects.filter(
        payable(), statut='planifie', date_prevue__lte=timezone.now(),
    ).select_related('chauffeur')[:50]
    for v in dus:
        c = v.chauffeur
        if driver_payout_account.holds_payout(v, c.pk):
            continue
        envoyes += paiements.envoyer_payout(
            v, mode=c.operateur_versement, numero=c.numero_versement, pays=c.pays_versement,
            email=c.email or settings.DEFAULT_FROM_EMAIL, titulaire=f"{c.prenom} {c.nom}",
        )
    for v in VersementChauffeurModel.objects.filter(statut='en_cours').exclude(payout_id='')[:50]:
        paiements.synchroniser_payout(v)
    envoyes += envoyer_versements_proprietaires()
    return envoyes


def envoyer_versements_proprietaires() -> int:
    """The owners' parts of the transfers driven with their vehicle (T-H14), to their Mobile Money account."""
    from apps.locations import api as locations  # local import: the owners are in the module locations

    envoyes = 0
    dus = VersementProprietaireTransfertModel.objects.filter(
        payable(), statut='planifie', date_prevue__lte=timezone.now())[:50]
    for v in dus:
        compte = locations.versement_proprietaire(v.proprietaire_id)
        if not compte or locations.holds_owner_payout(v, v.proprietaire_id):
            continue
        envoyes += paiements.envoyer_payout(v, mode=compte['operateur'], numero=compte['numero'], pays=compte['pays'],
                                            email=compte['email'] or settings.DEFAULT_FROM_EMAIL,
                                            titulaire=compte['titulaire'])
    for v in VersementProprietaireTransfertModel.objects.filter(statut='en_cours').exclude(payout_id='')[:50]:
        paiements.synchroniser_payout(v)
    return envoyes


def passe() -> dict:
    from . import notifications  # local import: notifications imports the models

    from . import niveaux

    stats = {
        'transferts_expires': expirer(),
        'transferts_clotures_sans_code': cloturer_sans_code(),
        **event_return_rides.passe(),
        'versements_chauffeurs': envoyer_versements_chauffeurs(),
        'emails_transferts': notifications.envoyer_notifications(),
    }
    try:
        stats['rappel_niveaux_chauffeurs'] = niveaux.rappel_trimestriel()
    except Exception:
        logger.exception('Rappel de la revue des niveaux des chauffeurs en échec')
    try:
        # Mobility partners, once a day: expiry alerts and suspensions, grace period, re-verification (T-H17, T-H23)
        stats.update(mobilite.passe_quotidienne())
    except Exception:
        logger.exception('Passe quotidienne de la mobilité en échec')
    return stats
