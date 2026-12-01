"""Verification and publication workflow of the mobility partners (harmonisation of 26 November 2026, lot 3: T-H7).

    Inscrit ── soumettre (every required document deposited) ──▶ Visite planifiée
    Visite planifiée ── valider (record complete and checked by an agent) ──▶ Vérifié
    Vérifié ── contract signed (B5 driver, B4 owner; a vehicle follows its owner's contract) ──▶ Contrat signé
    Contrat signé ── publier (an agent; a vehicle needs its owner published) ──▶ Publié
    any ── suspendre (an agent, or automatic: expired document, grace period over) ──▶ Suspendu
    Suspendu ── reactiver (same conditions as publishing) ──▶ Publié

Golden rule: nothing is online without a checked record and a signed contract. The module of each partner keeps its
own `actif` flag (offered vehicle, driver receiving rides, active owner): publishing sets it, suspending clears it, and
the offers also exclude every partner whose workflow is not « Publié ». A partner without a workflow row predates it
and is handled by the migration (grace period) — every record created since gets its row.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import documents
from .models import EtapeVerificationModel, VerificationPartenaireModel

LIBELLES = dict(VerificationPartenaireModel.STATUTS)
EN_LIGNE = 'publie'
REVERIFICATION_JOURS = 365


class VerificationErreur(ValueError):
    """A step refused, the message (in French) says why."""


# --- Reading the partners through their modules ------------------------------------------------------------------

def _modules():
    from apps.contrats import api as contrats  # local imports: the partners live in their modules
    from apps.locations import api as locations
    from apps.transferts import api as transferts

    return contrats, locations, transferts


def contrat_signe(objet_type: str, objet_id: int) -> bool:
    """B5 for a driver, B4 for an owner; a vehicle is covered by its owner's B4."""
    contrats, locations, _ = _modules()
    if objet_type == 'chauffeur':
        return contrats.partenaire_a_signe('chauffeur', objet_id)
    if objet_type == 'proprietaire':
        return contrats.partenaire_a_signe('loueur', objet_id)
    v = locations.vehicule(objet_id) or {}
    return bool(v.get('proprietaire_id')) and contrats.partenaire_a_signe('loueur', v['proprietaire_id'])


def _activer(objet_type: str, objet_id: int, actif: bool) -> None:
    _, locations, transferts = _modules()
    if objet_type == 'chauffeur':
        transferts.activer_chauffeur(objet_id, actif)
    elif objet_type == 'vehicule':
        locations.activer_vehicule(objet_id, actif)
    else:
        locations.activer_proprietaire(objet_id, actif)


def libelle(objet_type: str, objet_id: int) -> str:
    _, locations, transferts = _modules()
    if objet_type == 'chauffeur':
        c = transferts.fiche_chauffeur(objet_id) or {}
        return f"{c.get('prenom', '')} {c.get('nom', '')}".strip() or f'Chauffeur {objet_id}'
    if objet_type == 'vehicule':
        v = locations.vehicule(objet_id) or {}
        return ' · '.join(x for x in (v.get('nom'), v.get('immatriculation'), v.get('proprietaire_nom')) if x) or f'Véhicule {objet_id}'
    return (locations.proprietaire(objet_id) or {}).get('nom') or f'Propriétaire {objet_id}'


def contacts(objet_type: str, objet_id: int) -> list[str]:
    """Who receives the partner's emails: the driver, the owner (also for their vehicles)."""
    _, locations, transferts = _modules()
    if objet_type == 'chauffeur':
        email = (transferts.fiche_chauffeur(objet_id) or {}).get('email')
    else:
        proprietaire_id = objet_id if objet_type == 'proprietaire' else (locations.vehicule(objet_id) or {}).get('proprietaire_id')
        email = (locations.proprietaire(proprietaire_id) or {}).get('email') if proprietaire_id else ''
    return [email] if email else []


