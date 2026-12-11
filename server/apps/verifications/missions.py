"""Field missions of the verifications: listings to visit and identity documents to check remotely."""
from apps.paiements import api as paiements
from apps.terrain.api import TypeMission, nom
from apps.users import api as users

from . import services as verifications
from .models import PieceIdentiteModel, VisiteModel
from .views import _piece_json, pieces_avec_nb_annonces, visites_json


# --- Listings to visit ------------------------------------------------------------------------------------------

def _logements() -> list[dict]:
    return visites_json(verifications.annonces_a_visiter())


def _logement_resume(v: dict) -> dict:
    return {
        'titre': v['name'], 'sous_titre': f"{v['type_libelle']} · {v['hote']['nom'] or v['hote']['email']}",
        'ville': v['city'], 'adresse': v['location'], 'date': v['cree_le'],
        'photo': next(iter(v['photos']), None),
        'etiquette': 'Modifiée après vérification' if v['modifiee_apres_verification'] else 'Nouvelle annonce',
    }


def _logement_detail(v: dict) -> dict:
    early = verifications.early_visit(v['id'])
    return {
        'logement': v,
        'controles': VisiteModel.CONTROLES, 'max_photos': verifications.MAX_PHOTOS_VISITE,
        'early_visit': {'start': early.start} if early else None,
    }


# --- Photos added after the visit, checked from a distance ------------------------------------------------------

def _photos() -> list[dict]:
    return verifications.annonces_photos_a_controler()


def _photos_resume(a: dict) -> dict:
    hote = users.compte(a['host_id'])
    nombre = len(a['photos_a_controler'])
    return {
        'titre': a['name'], 'sous_titre': f"{a['type_libelle']} · {nom(hote)}", 'ville': a['city'], 'adresse': '',
        'date': a['mis_a_jour_le'], 'photo': next(iter(a['photos_a_controler']), None),
        'etiquette': f"{nombre} photo{'s' if nombre > 1 else ''} ajoutée{'s' if nombre > 1 else ''}",
    }


def _photos_detail(a: dict) -> dict:
    hote = users.compte(a['host_id'])
    return {'photos': {
        'id': str(a['id']), 'name': a['name'], 'city': a['city'], 'type_libelle': a['type_libelle'],
        'hote': {'nom': nom(hote), 'email': hote.email if hote else ''},
        'ajoutees': a['photos_a_controler'],
        'deja_verifiees': [u for u in a['images'] if u not in a['photos_a_controler']],
        'legendes': a['legendes_photos'],
    }, 'controles': verifications.CONTROLES_PHOTOS}


# --- Identity documents to check remotely ---------------------------------------------------------------------

def _pieces() -> list[PieceIdentiteModel]:
    return pieces_avec_nb_annonces(verifications.pieces_a_controler())


def _piece_resume(p: PieceIdentiteModel) -> dict:
    return {
        'titre': nom(p.compte_hote), 'sous_titre': p.get_type_piece_display(), 'ville': '', 'adresse': '',
        'date': p.soumise_le, 'photo': None, 'etiquette': 'À distance',
    }


def _piece_detail(p: PieceIdentiteModel) -> dict:
    hote = p.compte_hote
    return {
        'piece': {
            **_piece_json(p),
            'hote': {'id': str(hote.id), 'nom': nom(hote), 'email': hote.email, 'telephone': hote.phone,
                     'inscrit_le': hote.date_joined},
            'nb_annonces': getattr(p, 'nb_annonces', None),
            # Compared with the document: the money must go to the person checked
            'titulaire_versement': paiements.titulaire_versement(hote.id),
        },
        'controles': verifications.CONTROLES_PIECE,
    }


TYPES_MISSIONS = [
    # Deadlines: a remote check of a document within a day, added photos within two, a visit on site within three
    TypeMission('logement', 'Logements à visiter', _logements, lambda v: v['id'], _logement_resume, _logement_detail,
                delai_heures=72),
    TypeMission('piece', "Pièces d'identité", _pieces, lambda p: p.hote_id, _piece_resume, _piece_detail,
                delai_heures=24),
    TypeMission('photos', 'Photos à contrôler', _photos, lambda a: a['id'], _photos_resume, _photos_detail,
                delai_heures=48),
]
