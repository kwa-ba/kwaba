"""Calendar synchronisation of a unit type with other platforms (Booking, Airbnb…) by iCal (ADR-051, lot 4).

- Export: a secret address gives the nights when no unit of the type is left for reasons known to Kwa-Ba (its bookings
  and the host's own closures), never the closures imported from the other platforms (no echo back to them).
- Import: each external calendar's events become closures of one unit of the type (BlocageModel.source_externe),
  replaced as a whole at each synchronisation. They count like bookings in the stock.

The server fetches addresses given by hosts: only https on port 443, to an address that resolves to public IPs only,
without following redirects, within a time and size limit (no access to the server's own network).
"""
import ipaddress
import logging
import re
import secrets
import socket
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from shared.export.api import escape, fold, utc_stamp

from .models import BlocageModel, CalendrierExterneModel, TypeLogementModel

logger = logging.getLogger(__name__)

SOURCES_MAX = 5
TAILLE_MAX = 2 * 1024 * 1024
DELAI = (5, 10)
EVENEMENTS_MAX = 1000
HORIZON_JOURS = 730          # external events further away are ignored
EXPORT_JOURS = 365           # nights given in the export
INTERVALLE = timedelta(minutes=30)  # between two automatic synchronisations of a calendar
SOURCES_PAR_PASSE = 20


class CalendrierRefuse(Exception):
    """The address or the content of an external calendar cannot be used: `cle` is the text shown to the host."""

    def __init__(self, cle: str):
        super().__init__(cle)
        self.cle = cle


# --- Fetching an external calendar --------------------------------------------------------------------------------

def verifier_adresse(url: str) -> str:
    """The address, if the server may fetch it: https, port 443, a host name that resolves to public addresses only."""
    url = (url or '').strip()
    morceaux = urlsplit(url)
    if morceaux.scheme != 'https' or not morceaux.hostname or len(url) > 500:
        raise CalendrierRefuse('hebergements.ical_https_only')
    if morceaux.port not in (None, 443) or morceaux.username or morceaux.password:
        raise CalendrierRefuse('hebergements.ical_https_only')
    try:
        adresses = {info[4][0] for info in socket.getaddrinfo(morceaux.hostname, 443, proto=socket.IPPROTO_TCP)}
    except (socket.gaierror, UnicodeError):
        raise CalendrierRefuse('hebergements.ical_unreachable') from None
    for adresse in adresses:
        ip = ipaddress.ip_address(adresse.split('%')[0])
        if not ip.is_global or ip.is_multicast:
            raise CalendrierRefuse('hebergements.ical_address_refused')
    return url


def telecharger(url: str) -> str:
    url = verifier_adresse(url)
    try:
        with requests.get(url, timeout=DELAI, allow_redirects=False, stream=True,
                          headers={'User-Agent': 'Kwa-Ba calendar sync', 'Accept': 'text/calendar, */*'}) as reponse:
            if reponse.status_code != 200:
                raise CalendrierRefuse('hebergements.ical_unreachable')
            contenu = b''
            for morceau in reponse.iter_content(64 * 1024):
                contenu += morceau
                if len(contenu) > TAILLE_MAX:
                    raise CalendrierRefuse('hebergements.ical_too_large')
    except requests.RequestException:
        raise CalendrierRefuse('hebergements.ical_unreachable') from None
    return contenu.decode('utf-8', errors='replace')


# --- Reading an iCal file -----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Occupation:
    uid: str
    debut: date
    fin: date          # departure day, excluded
    titre: str


_DATE = re.compile(r'^(\d{4})(\d{2})(\d{2})')


def _deplier(texte: str) -> list[str]:
    """Lines of an iCal file, folded lines joined back (RFC 5545, 3.1)."""
    lignes: list[str] = []
    for ligne in texte.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if ligne[:1] in (' ', '\t') and lignes:
            lignes[-1] += ligne[1:]
        else:
            lignes.append(ligne)
    return lignes


