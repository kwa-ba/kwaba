"""Documents of the mobility partners (harmonisation of 26 November 2026, lot 2): which ones each partner needs, the
automatic checks (T-H21), the deposit, the team's decision and the completeness of a record.

Required (driver contract B5 / owner contract B4, record C4):
- driver: identity, licence (3 years old at least, valid), criminal record of less than 3 months, Kwa-Ba training;
- vehicle: registration card, insurance (valid), roadworthiness test (valid);
- owner: identity, and the trade register for a company.
Besides the documents, a driver needs a profile photo validated by the team and a vehicle its 8 photos by angle.

The files (front and back) are deleted as soon as the team decides (checked or refused): only the number, the dates and the details stay.
"""
from datetime import date, timedelta
from io import BytesIO

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from .models import DocumentPartenaireModel

PIECES_REQUISES = {
    'chauffeur': ['identite', 'permis', 'casier', 'formation'],
    'vehicule': ['carte_grise', 'assurance', 'visite_technique'],
    'proprietaire': ['identite'],
}
PIECES_ENTREPRISE = ['rccm']
PIECES_POSSIBLES = {
    'chauffeur': {'identite', 'permis', 'casier', 'formation', 'passeport'},
    'vehicule': {'carte_grise', 'assurance', 'visite_technique'},
    'proprietaire': {'identite', 'rccm'},
}
ANCIENNETE_PERMIS_ANS = 3
CASIER_MOIS = 3
AGE_MINIMUM = 18
ANGLES_PHOTOS = 8  # recommended; 4 are enough to go online (`vehicule_photos_min_publication`, F-11)
PHOTOS_MIN_PUBLICATION = 4
MAX_OCTETS = 10 * 1024 * 1024
LIBELLES = dict(DocumentPartenaireModel.TYPES)


class DocumentErreur(ValueError):
    """A document that cannot be saved or decided as asked; the message (in French) says why, by field."""

    def __init__(self, erreurs: dict[str, str] | str):
        self.erreurs = erreurs if isinstance(erreurs, dict) else {'detail': erreurs}
        super().__init__(' '.join(self.erreurs.values()))


def photos_min_publication() -> int:
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return int(finance.parametre('vehicule_photos_min_publication'))
    except ValueError:
        return PHOTOS_MIN_PUBLICATION


def _ans_avant(jour: date, ans: int) -> date:
    try:
        return jour.replace(year=jour.year - ans)
    except ValueError:  # 29 February
        return jour.replace(year=jour.year - ans, day=28)


def age(naissance: date | None, jour: date | None = None) -> int | None:
    if naissance is None:
        return None
    jour = jour or timezone.localdate()
    return jour.year - naissance.year - ((jour.month, jour.day) < (naissance.month, naissance.day))


def majeur(naissance: date | None) -> bool:
    """T-H4 / T-H21: a driver is 18 at least."""
    a = age(naissance)
    return a is not None and a >= AGE_MINIMUM


# --- Checks (T-H21) ------------------------------------------------------------------------------------------------

