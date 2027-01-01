import re
import uuid
from collections.abc import Iterable
from datetime import date
from types import SimpleNamespace

from django.db.models import CharField, Count, Q, Sum
from django.db.models.functions import Cast, TruncDate
from django.utils import timezone

from apps.hebergements import api as hebergements
from apps.paiements import api as paiements
from apps.users import api as users

from .models import ReservationModel
from shared.language.api import t


def appartient_au_voyageur(reservation_id: uuid.UUID, voyageur_id: uuid.UUID) -> bool:
    return ReservationModel.objects.filter(pk=reservation_id, guest_id=voyageur_id).exists()


def resumes(reservation_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict]:
    return {r.id: {
        'id': r.id, 'reference': r.reference, 'hebergement_id': r.hebergement_id, 'voyageur_id': r.guest_id,
        'check_in': r.check_in, 'check_out': r.check_out, 'voyageurs': r.guests_count, 'statut': r.status,
        'total': r.total_price,
    } for r in users.attacher(ReservationModel.objects.filter(pk__in=list(reservation_ids)), 'guest')}


def sejours_confirmes(hebergement_ids: Iterable[uuid.UUID], debut: date, fin: date) -> list[dict]:
    """Paid stays of these listings that touch [debut, fin] (arrival on or before `fin`, departure on or after `debut`),
    with the traveller's name and phone: the reception of the establishment space (apps.etablissements, ADR-051)."""
    qs = (ReservationModel.objects.filter(hebergement_id__in=list(hebergement_ids), status='confirmed',
                                          check_in__lte=fin, check_out__gte=debut).order_by('check_in', 'created_at'))
    return [{
        'id': r.id, 'reference': r.reference, 'hebergement_id': r.hebergement_id, 'type_logement_id': r.type_logement_id,
        'nb_unites': r.nb_unites, 'check_in': r.check_in, 'check_out': r.check_out, 'nuits': r.nights,
        'voyageurs': r.guests_count, 'message': r.message,
        'voyageur_nom': r.guest.get_full_name() if r.guest else '',
        'voyageur_telephone': (r.guest.phone or '') if r.guest else '',
    } for r in users.attacher(qs, 'guest')]


def sejours_partis_entre(hebergement_ids: Iterable[uuid.UUID], debut: date, fin: date) -> list[dict]:
    """Paid stays of these listings whose departure falls in [debut, fin), with the amounts frozen at booking: the
    monthly statement of an establishment (apps.etablissements, ADR-051 lot 3). No traveller's name."""
    qs = (ReservationModel.objects.filter(hebergement_id__in=list(hebergement_ids), status='confirmed',
                                          check_out__gte=debut, check_out__lt=fin).order_by('check_out', 'created_at'))
    sejours = []
    for r in qs:
        m = paiements.montants_de(r)
        sejours.append({
            'id': r.id, 'reference': r.reference, 'hebergement_id': r.hebergement_id,
            'type_logement_id': r.type_logement_id, 'nb_unites': r.nb_unites, 'check_in': r.check_in,
            'check_out': r.check_out, 'nuits': r.nights, 'voyageurs': r.guests_count, 'prix_nuits': m.prix_nuits,
            'commission': m.commission_hote, 'frais_menage': m.frais_menage, 'part_hote': m.montant_hote,
        })
    return sejours


def paires_confirmees(paires: Iterable[tuple[uuid.UUID, uuid.UUID]]) -> set[tuple[uuid.UUID, uuid.UUID]]:
    paires = set(paires)
    if not paires:
        return set()
    condition = Q()
    for hebergement_id, voyageur_id in paires:
        condition |= Q(hebergement_id=hebergement_id, guest_id=voyageur_id)
    return set(ReservationModel.objects.filter(condition, status='confirmed').values_list('hebergement_id', 'guest_id')) & paires


def confirmee_pour_hote(reservation_id: uuid.UUID, hote_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID] | None:
    return (ReservationModel.objects.filter(pk=reservation_id, hebergement_id__in=hebergements.ids_annonces_de(hote_id),
                                            status='confirmed')
            .values_list('hebergement_id', 'guest_id').first())