def _jour(valeur: str) -> date | None:
    trouve = _DATE.match(valeur.strip())
    if not trouve:
        return None
    try:
        return date(int(trouve.group(1)), int(trouve.group(2)), int(trouve.group(3)))
    except ValueError:
        return None


def lire(texte: str) -> list[Occupation]:
    """Events of an iCal file as nights taken: DTSTART to DTEND (excluded; one night without DTEND), cancelled ones
    left out. Only the day of a time is kept: platforms give whole nights."""
    if 'BEGIN:VCALENDAR' not in texte[:2000].upper():
        raise CalendrierRefuse('hebergements.ical_not_a_calendar')
    evenements, courant = [], None
    for ligne in _deplier(texte):
        nom, _, valeur = ligne.partition(':')
        cle = nom.split(';', 1)[0].strip().upper()
        if cle == 'BEGIN' and valeur.strip().upper() == 'VEVENT':
            courant = {}
        elif cle == 'END' and valeur.strip().upper() == 'VEVENT' and courant is not None:
            evenements.append(courant)
            courant = None
        elif courant is not None and cle in ('UID', 'DTSTART', 'DTEND', 'SUMMARY', 'STATUS'):
            courant[cle] = valeur.strip()
        if len(evenements) > EVENEMENTS_MAX:
            raise CalendrierRefuse('hebergements.ical_too_large')
    resultats = []
    for e in evenements:
        debut = _jour(e.get('DTSTART', ''))
        if debut is None or e.get('STATUS', '').upper() == 'CANCELLED':
            continue
        fin = _jour(e.get('DTEND', '')) or debut + timedelta(days=1)
        if fin <= debut:
            fin = debut + timedelta(days=1)
        resultats.append(Occupation(uid=e.get('UID', '')[:255], debut=debut, fin=fin, titre=e.get('SUMMARY', '')[:120]))
    return resultats


# --- Import --------------------------------------------------------------------------------------------------------

def synchroniser(source: CalendrierExterneModel) -> CalendrierExterneModel:
    """Fetches the calendar and replaces its closures. A failure keeps the previous closures (a platform down for a
    moment must not free its nights) and is shown to the host."""
    maintenant = timezone.now()
    try:
        occupations = lire(telecharger(source.url))
    except CalendrierRefuse as refus:
        source.derniere_synchro, source.dernier_statut, source.derniere_erreur = maintenant, 'erreur', refus.cle
        source.save(update_fields=['derniere_synchro', 'dernier_statut', 'derniere_erreur'])
        return source
    aujourd_hui = timezone.localdate()
    utiles = [o for o in occupations if o.fin > aujourd_hui and o.debut < aujourd_hui + timedelta(days=HORIZON_JOURS)]
    type_logement = source.type_logement
    with transaction.atomic():
        anciens = list(source.blocages.values_list('debut', 'fin'))
        source.blocages.all().delete()
        BlocageModel.objects.bulk_create([
            BlocageModel(hebergement_id=type_logement.hebergement_id, type_logement=type_logement, quantite=1,
                         debut=max(o.debut, aujourd_hui), fin=o.fin, source_externe=source, uid_externe=o.uid,
                         motif=f"{source.nom} (iCal)"[:120])
            for o in utiles])
        source.derniere_synchro, source.dernier_statut, source.derniere_erreur = maintenant, 'ok', ''
        source.nb_evenements = len(utiles)
        source.save(update_fields=['derniere_synchro', 'dernier_statut', 'derniere_erreur', 'nb_evenements'])
    if anciens:
        # Nights freed by the other platform: availability alerts on them are checked
        from .alertes import signaler_liberation

        signaler_liberation(type_logement.hebergement_id, min(d for d, _ in anciens), max(f for _, f in anciens))
    return source


