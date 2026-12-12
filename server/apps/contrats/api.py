import uuid
from collections.abc import Iterable

from . import preinscription
from django.db.models import Exists, OuterRef

from .models import ContratModel
from .services import ContratErreur, inviter_hotes_a_signer, signature_png

__all__ = ['ContratErreur', 'condition_contrat_signe', 'hote_a_signe', 'hotes_ayant_signe', 'inviter_hotes_a_signer', 'partenaire_a_signe',
           'preinscription_requise', 'signature_png']


def hote_a_signe(hote_id: uuid.UUID) -> bool:
    return ContratModel.objects.filter(hote_id=hote_id, statut='signe').exists()


def hotes_ayant_signe(hote_ids: Iterable[uuid.UUID], types: tuple[str, ...] = ('hote', 'hotel')) -> set[uuid.UUID]:
    return set(ContratModel.objects.filter(hote_id__in=list(hote_ids), type__in=types, statut='signe')
               .values_list('hote_id', flat=True))


def ids_preinscrits() -> set[uuid.UUID]:
    return preinscription.ids_preinscrits()


def preinscription_requise(utilisateur) -> bool:
    return preinscription.requise(utilisateur)


def condition_contrat_signe(champ_hote: str = 'host_id') -> Exists:
    """SQL condition: the host (field `champ_hote` of the outer query) signed their agreement."""
    return Exists(ContratModel.objects.filter(hote_id=OuterRef(champ_hote), statut='signe'))


def partenaire_a_signe(type_contrat: str, partie_id) -> bool:
    """A mobility partner signed their contract: B5 (`chauffeur`, the driver record id) or B4 (`loueur`, the owner
    record id)."""
    champ = {'chauffeur': 'chauffeur_id', 'loueur': 'loueur_id'}[type_contrat]
    return ContratModel.objects.filter(type=type_contrat, statut='signe', **{champ: partie_id}).exists()