def sejours_termines(voyageur_id: uuid.UUID, depart_depuis: date, depart_jusqu_a: date) -> list[dict]:
    return [{
        'id': r.id, 'hebergement_id': r.hebergement_id, 'check_in': r.check_in, 'check_out': r.check_out,
    } for r in ReservationModel.objects.filter(guest_id=voyageur_id, status='confirmed', check_out__lte=depart_jusqu_a,
                                               check_out__gte=depart_depuis).order_by('-check_out')]


def reduire_frais_pack_sejour(reservation_id: uuid.UUID, voyageur_id: uuid.UUID) -> tuple[int, str]:
    """Stay Pack + Driver: an upcoming paid stay of this traveller gets service fees lowered to the reduced rate.
    Returns (amount to refund, booking reference); (0, '') if the stay is not eligible. To call in a transaction."""
    r = ReservationModel.objects.select_for_update().filter(pk=reservation_id).first()
    if not r or r.guest_id != voyageur_id or r.status != 'confirmed' or r.check_in <= timezone.localdate():
        return 0, ''
    if r.prix_nuits is None or r.frais_service is None:
        return 0, ''
    nouveaux_frais = paiements.frais_reduits_sejour(r.prix_nuits)
    ecart = r.frais_service - nouveaux_frais
    if ecart <= 0:
        return 0, ''
    r.frais_service = nouveaux_frais
    r.total_price = paiements.montants_de(r).total
    r.save(update_fields=['frais_service', 'total_price'])
    # Ledger: R01 brought to the reduced fees; the difference is then refunded (owed to the traveller)
    paiements.frais_rectifies(r, nouveaux_frais, 'Pack Séjour + Chauffeur : frais de service réduits')
    return ecart, r.reference