def _verifier(objet_type: str, objet_id: int, type_: str, *, numero: str, delivre_le, valide_jusqu_au,
              meta: dict) -> dict:
    """The rules of each document; returns the cleaned meta. Raises DocumentErreur by field."""
    aujourd_hui = timezone.localdate()
    erreurs = {}
    if type_ not in PIECES_POSSIBLES.get(objet_type, set()):
        raise DocumentErreur({'type': 'Cette pièce ne concerne pas ce partenaire.'})
    # F-16: for the licence only the date it was obtained is required; number, categories and validity are optional
    if type_ in ('identite', 'assurance', 'visite_technique', 'passeport'):
        if valide_jusqu_au is None:
            erreurs['valide_jusqu_au'] = 'Indiquez la date de fin de validité.'
        elif valide_jusqu_au < aujourd_hui:
            erreurs['valide_jusqu_au'] = 'Cette pièce a expiré : demandez-en une en cours de validité.'
    if type_ == 'permis' and valide_jusqu_au is not None and valide_jusqu_au < aujourd_hui:
        erreurs['valide_jusqu_au'] = 'Ce permis a expiré : demandez-en un en cours de validité.'
    if type_ in ('carte_grise', 'rccm') and not numero:
        erreurs['numero'] = 'Indiquez le numéro.'
    meta = dict(meta or {})
    if type_ == 'permis':
        meta['categories'] = sorted({str(c).strip().upper() for c in meta.get('categories', []) if str(c).strip()})
        # Minibus of more than 8 passengers: the agent ticks « catégorie D vue » (F-16)
        meta['categorie_d_vue'] = bool(meta.get('categorie_d_vue'))
        if delivre_le is None:
            erreurs['delivre_le'] = "Indiquez la date d'obtention du permis."
        elif delivre_le > _ans_avant(aujourd_hui, ANCIENNETE_PERMIS_ANS):
            erreurs['delivre_le'] = f'Le permis doit avoir {ANCIENNETE_PERMIS_ANS} ans au moins (contrat B5).'
    if type_ == 'casier':
        # F-16: the receipt of the request is enough to go online; the original is expected within 30 days
        meta['recepisse'] = bool(meta.get('recepisse'))
        if delivre_le is None:
            erreurs['delivre_le'] = 'Indiquez la date de délivrance.'
        elif delivre_le > aujourd_hui or delivre_le < aujourd_hui - timedelta(days=30 * CASIER_MOIS):
            erreurs['delivre_le'] = f'Le casier judiciaire doit dater de moins de {CASIER_MOIS} mois.'
    if type_ == 'formation' and delivre_le is None:
        erreurs['delivre_le'] = 'Indiquez la date de la formation.'
    if 'vu_en_original' in meta:
        # F-11: the agent photographs the document during the visit and ticks « vu en original »
        meta['vu_en_original'] = bool(meta['vu_en_original'])
    if type_ == 'carte_grise':
        meta['titulaire'] = ' '.join(str(meta.get('titulaire', '')).split())
        # Registration card in another name (a relative, a spouse, a company…): a warning, never a refusal (F-11)
        meta['lien_titulaire'] = ' '.join(str(meta.get('lien_titulaire', '')).split())[:80]
        if not meta['titulaire']:
            erreurs['meta'] = 'Indiquez le titulaire de la carte grise.'
    if type_ == 'assurance':
        pays = sorted({str(p).strip().upper() for p in meta.get('pays', ['TG']) if len(str(p).strip()) == 2})
        meta['pays'] = pays or ['TG']
        meta['passagers'] = bool(meta.get('passagers', True))
        meta['type'] = str(meta.get('type', '')).strip()[:60]
    if numero and type_ in ('permis', 'carte_grise'):
        # Uniqueness: the same licence or registration card is not the record of two partners
        doublon = (DocumentPartenaireModel.objects.filter(type=type_, actif=True)
                   .exclude(objet_type=objet_type, objet_id=objet_id))
        if any(_normaliser(d.numero) == _normaliser(numero) for d in doublon):
            erreurs['numero'] = 'Ce numéro est déjà enregistré pour un autre partenaire.'
    if erreurs:
        raise DocumentErreur(erreurs)
    return meta


def _normaliser(numero: str) -> str:
    return ''.join(ch for ch in (numero or '').upper() if ch.isalnum())


