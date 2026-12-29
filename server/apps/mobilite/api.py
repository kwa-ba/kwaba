"""Public interface of the mobility base: the single referential of vehicle ranges (T-H1).

Transfers and rentals keep a range code (`gamme`), never a foreign key (ADR-019), and read its name, description and
transfer capacity here. The former transfer codes `confort` and `van` (before 28 November 2026, still sent by the
published mobile app) are read as `suv` and `minibus`.
"""
import calendar
from datetime import date

from shared.language.api import current_language

from .end_code import EndCodeBlocked, is_right as end_code_is_right  # noqa: F401
from .models import GammeVehiculeModel

# Founders Programme of the mobility partners (R10, F-03): its end is always the start + 6 months
DUREE_FONDATEURS_MOIS = 6


def fin_programme_fondateurs(debut: date | None) -> date | None:
    """Last day of a partner's Founders Programme: the same day 6 months later (the last day of that month when it is
    shorter). None without a start."""
    if not debut:
        return None
    rang = debut.month - 1 + DUREE_FONDATEURS_MOIS
    annee, mois = debut.year + rang // 12, rang % 12 + 1
    return date(annee, mois, min(debut.day, calendar.monthrange(annee, mois)[1]))

ALIAS = {'confort': 'suv', 'van': 'minibus'}
# Version of the consent text to the processing of the personal data of the partners (law 2019-014, T-H22)
CONSENTEMENT_VERSION = '2026-11'


def normaliser(code: str | None) -> str:
    """The range code of the referential for a code received (a former transfer code is translated)."""
    code = (code or '').strip().lower()
    return ALIAS.get(code, code)


def capacite_transfert(g: GammeVehiculeModel) -> int:
    """F-17 (decision of 1 December 2026): the passengers a transfer of this range takes follow the real vehicles: the
    smallest number of seats among the published vehicles of the range (any of them can then be assigned), never less
    than the referential (`places`, used while no vehicle of the range is published)."""
    from apps.locations import api as locations  # local import: the vehicles are in the module locations

    return max(g.places, locations.places_min_publiees(g.code) or 0)


def _fiche(g: GammeVehiculeModel, langue: str) -> dict:
    en = langue == 'en'
    return {'code': g.code, 'nom': (g.libelle_en if en else g.libelle) or g.libelle,
            'description': (g.description_en if en else g.description) or g.description,
            'places': capacite_transfert(g), 'places_referentiel': g.places, 'bagages': g.bagages,
            'propose_transfert': g.propose_transfert,
            'propose_location': g.propose_location, 'ordre': g.ordre, 'actif': g.actif}


def gammes(*, transfert: bool | None = None, location: bool | None = None, actives: bool = True,
           langue: str | None = None) -> list[dict]:
    """The ranges, in their order: only those offered in transfer and/or in rental when asked."""
    qs = GammeVehiculeModel.objects.all()
    if actives:
        qs = qs.filter(actif=True)
    if transfert is not None:
        qs = qs.filter(propose_transfert=transfert)
    if location is not None:
        qs = qs.filter(propose_location=location)
    langue = langue or current_language()
    return [_fiche(g, langue) for g in qs]


def gamme(code: str | None, *, langue: str | None = None) -> dict | None:
    """One range (even inactive: a past booking keeps its range), or None."""
    g = GammeVehiculeModel.objects.filter(pk=normaliser(code)).first()
    return _fiche(g, langue or current_language()) if g else None


_NOMS: dict[str, tuple[float, dict[str, str]]] = {}
DUREE_NOMS = 60  # seconds: a name changed in the back-office shows within a minute


def nom(code: str | None, *, langue: str | None = None) -> str:
    """Name of a range in the language of the request (kept a minute in memory: read for every vehicle shown)."""
    import time

    langue = langue or current_language()
    lu_le, noms = _NOMS.get(langue, (0.0, {}))
    if time.monotonic() - lu_le > DUREE_NOMS:
        noms = {g['code']: g['nom'] for g in gammes(actives=False, langue=langue)}
        _NOMS[langue] = (time.monotonic(), noms)
    code = normaliser(code)
    return noms.get(code, code)


def oublier_noms() -> None:
    _NOMS.clear()


def plaque(immatriculation: str | None) -> str:
    """A plate written one way (« tg 1234-ab » → « TG1234AB »), to find a vehicle registered twice (T-H3)."""
    return ''.join(ch for ch in (immatriculation or '').upper() if ch.isalnum())