def telephone(objet_type: str, objet_id: int) -> str:
    """The partner's phone (WhatsApp), the owner's for a vehicle: the agent calls or writes about an expiry."""
    _, locations, transferts = _modules()
    if objet_type == 'chauffeur':
        return (transferts.fiche_chauffeur(objet_id) or {}).get('telephone', '')
    proprietaire_id = objet_id if objet_type == 'proprietaire' else (locations.vehicule(objet_id) or {}).get('proprietaire_id')
    return (locations.proprietaire(proprietaire_id) or {}).get('telephone', '') if proprietaire_id else ''


def echeances(jours: int = 30) -> list[dict]:
    """Decision of 1 December 2026 (F-14): the documents checked ending within 30 days, for the agent who calls the
    partner or writes on WhatsApp (the alerts go by email)."""
    from .models import DocumentPartenaireModel

    aujourd_hui = timezone.localdate()
    lignes = []
    for d in DocumentPartenaireModel.objects.filter(actif=True, statut='verifie', valide_jusqu_au__gte=aujourd_hui,
                                                    valide_jusqu_au__lte=aujourd_hui + timedelta(days=jours)
                                                    ).order_by('valide_jusqu_au'):
        lignes.append({'objet_type': d.objet_type, 'objet_id': d.objet_id, 'libelle': libelle(d.objet_type, d.objet_id),
                       'piece': d.get_type_display(), 'echeance': d.valide_jusqu_au,
                       'jours': (d.valide_jusqu_au - aujourd_hui).days,
                       'telephone': telephone(d.objet_type, d.objet_id)})
    return lignes


# --- State -------------------------------------------------------------------------------------------------------

def etat(objet_type: str, objet_id: int, *, creer: bool = True) -> VerificationPartenaireModel | None:
    if creer:
        return VerificationPartenaireModel.objects.get_or_create(objet_type=objet_type, objet_id=int(objet_id))[0]
    return VerificationPartenaireModel.objects.filter(objet_type=objet_type, objet_id=int(objet_id)).first()


def fiche(v: VerificationPartenaireModel) -> dict:
    return {'statut': v.statut, 'statut_libelle': LIBELLES[v.statut], 'visite_prevue_le': v.visite_prevue_le,
            'verifie_le': v.verifie_le, 'publie_le': v.publie_le, 'suspendu_le': v.suspendu_le,
            'suspendu_motif': v.suspendu_motif, 'grace_jusqu_au': v.grace_jusqu_au,
            'derniere_verification_le': v.derniere_verification_le, 'contrat_signe': contrat_signe(v.objet_type, v.objet_id),
            'etapes': [{'avant': e.avant, 'apres': e.apres, 'par_id': e.par_id, 'motif': e.motif, 'le': e.le}
                       for e in v.etapes.all()[:20]]}


def grace_active() -> bool:
    """The grace period counts only when switched on (R4: for the tests, `mobilite_delai_grace_actif`, off in
    production). Off, a partner under grace is not online: only « Publié » without grace is."""
    from apps.finance import api as finance

    try:
        return finance.parametre('mobilite_delai_grace_actif') > 0
    except ValueError:
        return False


def hors_ligne(objet_type: str) -> set[int]:
    """Partners whose workflow is not « Publié » (or still under a grace period that does not count): excluded from
    the offers (rides, catalogue, assignment)."""
    lignes = VerificationPartenaireModel.objects.filter(objet_type=objet_type)
    if grace_active():
        lignes = lignes.exclude(statut=EN_LIGNE)
    else:
        lignes = lignes.exclude(statut=EN_LIGNE, grace_jusqu_au__isnull=True)
    return set(lignes.values_list('objet_id', flat=True))


def en_ligne(objet_type: str, objet_id: int) -> bool:
    v = etat(objet_type, objet_id, creer=False)
    return v is None or (v.statut == EN_LIGNE and (v.grace_jusqu_au is None or grace_active()))