def _fichier(fichier) -> tuple[ContentFile, str, str]:
    """PDF kept as it is if it really is one; an image is re-encoded as JPEG without metadata (a booby-trapped file
    posing as an image is neutralised)."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    if fichier.size > MAX_OCTETS:
        raise DocumentErreur({'fichier': 'Fichier trop lourd (10 Mo au plus).'})
    debut = fichier.read(5)
    fichier.seek(0)
    if debut == b'%PDF-':
        return ContentFile(fichier.read()), 'pdf', 'application/pdf'
    try:
        with Image.open(fichier) as img:
            if img.format not in {'JPEG', 'PNG', 'WEBP'}:
                raise DocumentErreur({'fichier': 'Formats acceptés : PDF, JPEG, PNG, WebP.'})
            img = ImageOps.exif_transpose(img).convert('RGB')
            img.thumbnail((2400, 2400))
            sortie = BytesIO()
            img.save(sortie, format='JPEG', quality=85, optimize=True)
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise DocumentErreur({'fichier': "Ce fichier n'est ni un PDF ni une image lisible."}) from exc
    return ContentFile(sortie.getvalue()), 'jpg', 'image/jpeg'


# --- Deposit and decision ------------------------------------------------------------------------------------------

def _supprimer_fichiers(doc: DocumentPartenaireModel) -> None:
    for champ in (doc.fichier, doc.fichier_verso):
        if champ:
            champ.delete(save=False)


def deposer(objet_type: str, objet_id: int, type_: str, *, fichier=None, fichier_verso=None, numero: str = '',
            delivre_le=None, valide_jusqu_au=None, meta: dict | None = None, par_id=None) -> DocumentPartenaireModel:
    """A new document, to check by the team; it replaces the one in force of the same type (kept in the history).
    `fichier_verso`: the back of a two-sided document, sent with its front."""
    if fichier_verso and not fichier:
        raise DocumentErreur({'fichier': 'Joignez aussi le recto de la pièce.'})
    numero = ' '.join((numero or '').split())[:60]
    meta = _verifier(objet_type, objet_id, type_, numero=numero, delivre_le=delivre_le,
                     valide_jusqu_au=valide_jusqu_au, meta=meta or {})
    contenu = _fichier(fichier) if fichier else None
    try:
        verso = _fichier(fichier_verso) if fichier_verso else None
    except DocumentErreur as exc:
        raise DocumentErreur({'fichier_verso': exc.erreurs['fichier']}) from exc
    with transaction.atomic():
        for ancien in DocumentPartenaireModel.objects.select_for_update().filter(
                objet_type=objet_type, objet_id=objet_id, type=type_, actif=True):
            _supprimer_fichiers(ancien)
            ancien.actif = False
            ancien.save(update_fields=['actif', 'fichier', 'fichier_verso'])
        doc = DocumentPartenaireModel(objet_type=objet_type, objet_id=objet_id, type=type_, numero=numero,
                                      delivre_le=delivre_le, valide_jusqu_au=valide_jusqu_au, meta=meta,
                                      depose_par_id=par_id)
        if contenu:
            doc.type_contenu = contenu[2]
            doc.fichier.save(f'piece.{contenu[1]}', contenu[0], save=False)
        if verso:
            doc.type_contenu_verso = verso[2]
            doc.fichier_verso.save(f'verso.{verso[1]}', verso[0], save=False)
        doc.save()
    return doc


def decider(document: DocumentPartenaireModel, *, decision: str, motif: str = '', par_id=None) -> DocumentPartenaireModel:
    """The team checks the document against the original (« verifie ») or refuses it with a reason; either way the
    file is deleted (decision of 28 November 2026)."""
    if decision not in ('verifie', 'refuse'):
        raise DocumentErreur({'decision': 'Décision attendue : verifie ou refuse.'})
    motif = ' '.join((motif or '').split())[:500]
    if decision == 'refuse' and len(motif) < 10:
        raise DocumentErreur({'motif': 'Expliquez le refus (10 caractères au moins) : le partenaire le lira.'})
    if not document.actif:
        raise DocumentErreur('Cette pièce a été remplacée.')
    if document.statut != 'soumis':
        raise DocumentErreur('Cette pièce a déjà été contrôlée.')
    if decision == 'verifie' and document.valide_jusqu_au and document.valide_jusqu_au < timezone.localdate():
        raise DocumentErreur('Cette pièce a expiré entre-temps : demandez-en une nouvelle.')
    _supprimer_fichiers(document)
    document.statut, document.motif_refus = decision, motif if decision == 'refuse' else ''
    document.verifie_par_id, document.verifie_le = par_id, timezone.now()
    document.save(update_fields=['statut', 'motif_refus', 'verifie_par_id', 'verifie_le', 'fichier', 'fichier_verso'])
    if decision == 'verifie' and document.objet_type == 'vehicule':
        from apps.locations import api as locations  # local import: the vehicles are in the module locations

        locations.suivre_echeance(document.objet_id, document.type, document.valide_jusqu_au)
    return document


# --- Completeness of a record --------------------------------------------------------------------------------------

def _etat(doc: DocumentPartenaireModel | None, aujourd_hui: date) -> str:
    if doc is None:
        return 'manquant'
    if doc.valide_jusqu_au and doc.valide_jusqu_au < aujourd_hui:
        return 'expire'
    return doc.statut


def fiche_document(d: DocumentPartenaireModel) -> dict:
    return {'id': str(d.id), 'type': d.type, 'libelle': LIBELLES[d.type], 'numero': d.numero,
            'delivre_le': d.delivre_le, 'valide_jusqu_au': d.valide_jusqu_au, 'meta': d.meta, 'statut': d.statut,
            'motif_refus': d.motif_refus, 'fichier': bool(d.fichier), 'fichier_verso': bool(d.fichier_verso), 'actif': d.actif, 'depose_le': d.depose_le,
            'verifie_le': d.verifie_le}


def pieces_requises(objet_type: str, *, entreprise: bool = False) -> list[str]:
    return PIECES_REQUISES[objet_type] + (PIECES_ENTREPRISE if objet_type == 'proprietaire' and entreprise else [])


def dossier(objet_type: str, objet_id: int, *, entreprise: bool = False, autres: dict[str, bool] | None = None) -> dict:
    """The record of a partner: each required document and its state (manquant, soumis, verifie, refuse, expire),
    the other requirements (`autres`: e.g. {'photo_validee': True}) and whether everything is in order."""
    aujourd_hui = timezone.localdate()
    en_vigueur = {d.type: d for d in DocumentPartenaireModel.objects.filter(objet_type=objet_type, objet_id=objet_id,
                                                                            actif=True)}
    pieces = []
    for type_ in pieces_requises(objet_type, entreprise=entreprise):
        d = en_vigueur.get(type_)
        pieces.append({'type': type_, 'libelle': LIBELLES[type_], 'etat': _etat(d, aujourd_hui),
                       'document': fiche_document(d) if d else None})
    autres = autres or {}
    manquants = [p['libelle'] for p in pieces if p['etat'] != 'verifie'] + [k for k, ok in autres.items() if not ok]
    return {'objet_type': objet_type, 'objet_id': objet_id, 'pieces': pieces, 'autres': autres,
            'manquants': manquants, 'complet': not manquants}


def historique(objet_type: str, objet_id: int) -> list[dict]:
    return [fiche_document(d) for d in DocumentPartenaireModel.objects.filter(objet_type=objet_type,
                                                                               objet_id=objet_id)[:50]]


def a_controler(limite: int = 100) -> list[dict]:
    """Documents waiting for the team (the « À traiter » queue), oldest first."""
    return [{**fiche_document(d), 'objet_type': d.objet_type, 'objet_id': d.objet_id}
            for d in DocumentPartenaireModel.objects.filter(actif=True, statut='soumis').order_by('depose_le')[:limite]]