def compte_par_email(email: str | None):
    """The Kwa-Ba account a partner record is linked to (decision 3: a driver and an owner may be the same account):
    None for an empty email; ValueError (in French) if no active account has this email."""
    from apps.users import api as users  # local import: users is read at the call only

    email = (email or '').strip()
    if not email:
        return None
    compte = users.compte_par_email(email)
    if compte is None:
        raise ValueError("Aucun compte Kwa-Ba actif avec cet email : le partenaire doit d'abord créer son compte.")
    return compte


def compte_affiche(compte_id) -> dict | None:
    from apps.users import api as users  # local import: users is read at the call only

    compte = users.compte(compte_id)
    return {'id': str(compte.id), 'email': compte.email, 'nom': compte.get_full_name()} if compte else None


def profils_du_compte(compte_id) -> dict:
    """The partner records of an account, the roles adding up (decision 3): {'chauffeur': id | None,
    'proprietaire': id | None}."""
    from apps.locations import api as locations  # local imports: the modules read the referential of this one
    from apps.transferts import api as transferts

    return {'chauffeur': transferts.chauffeur_du_compte(compte_id),
            'proprietaire': locations.proprietaire_du_compte(compte_id)}


def codes(*, transfert: bool | None = None, location: bool | None = None) -> list[str]:
    return [g['code'] for g in gammes(transfert=transfert, location=location, langue='fr')]


def existe(code: str | None, *, transfert: bool | None = None, location: bool | None = None) -> bool:
    return normaliser(code) in codes(transfert=transfert, location=location)


# --- Records of the partners (lot 2: T-H4, T-H5, T-H6) --------------------------------------------------------------

def objet_existe(objet_type: str, objet_id) -> bool:
    from apps.locations import api as locations  # local imports: the partners are in their modules
    from apps.transferts import api as transferts

    lire = {'chauffeur': transferts.fiche_chauffeur, 'vehicule': locations.vehicule,
            'proprietaire': locations.proprietaire}.get(objet_type)
    return bool(lire and lire(objet_id))


def dossier_partenaire(objet_type: str, objet_id) -> dict:
    """What a partner's record holds and lacks: the documents, plus the profile photo validated (driver) or the 8
    photos by angle (vehicle). `complet`: everything is there and checked."""
    from apps.locations import api as locations  # local imports: the partners are in their modules
    from apps.transferts import api as transferts

    from . import documents

    autres, entreprise, v = {}, False, {}
    if objet_type == 'chauffeur':
        fiche = transferts.fiche_chauffeur(objet_id) or {}
        autres['Photo de profil validée'] = bool(fiche.get('photo_validee'))
        autres['18 ans au moins'] = documents.majeur(fiche.get('date_naissance'))
        # F-16: a minibus of more than 8 passengers needs the licence category D, seen by the agent
        vehicule_conduit = locations.vehicule(fiche['vehicule_id']) if fiche.get('vehicule_id') else None
        if vehicule_conduit and vehicule_conduit.get('places', 0) > 8:
            autres['Permis catégorie D vu (plus de 8 passagers)'] = _categorie_d_vue(int(objet_id))
    elif objet_type == 'vehicule':
        v = locations.vehicule(objet_id) or {}
        autres.update(_minimum_vehicule(objet_id, v))
    elif objet_type == 'proprietaire':
        entreprise = (locations.proprietaire(objet_id) or {}).get('type_partenaire') == 'entreprise'
    d = documents.dossier(objet_type, int(objet_id), entreprise=entreprise, autres=autres)
    d['avertissements'] = _avertissements(objet_type, int(objet_id), v)
    return d


def _categorie_d_vue(chauffeur_id: int) -> bool:
    from .models import DocumentPartenaireModel

    permis = DocumentPartenaireModel.objects.filter(objet_type='chauffeur', objet_id=chauffeur_id, type='permis',
                                                    actif=True).first()
    meta = (permis.meta or {}) if permis else {}
    return bool(meta.get('categorie_d_vue')) or 'D' in meta.get('categories', [])