def _passer(v: VerificationPartenaireModel, apres: str, *, par_id=None, motif: str = '', **champs) -> VerificationPartenaireModel:
    avant = v.statut
    for cle, valeur in champs.items():
        setattr(v, cle, valeur)
    v.statut = apres
    v.save()
    EtapeVerificationModel.objects.create(verification=v, avant=avant, apres=apres, par_id=par_id, motif=motif[:300])
    return v


def _dossier(objet_type: str, objet_id: int) -> dict:
    from . import api

    return api.dossier_partenaire(objet_type, objet_id)


def _verifier_publiable(v: VerificationPartenaireModel) -> None:
    """Golden rule: a complete record checked, a signed contract; a vehicle also needs its owner online."""
    d = _dossier(v.objet_type, v.objet_id)
    if not d['complet']:
        raise VerificationErreur(f"Dossier incomplet : {', '.join(d['manquants'])}.")
    if not contrat_signe(v.objet_type, v.objet_id):
        raise VerificationErreur('Contrat non signé (B5 pour un chauffeur, B4 pour un propriétaire et ses véhicules).')
    if v.objet_type == 'vehicule':
        _, locations, _ = _modules()
        proprietaire_id = (locations.vehicule(v.objet_id) or {}).get('proprietaire_id')
        if not proprietaire_id or not en_ligne('proprietaire', proprietaire_id):
            raise VerificationErreur("Le propriétaire du véhicule doit d'abord être publié.")


# --- Steps -------------------------------------------------------------------------------------------------------

def soumettre(objet_type: str, objet_id: int, *, par_id=None, visite_prevue_le=None) -> VerificationPartenaireModel:
    """« Soumettre pour vérification »: every required document deposited (none missing, none refused)."""
    with transaction.atomic():
        v = VerificationPartenaireModel.objects.select_for_update().get(pk=etat(objet_type, objet_id).pk)
        if v.statut not in ('inscrit', 'suspendu'):
            raise VerificationErreur(f"Déjà au statut « {LIBELLES[v.statut]} ».")
        d = _dossier(objet_type, objet_id)
        absentes = [p['libelle'] for p in d['pieces'] if p['etat'] in ('manquant', 'refuse', 'expire')]
        if absentes:
            raise VerificationErreur(f"Pièces à déposer d'abord : {', '.join(absentes)}.")
        return _passer(v, 'visite_planifiee', par_id=par_id, visite_prevue_le=visite_prevue_le)


def planifier(objet_type: str, objet_id: int, quand, *, par_id=None) -> VerificationPartenaireModel:
    v = etat(objet_type, objet_id)
    if v.statut != 'visite_planifiee':
        raise VerificationErreur('Soumettez d\'abord le dossier pour vérification.')
    v.visite_prevue_le = quand
    v.save(update_fields=['visite_prevue_le', 'maj_le'])
    return v


def valider(objet_type: str, objet_id: int, *, par_id) -> VerificationPartenaireModel:
    """The agent checked the originals at the visit (vehicle) or the interview and driving test (driver)."""
    with transaction.atomic():
        v = VerificationPartenaireModel.objects.select_for_update().get(pk=etat(objet_type, objet_id).pk)
        if v.statut != 'visite_planifiee':
            raise VerificationErreur("La vérification suit la visite planifiée.")
        d = _dossier(objet_type, objet_id)
        if not d['complet']:
            raise VerificationErreur(f"Dossier incomplet : {', '.join(d['manquants'])}.")
        maintenant = timezone.now()
        v = _passer(v, 'verifie', par_id=par_id, verifie_le=maintenant, verifie_par_id=par_id,
                    derniere_verification_le=timezone.localdate())
        if contrat_signe(objet_type, objet_id):
            v = _passer(v, 'contrat_signe', motif='Contrat déjà signé')
    return v


def suivre_contrat(objet_type: str, objet_id: int) -> None:
    """A contract was just signed (contrats module): a checked driver or owner moves to « Contrat signé », and so do
    the checked vehicles of that owner."""
    _, locations, _ = _modules()
    cibles = [(objet_type, objet_id)]
    if objet_type == 'proprietaire':
        cibles += [('vehicule', vid) for vid in locations.vehicules_du_proprietaire(objet_id)]
    for t, i in cibles:
        v = etat(t, i, creer=False)
        if v and v.statut == 'verifie' and contrat_signe(t, i):
            _passer(v, 'contrat_signe', motif='Contrat signé en ligne')