def nb_par_annonce(hebergement_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
    return dict(ReservationModel.objects.filter(hebergement_id__in=list(hebergement_ids)).values('hebergement_id')
                .annotate(n=Count('id')).values_list('hebergement_id', 'n'))


def nb_par_voyageur(voyageur_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
    return dict(ReservationModel.objects.filter(guest_id__in=list(voyageur_ids)).values('guest_id')
                .annotate(n=Count('id')).values_list('guest_id', 'n'))


def _objet(r: ReservationModel) -> SimpleNamespace:
    return SimpleNamespace(
        id=r.id, pk=r.pk, reference=r.reference, hebergement_id=r.hebergement_id, type_logement_id=r.type_logement_id,
        guest=r.guest, guest_id=r.guest_id, check_in=r.check_in, check_out=r.check_out, nights=r.nights,
        guests_count=r.guests_count, message=r.message, status=r.status, payment_method=r.payment_method,
        total_price=r.total_price, prix_nuits=r.prix_nuits, frais_service=r.frais_service,
        commission_hote=r.commission_hote, frais_menage=r.frais_menage, deposit_amount=r.deposit_amount,
        direct_deposit_amount=r.direct_deposit_amount,
        guarantee_fee=r.guarantee_fee, created_at=r.created_at, expire_le=r.expire_le, annule_par=r.annule_par,
    )


def objets(reservation_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, SimpleNamespace]:
    """Bookings as plain read-only objects (emails, payouts, earnings)."""
    return {r.id: _objet(r) for r in users.attacher(ReservationModel.objects.filter(pk__in=list(reservation_ids)), 'guest')}


def objet(reservation_id: uuid.UUID) -> SimpleNamespace | None:
    return objets([reservation_id]).get(reservation_id)


# RES-KB, and RES-AF on the documents and emails sent before the Kwa-Ba identity (DEV-F2)
REFERENCE = re.compile(r'^RES-(?:KB|AF)(\d{4})-([0-9A-F]{4})$')


def par_reference(reference: str) -> list[SimpleNamespace]:
    """Bookings matching a reference (RES-KB2026-3A43, or RES-AF before the Kwa-Ba identity; any case) or a full id. The reference is computed from the
    year and the start of the id: two bookings of a year may share it (rare), hence a list."""
    texte = (reference or '').strip().upper()
    try:
        return [o for o in [objet(uuid.UUID(texte))] if o]
    except ValueError:
        pass
    trouve = REFERENCE.match(texte)
    if not trouve:
        return []
    annee, debut = int(trouve.group(1)), trouve.group(2).lower()
    ids = (ReservationModel.objects.filter(created_at__year=annee).annotate(texte_id=Cast('id', CharField()))
           .filter(texte_id__startswith=debut).values_list('id', flat=True)[:5])
    return list(objets(ids).values())


def ids_confirmees(reservation_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    return set(ReservationModel.objects.filter(pk__in=list(reservation_ids), status='confirmed').values_list('pk', flat=True))


def payable_stay_ids(reservation_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """Stays whose planned payout is owed to the host: confirmed, or cancelled with nights kept for the host (the
    cancellation already reduced the payout to that share, or cancelled it when nothing is kept)."""
    return set(ReservationModel.objects.filter(pk__in=list(reservation_ids), status__in=('confirmed', 'cancelled'))
               .values_list('pk', flat=True))


def hotes_deja_visites(voyageur) -> set:
    """Hosts the traveller has already stayed with through Kwa-Ba (paid and finished stay): loyal customer rate."""
    if not voyageur or not voyageur.is_authenticated:
        return set()
    sejours = (ReservationModel.objects.filter(guest_id=voyageur.pk, status='confirmed', check_out__lte=timezone.localdate())
               .values_list('hebergement_id', flat=True))
    return set(hebergements.hotes_des_annonces(set(sejours)).values())


def annuler(reservation, par: str) -> int:
    """Cancels the booking (voyageur, hote or plateforme) and refunds the traveller. Returns the refunded amount."""
    from .paiement import annuler as annuler_reservation

    return annuler_reservation(reservation, par)


def statistiques(depuis) -> dict:
    """Bookings made since `depuis` (datetime): confirmed, cancelled, and confirmed volume in FCFA."""
    resultat = ReservationModel.objects.filter(created_at__gte=depuis).aggregate(
        confirmees_30j=Count('id', filter=Q(status='confirmed')),
        annulees_30j=Count('id', filter=Q(status='cancelled')),
        volume_30j=Sum('total_price', filter=Q(status='confirmed')),
    )
    resultat['volume_30j'] = int(resultat['volume_30j'] or 0)
    return resultat


def confirmees_par_jour(premier_jour: date) -> dict:
    """Per day since `premier_jour`: number and volume of the confirmed bookings made that day."""
    return {
        ligne['jour']: ligne
        for ligne in ReservationModel.objects
        .filter(status='confirmed', created_at__date__gte=premier_jour)
        .annotate(jour=TruncDate('created_at'))
        .values('jour')
        .annotate(nombre=Count('id'), volume=Sum('total_price'))
    }


# --- Payment by a third party, for Together: the members of a trip pay a booking shared with it ------------------

def _du_voyageur(reservation_id, voyageur_id) -> ReservationModel:
    r = ReservationModel.objects.filter(pk=reservation_id, guest_id=voyageur_id).first()
    if not r:
        raise paiements.PaiementErreur(t('reservations.only_booker_asks_payment'))
    return r


def ouvrir_paiement_au_groupe(reservation_id, voyageur_id, voyage_id) -> None:
    from . import tiers

    tiers.ouvrir_au_groupe(_du_voyageur(reservation_id, voyageur_id), voyage_id)


def fermer_paiement_au_groupe(reservation_id, voyageur_id, voyage_id) -> None:
    """The trip's members can no longer pay it (a secret link given to someone keeps working)."""
    from .models import DemandePaiementModel

    _du_voyageur(reservation_id, voyageur_id)
    DemandePaiementModel.objects.filter(reservation_id=reservation_id, voyage_id=voyage_id).update(voyage_id=None)


def a_payer_par_le_groupe(reservation_ids, voyage_id) -> set:
    from . import tiers

    return tiers.demandes_des_groupes(reservation_ids, voyage_id)


def apercu_paiement_du_groupe(reservation_id, voyage_id, payeur) -> dict | None:
    from . import tiers

    demande = tiers.demande_du_groupe(reservation_id, voyage_id)
    return tiers.apercu(demande, payeur) if demande else None


def payer_pour_le_groupe(reservation_id, voyage_id, payeur, moyen: str) -> str:
    from . import tiers

    demande = tiers.demande_du_groupe(reservation_id, voyage_id)
    if not demande:
        raise paiements.PaiementErreur(t('reservations.group_payment_not_asked'))
    return tiers.payer(demande, payeur, moyen)