def _minimum_vehicule(vehicule_id, v: dict) -> dict[str, bool]:
    """The minimum to go online (F-11, §2 bis), besides the 3 documents seen by the agent: plate, 4 photos (front, back,
    inside, one side; 8 recommended), price, formulas and the undertaking on the insurance that goes with them, the
    excess without a driver. Everything else is optional."""
    from apps.transferts import api as transferts  # local import: the drivers are in their module

    from . import documents

    n = documents.photos_min_publication()
    angles = set(v.get('angles', []))
    photos = (v.get('nb_photos', 0) >= n and {'avant', 'arriere'} <= angles
              and bool(angles & {'interieur_avant', 'interieur_arriere'}) and bool(angles & {'gauche', 'droite'}))
    conduit = bool(transferts.chauffeurs_du_vehicule(vehicule_id))
    location = bool(v.get('sans_chauffeur') or v.get('avec_chauffeur'))
    autres = {
        'Immatriculation': bool(v.get('immatriculation')),
        f'{n} photos au moins (avant, arrière, intérieur, un côté ; 8 recommandées)': photos,
        'Au moins une formule (transfert, avec chauffeur, sans chauffeur)': location or conduit,
    }
    if location:
        autres['Prix par jour'] = bool(v.get('prix_jour'))
    if v.get('sans_chauffeur'):
        autres['Franchise à la charge du conducteur (sans chauffeur)'] = v.get('franchise') is not None
        autres['Engagement : « Mon assurance couvre un autre conducteur »'] = bool(v.get('assurance_autre_conducteur'))
    if v.get('avec_chauffeur') or conduit:
        autres['Engagement : « Mon assurance couvre un chauffeur partenaire et mes passagers »'] = bool(
            v.get('assurance_chauffeur_passagers'))
    return autres


def _mots(texte: str) -> set[str]:
    import unicodedata

    texte = unicodedata.normalize('NFKD', texte or '').encode('ascii', 'ignore').decode().lower()
    return {m for m in ''.join(c if c.isalnum() else ' ' for c in texte).split() if len(m) > 1}


def _avertissements(objet_type: str, objet_id: int, v: dict) -> list[str]:
    """Yellow warnings for the agent, never a refusal (§2 bis): a registration card or a Mobile Money account in another
    name than the partner's (F-16)."""
    from apps.locations import api as locations  # local imports: the partners are in their modules
    from apps.transferts import api as transferts

    from .models import DocumentPartenaireModel

    if objet_type in ('chauffeur', 'proprietaire'):
        if objet_type == 'chauffeur':
            fiche = transferts.fiche_chauffeur(objet_id) or {}
            nom, titulaire = f"{fiche.get('prenom', '')} {fiche.get('nom', '')}", fiche.get('titulaire_mobile_money', '')
        else:
            fiche = locations.proprietaire(objet_id) or {}
            nom = ' '.join(fiche.get(k, '') or '' for k in ('nom', 'contact', 'representant'))
            titulaire = fiche.get('titulaire_mobile_money', '')
        if titulaire and nom.strip() and not (_mots(titulaire) & _mots(nom)):
            return [f"Mobile Money au nom de « {titulaire} », pas du partenaire : vérifiez le lien avant le premier "
                    "versement."]
        return []
    if objet_type != 'vehicule':
        return []

    carte = DocumentPartenaireModel.objects.filter(objet_type=objet_type, objet_id=objet_id, type='carte_grise',
                                                  actif=True).first()
    titulaire = (carte.meta or {}).get('titulaire', '') if carte else ''
    if titulaire and v.get('proprietaire_nom') and not (_mots(titulaire) & _mots(v['proprietaire_nom'])):
        lien = (carte.meta or {}).get('lien_titulaire', '')
        return [f"Carte grise au nom de « {titulaire} », pas de « {v['proprietaire_nom']} » : "
                + (f'lien noté : {lien}.' if lien else 'notez le lien avec le titulaire (parent, conjoint, société…).')]
    return []


def majeur(naissance) -> bool:
    """A driver is 18 at least (T-H4 / T-H21)."""
    from . import documents

    return documents.majeur(naissance)


# --- Verification and publication workflow (lot 3: T-H7) ----------------------------------------------------------

def inscrire(objet_type: str, objet_id) -> None:
    """A new partner record (back-office or self-service) starts « Inscrit »: offline until published."""
    from . import verification

    verification.etat(objet_type, int(objet_id))


def hors_ligne(objet_type: str) -> set[int]:
    """Partners not « Publié »: the offers exclude them (rides, catalogue, assignment)."""
    from . import verification

    return verification.hors_ligne(objet_type)


def en_ligne(objet_type: str, objet_id) -> bool:
    from . import verification

    return verification.en_ligne(objet_type, int(objet_id))