def passe() -> dict:
    """Automatic synchronisation of the calendars not read for INTERVALLE (worker's pass)."""
    limite = timezone.now() - INTERVALLE
    a_faire = (CalendrierExterneModel.objects.select_related('type_logement')
               .filter(type_logement__actif=True)
               .filter(Q(derniere_synchro__isnull=True) | Q(derniere_synchro__lt=limite))
               .order_by('derniere_synchro')[:SOURCES_PAR_PASSE])
    faits = 0
    for source in a_faire:
        try:
            synchroniser(source)
            faits += 1
        except Exception:
            logger.exception('Synchronisation iCal en échec (%s)', source.pk)
    return {'calendriers_synchronises': faits}


# --- Export --------------------------------------------------------------------------------------------------------

def nouveau_jeton(type_logement: TypeLogementModel) -> str:
    """A new secret address for the export; the previous one stops working."""
    type_logement.ical_jeton = secrets.token_urlsafe(32)
    type_logement.save(update_fields=['ical_jeton', 'updated_at'])
    return type_logement.ical_jeton


def adresse_export(type_logement: TypeLogementModel) -> str | None:
    if not type_logement.ical_jeton:
        return None
    return f"{settings.FRONTEND_URL.rstrip('/')}/api/v1/hebergements/ical/flux/{type_logement.ical_jeton}.ics"


def nuits_completes_hors_import(type_logement: TypeLogementModel, debut: date, fin: date) -> list[date]:
    """Nights when no unit is left counting Kwa-Ba's bookings and the host's own closures only."""
    from .stock import Occupation as Stock, nuits

    stock = Stock([type_logement], debut, fin)
    importees: dict[date, int] = {}
    for b in BlocageModel.objects.filter(type_logement=type_logement, source_externe__isnull=False,
                                         debut__lt=fin, fin__gt=debut):
        for nuit in nuits(max(b.debut, debut), min(b.fin, fin)):
            importees[nuit] = importees.get(nuit, 0) + (b.quantite or 0)
    completes = []
    for nuit in nuits(debut, fin):
        if nuit in stock.fermees[type_logement.pk]:
            completes.append(nuit)
            continue
        prises = stock.prises[type_logement.pk][nuit] - importees.get(nuit, 0)
        if type_logement.quantite - prises <= 0:
            completes.append(nuit)
    return completes


def _periodes(nuits: list[date]) -> list[tuple[date, date]]:
    """Consecutive nights as [first night, departure day) periods."""
    periodes: list[tuple[date, date]] = []
    for nuit in sorted(nuits):
        if periodes and periodes[-1][1] == nuit:
            periodes[-1] = (periodes[-1][0], nuit + timedelta(days=1))
        else:
            periodes.append((nuit, nuit + timedelta(days=1)))
    return periodes


def flux(type_logement: TypeLogementModel) -> str:
    """Whole days (VALUE=DATE), as the platforms expect for nights: DTEND is the departure day."""
    aujourd_hui = timezone.localdate()
    completes = nuits_completes_hors_import(type_logement, aujourd_hui, aujourd_hui + timedelta(days=EXPORT_JOURS))
    stamp = utc_stamp(timezone.now())
    lignes = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Kwa-Ba//Disponibilites//FR', 'CALSCALE:GREGORIAN',
              'METHOD:PUBLISH', f'X-WR-CALNAME:{escape(type_logement.nom)}']
    for debut, fin in _periodes(completes):
        lignes += ['BEGIN:VEVENT', f'UID:kwaba-{type_logement.pk}-{debut:%Y%m%d}@kwa-ba.com', f'DTSTAMP:{stamp}',
                   f'DTSTART;VALUE=DATE:{debut:%Y%m%d}', f'DTEND;VALUE=DATE:{fin:%Y%m%d}', 'SUMMARY:Kwa-Ba',
                   'TRANSP:OPAQUE', 'END:VEVENT']
    lignes.append('END:VCALENDAR')
    return '\r\n'.join(fold(ligne) for ligne in lignes) + '\r\n'