def publier(objet_type: str, objet_id: int, *, par_id) -> VerificationPartenaireModel:
    """« Publier » by an agent (Edoh, Gilles): the vehicle is offered, the driver receives rides, the owner is active.
    Also the reactivation of a suspended partner, under the same conditions."""
    with transaction.atomic():
        v = VerificationPartenaireModel.objects.select_for_update().get(pk=etat(objet_type, objet_id).pk)
        if v.statut not in ('contrat_signe', 'suspendu'):
            raise VerificationErreur('Publiable une fois vérifié et le contrat signé.')
        if v.statut == 'suspendu' and not v.verifie_le:
            raise VerificationErreur("Ce partenaire n'a jamais été vérifié : soumettez son dossier.")
        _verifier_publiable(v)
        _activer(objet_type, objet_id, True)
        return _passer(v, EN_LIGNE, par_id=par_id, publie_le=timezone.now(), publie_par_id=par_id, grace_jusqu_au=None,
                       suspendu_le=None, suspendu_motif='')


def suspendre(objet_type: str, objet_id: int, *, motif: str, par_id=None) -> VerificationPartenaireModel:
    """Withdrawn: by an agent with a reason, or automatically (expired document, grace period over). An owner takes
    their vehicles offline with them."""
    motif = ' '.join((motif or '').split())
    if len(motif) < 5:
        raise VerificationErreur('Indiquez le motif de la suspension.')
    with transaction.atomic():
        v = VerificationPartenaireModel.objects.select_for_update().get(pk=etat(objet_type, objet_id).pk)
        if v.statut == 'suspendu':
            return v
        _activer(objet_type, objet_id, False)
        v = _passer(v, 'suspendu', par_id=par_id, motif=motif, suspendu_le=timezone.now(), suspendu_motif=motif[:300])
    if objet_type == 'proprietaire':
        _, locations, _ = _modules()
        for vid in locations.vehicules_du_proprietaire(objet_id):
            if en_ligne('vehicule', vid):
                suspendre('vehicule', vid, motif=f'Propriétaire suspendu : {motif}', par_id=par_id)
    return v


def a_traiter() -> dict:
    """The common « À traiter » queue: partners to verify, contracts to sign, to publish, to re-verify, suspended."""
    aujourd_hui = timezone.localdate()
    lignes = {cle: [] for cle in ('a_verifier', 'contrats_a_signer', 'a_publier', 'a_reverifier', 'suspendus', 'en_grace')}
    for v in VerificationPartenaireModel.objects.order_by('maj_le'):
        ligne = {'objet_type': v.objet_type, 'objet_id': v.objet_id, 'libelle': libelle(v.objet_type, v.objet_id),
                 'statut': v.statut, 'visite_prevue_le': v.visite_prevue_le, 'grace_jusqu_au': v.grace_jusqu_au,
                 'suspendu_motif': v.suspendu_motif}
        if v.statut == 'visite_planifiee':
            lignes['a_verifier'].append(ligne)
        elif v.statut == 'verifie':
            lignes['contrats_a_signer'].append(ligne)
        elif v.statut == 'contrat_signe':
            lignes['a_publier'].append(ligne)
        elif v.statut == 'suspendu':
            lignes['suspendus'].append(ligne)
        elif v.statut == EN_LIGNE:
            if v.grace_jusqu_au:
                lignes['en_grace'].append(ligne)
            elif v.derniere_verification_le and (aujourd_hui - v.derniere_verification_le).days >= REVERIFICATION_JOURS:
                lignes['a_reverifier'].append(ligne)
    lignes['pieces'] = documents.a_controler()
    lignes['echeances'] = echeances()
    return lignes