def contrat_partenaire_signe(objet_type: str, objet_id) -> None:
    """Called by the contracts module once a B5 (driver) or B4 (owner) is signed."""
    from . import verification

    verification.suivre_contrat(objet_type, int(objet_id))


# --- End of the missions (F-12, decision 16) -------------------------------------------------------------------------

CLOTURES = [('code', 'Code de fin de mission'), ('auto', 'Clôture automatique sans code'),
            ('agent', "Code saisi par l'agent")]


def cle_telephone(numero) -> str:
    """The phone number read the same way whatever its writing (+228 90 11 22 33, 90112233…): its last 8 digits."""
    chiffres = ''.join(c for c in str(numero or '') if c.isdigit())
    return chiffres[-8:] if len(chiffres) >= 8 else chiffres


def _parametre(cle: str, defaut: int) -> int:
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return int(finance.parametre(cle))
    except ValueError:
        return defaut


def visite_technique_tolerance_jours() -> int:
    """Decision 15 (F-14): days a vehicle stays online after its roadworthiness test, with an appointment only."""
    return _parametre('visite_technique_tolerance_jours', 7)


def casier_recepisse_delai_jours() -> int:
    return _parametre('casier_recepisse_delai_jours', 30)


def code_fin() -> str:
    """The mission end code of a booking: 4 digits, shown to the traveller who gives it to the driver (or the owner)."""
    import secrets

    return f'{secrets.randbelow(10000):04d}'


def code_fin_valide(attendu: str, saisi) -> bool:
    import hmac

    return bool(attendu) and hmac.compare_digest(attendu, ''.join(str(saisi or '').split()))


def cloture_auto_heures() -> int:
    """Hours after the planned end before a ride or a rental without its code is closed (Finance → Paramètres)."""
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return int(finance.parametre('cloture_auto_heures'))
    except ValueError:
        return 24


# --- Cross-border clearance of a driver (T-H15) --------------------------------------------------------------------

def habilites(pays: str) -> set[int]:
    """Drivers allowed in this country today: clearance active and valid for it, travel document checked and valid."""
    from django.utils import timezone

    from .models import DocumentPartenaireModel, HabilitationTransfrontaliereModel

    aujourd_hui = timezone.localdate()
    pays = (pays or '').upper()
    candidats = {h.chauffeur_id for h in HabilitationTransfrontaliereModel.objects.filter(actif=True,
                                                                                         valide_jusqu_au__gte=aujourd_hui)
                 if pays in h.pays}
    passeports = set(DocumentPartenaireModel.objects.filter(
        objet_type='chauffeur', objet_id__in=candidats, type='passeport', actif=True, statut='verifie',
        valide_jusqu_au__gte=aujourd_hui).values_list('objet_id', flat=True))
    return candidats & passeports


def piece_de_voyage_valide(chauffeur_id) -> bool:
    """The driver has a travel document (passport or laissez-passer) checked by an agent and still valid (F-09)."""
    from django.utils import timezone

    from .models import DocumentPartenaireModel

    return DocumentPartenaireModel.objects.filter(
        objet_type='chauffeur', objet_id=chauffeur_id, type='passeport', actif=True, statut='verifie',
        valide_jusqu_au__gte=timezone.localdate()).exists()


def assurance_couvre(vehicule_id, pays: str) -> bool:
    """The checked insurance of the vehicle is valid and covers this country."""
    from django.utils import timezone

    from .models import DocumentPartenaireModel

    if not vehicule_id:
        return False
    a = DocumentPartenaireModel.objects.filter(objet_type='vehicule', objet_id=vehicule_id, type='assurance', actif=True,
                                               statut='verifie', valide_jusqu_au__gte=timezone.localdate()).first()
    return bool(a) and (pays or '').upper() in a.meta.get('pays', [])


# --- Daily pass (worker): expiry alerts, suspensions, grace period, re-verification (T-H17, T-H23) -------------------

def passe_quotidienne() -> dict:
    """Once a day (the worker of the transfers calls it at every pass)."""
    from django.core.cache import cache
    from django.utils import timezone

    from . import echeances

    if not cache.add(f'mobilite:passe:{timezone.localdate():%Y-%m-%d}', 1, 2 * 86400):
        return {}
    return echeances.passe()


# --- Single booking cycle of the two products (lot 4: T-H11) ----------------------------------------------------------

CYCLE = [('en_attente_paiement', 'En attente de paiement'), ('a_attribuer', 'À attribuer'), ('attribuee', 'Attribuée'),
         ('en_cours', 'En cours'), ('terminee', 'Terminée'), ('annulee', 'Annulée')]
LIBELLES_CYCLE = dict(CYCLE)
_STATUTS = {
    'en_attente_paiement': 'en_attente_paiement', 'confirme': 'a_attribuer', 'confirmee': 'a_attribuer',
    'chauffeur_assigne': 'attribuee', 'partenaire_assigne': 'attribuee', 'termine': 'terminee', 'terminee': 'terminee',
    'annule': 'annulee', 'annulee': 'annulee',
}


def statut_unifie(statut: str, debut, fin=None) -> str:
    """The stored status of a transfer or a rental read in the single cycle (the stored values do not change, decision
    of 28 November 2026): « En cours » once an assigned booking has started (arrival of the plane, pick-up)."""
    from django.utils import timezone

    unifie = _STATUTS.get(statut, statut)
    if unifie == 'attribuee' and debut and debut <= timezone.now():
        return 'en_cours'
    return unifie


def reservations(*, produit: str = '', statut: str = '', q: str = '', limite: int = 200) -> list[dict]:
    """Transfers and rentals in one list, with the same status labels, the next first (T-H11)."""
    from apps.locations import api as locations  # local imports: the bookings are in their modules
    from apps.transferts import api as transferts

    lignes = []
    if produit in ('', 'transfert'):
        lignes += transferts.reservations_mobilite(q=q, limite=limite)
    if produit in ('', 'location'):
        lignes += locations.reservations_mobilite(q=q, limite=limite)
    for ligne in lignes:
        ligne['statut'] = statut_unifie(ligne.pop('statut_stocke'), ligne['debut'], ligne.get('fin'))
        ligne['statut_libelle'] = LIBELLES_CYCLE.get(ligne['statut'], ligne['statut'])
    if statut:
        lignes = [x for x in lignes if x['statut'] == statut]
    return sorted(lignes, key=lambda x: x['debut'], reverse=True)[:limite]


# --- Single referential of the places (lot 4: T-H8) -------------------------------------------------------------------

def lieux() -> list[dict]:
    """Airports and handover places in one list: an airport used by the rentals is one place with both uses."""
    from apps.locations import api as locations  # local imports: the places are in their modules
    from apps.transferts import api as transferts

    remises = locations.lieux_de_remise()
    lignes = []
    for a in transferts.aeroports():
        lies = [r for r in remises if r['aeroport_code'] == a['code']]
        lignes.append({'type': 'aeroport', 'code': a['code'], 'libelle': a['nom'], 'ville': a['ville'],
                       'pays': a['pays'], 'fuseau': a['fuseau'], 'transfert': a['actif'] and a['reservation_ouverte'],
                       'location': any(r['actif'] for r in lies), 'lieu_remise_ids': [r['id'] for r in lies],
                       'frais_location': next((r['frais'] for r in lies), None)})
    for r in remises:
        if not r['aeroport_code']:
            lignes.append({'type': 'remise', 'code': '', 'libelle': r['nom'], 'ville': r['ville'], 'pays': '',
                           'fuseau': r['fuseau'], 'transfert': False, 'location': r['actif'],
                           'lieu_remise_ids': [r['id']], 'frais_location': r['frais']})
    return sorted(lignes, key=lambda x: (x['ville'], x['type'] != 'aeroport', x['libelle']))


# --- Partners' spaces (lot 5: T-H12) ----------------------------------------------------------------------------------

def verification_partenaire(objet_type: str, objet_id) -> dict:
    """Where the partner stands in the workflow, for their space (the team's ids are not shown)."""
    from . import verification

    v = verification.etat(objet_type, int(objet_id))
    fiche = verification.fiche(v)
    fiche['etapes'] = [{**e, 'par_id': None} for e in fiche['etapes']]
    return fiche


def possede(compte_id, objet_type: str, objet_id) -> bool:
    """The partner record belongs to this account: the driver or owner record itself, or a vehicle of the owner."""
    from apps.locations import api as locations  # local imports: the partners are in their modules
    from apps.transferts import api as transferts

    if not compte_id:
        return False
    if objet_type == 'chauffeur':
        return transferts.chauffeur_du_compte(compte_id) == int(objet_id)
    if objet_type == 'proprietaire':
        return locations.proprietaire_du_compte(compte_id) == int(objet_id)
    v = locations.vehicule(objet_id)
    return bool(v) and v['proprietaire_compte_id'] == compte_id
