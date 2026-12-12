"""Daily pass of the mobility workflow (lot 3): expiry alerts and automatic suspension (T-H17, after KA-T07 of
2 November), end of the grace period of the records online before the workflow, re-verification every 12 months
(T-H23).

- A checked document (insurance, roadworthiness test, licence, identity, travel document…) ending within 30, 15 or 7
  days: one email at each step to the partner and to the team of the « Mobilité » section.
- A document past its date: the partner it belongs to is suspended (a vehicle for its insurance or test, a driver for
  their licence or identity); the travel document only takes the cross-border clearance away (computed).
- A partner online under the grace period, once it is over: kept online if their record is complete, checked and
  their contract signed, otherwise suspended.
- A partner checked more than 12 months ago: the team is told once (« À revérifier » queue).
"""
import logging
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from . import verification
from .models import AlerteExpirationModel, DocumentPartenaireModel, VerificationPartenaireModel

logger = logging.getLogger('apps.mobilite')

PALIERS = (7, 15, 30)
# Documents whose end takes the partner offline at once (F-14: for safety, the insurance and the licence only); the
# roadworthiness test is tolerated 7 days with an appointment (decision 15); the travel document ends the clearance
SUSPENDENT = {'permis', 'assurance'}


def _envoyer(gabarit: str, sujet: str, destinataires: list[str], contexte: dict) -> None:
    from apps.paiements import api as paiements  # local import: the emails go through the payments module helper

    destinataires = [d for d in dict.fromkeys(destinataires) if d]
    if destinataires:
        paiements.envoyer_email(f'emails/mobilite/{gabarit}.txt', sujet, destinataires, contexte)


def _equipe() -> list[str]:
    from apps.users import api as users  # local import: users is read at the call only

    return users.emails_admins_section('mobilite')


def _palier(jours: int) -> int | None:
    return next((p for p in PALIERS if jours <= p), None)


def alerter() -> int:
    """J-30 / J-15 / J-7: one email per step and per document (the latest step reached if the pass was missed)."""
    aujourd_hui = timezone.localdate()
    envoyes = 0
    for doc in DocumentPartenaireModel.objects.filter(actif=True, statut='verifie', valide_jusqu_au__gte=aujourd_hui,
                                                      valide_jusqu_au__lte=aujourd_hui + timedelta(days=PALIERS[-1])):
        jours = (doc.valide_jusqu_au - aujourd_hui).days
        palier = _palier(jours)
        if palier is None or AlerteExpirationModel.objects.filter(document=doc, palier__lte=palier).exists():
            continue
        AlerteExpirationModel.objects.create(document=doc, palier=palier)
        contexte = {'piece': doc.get_type_display(), 'partenaire': verification.libelle(doc.objet_type, doc.objet_id),
                    'echeance': doc.valide_jusqu_au.strftime('%d/%m/%Y'), 'jours': jours}
        try:
            _envoyer('echeance', f"[Kwa-Ba] {contexte['piece']} : fin le {contexte['echeance']}",
                     verification.contacts(doc.objet_type, doc.objet_id) + _equipe(), contexte)
            envoyes += 1
        except Exception:
            logger.exception('Alerte d\'échéance non envoyée (%s)', doc.pk)
    return envoyes


def suspendre_expires() -> int:
    """A document past its date takes its partner offline, once (step 0 recorded)."""
    aujourd_hui = timezone.localdate()
    suspendus = 0
    from . import api

    tolerance = api.visite_technique_tolerance_jours()
    for doc in DocumentPartenaireModel.objects.filter(actif=True, type__in={*SUSPENDENT, 'visite_technique', 'passeport'},
                                                      valide_jusqu_au__lt=aujourd_hui):
        if AlerteExpirationModel.objects.filter(document=doc, palier=0).exists():
            continue
        if doc.type == 'visite_technique':
            rdv = (_vehicule(doc.objet_id) or {}).get('visite_technique_rdv')
            if rdv and (aujourd_hui - doc.valide_jusqu_au).days <= tolerance:
                continue  # online up to 7 days with an appointment
        AlerteExpirationModel.objects.create(document=doc, palier=0)
        if doc.type == 'passeport':
            _retirer_habilitation(doc)
            continue
        if not verification.en_ligne(doc.objet_type, doc.objet_id):
            continue
        motif = f"{doc.get_type_display()} expirée le {doc.valide_jusqu_au:%d/%m/%Y}"
        verification.suspendre(doc.objet_type, doc.objet_id, motif=motif)
        suspendus += 1
        contexte = {'partenaire': verification.libelle(doc.objet_type, doc.objet_id), 'motif': motif}
        try:
            _envoyer('suspension', f"[Kwa-Ba] Suspendu : {contexte['partenaire']}",
                     verification.contacts(doc.objet_type, doc.objet_id) + _equipe(), contexte)
        except Exception:
            logger.exception('Email de suspension non envoyé (%s)', doc.pk)
    return suspendus


def _vehicule(vehicule_id) -> dict | None:
    from apps.locations import api as locations  # local import: the vehicles are in the module locations

    return locations.vehicule(vehicule_id)


def _retirer_habilitation(doc: DocumentPartenaireModel) -> None:
    """F-14: an expired travel document deactivates the cross-border clearance; the driver stays active in Togo."""
    from .models import HabilitationTransfrontaliereModel

    if HabilitationTransfrontaliereModel.objects.filter(chauffeur_id=doc.objet_id, actif=True).update(actif=False):
        contexte = {'partenaire': verification.libelle(doc.objet_type, doc.objet_id),
                    'motif': f"Pièce de voyage expirée le {doc.valide_jusqu_au:%d/%m/%Y} : habilitation pour l'étranger "
                             "désactivée (le chauffeur reste actif au Togo)"}
        try:
            _envoyer('suspension', f"[Kwa-Ba] Habilitation désactivée : {contexte['partenaire']}",
                     verification.contacts(doc.objet_type, doc.objet_id) + _equipe(), contexte)
        except Exception:
            logger.exception("Email d'habilitation désactivée non envoyé (%s)", doc.pk)


def relancer_recepisses() -> int:
    """F-14 / F-16: a criminal record accepted on its receipt never suspends; the partner and the team are reminded
    once, 30 days (setting) after it, to bring the original."""
    from . import api

    limite = timezone.now() - timedelta(days=api.casier_recepisse_delai_jours())
    relances = 0
    for doc in DocumentPartenaireModel.objects.filter(actif=True, type='casier', meta__recepisse=True, depose_le__lte=limite):
        if not cache.add(f'mobilite:recepisse:{doc.pk}', 1, 400 * 86400):
            continue
        contexte = {'piece': "Casier judiciaire (récépissé de demande)",
                    'partenaire': verification.libelle(doc.objet_type, doc.objet_id),
                    'echeance': timezone.localtime(doc.depose_le).strftime('%d/%m/%Y'), 'jours': 0}
        try:
            _envoyer('echeance', f"[Kwa-Ba] Casier judiciaire : original attendu ({contexte['partenaire']})",
                     verification.contacts(doc.objet_type, doc.objet_id) + _equipe(), contexte)
            relances += 1
        except Exception:
            logger.exception('Relance du récépissé non envoyée (%s)', doc.pk)
    return relances


def fin_de_grace() -> dict:
    """The records online before the workflow: kept if complete, checked and signed, suspended otherwise."""
    aujourd_hui = timezone.localdate()
    gardes = suspendus = 0
    # Owners first: a vehicle needs its owner online
    ordre = {'proprietaire': 0, 'chauffeur': 1, 'vehicule': 2}
    # Without the grace period (R4, production), every record still under it is decided at once
    sous_grace = VerificationPartenaireModel.objects.filter(statut=verification.EN_LIGNE, grace_jusqu_au__isnull=False)
    if verification.grace_active():
        sous_grace = sous_grace.filter(grace_jusqu_au__lt=aujourd_hui)
    lignes = sorted(sous_grace, key=lambda v: ordre[v.objet_type])
    for v in lignes:
        try:
            verification._verifier_publiable(v)
        except verification.VerificationErreur as exc:
            verification.suspendre(v.objet_type, v.objet_id, motif=f'Délai de grâce écoulé : {exc}')
            suspendus += 1
            continue
        v.grace_jusqu_au = None
        v.save(update_fields=['grace_jusqu_au', 'maj_le'])
        gardes += 1
    return {'grace_gardes': gardes, 'grace_suspendus': suspendus}


def reverifier() -> int:
    """T-H23: a partner checked more than 12 months ago is shown to the team once a year."""
    limite = timezone.localdate() - timedelta(days=verification.REVERIFICATION_JOURS)
    a_revoir = [v for v in VerificationPartenaireModel.objects.filter(statut=verification.EN_LIGNE,
                                                                      derniere_verification_le__lte=limite)
                if cache.add(f'mobilite:reverifier:{v.pk}:{v.derniere_verification_le:%Y}', 1, 400 * 86400)]
    if a_revoir:
        try:
            _envoyer('reverification', f'[Kwa-Ba] {len(a_revoir)} partenaire(s) à revérifier', _equipe(),
                     {'partenaires': [verification.libelle(v.objet_type, v.objet_id) for v in a_revoir]})
        except Exception:
            logger.exception('Rappel de revérification non envoyé')
    return len(a_revoir)


def passe() -> dict:
    stats = {}
    for nom, etape in (('alertes_echeance', alerter), ('suspendus_echeance', suspendre_expires),
                       ('relances_recepisse', relancer_recepisses), ('a_reverifier', reverifier)):
        try:
            stats[nom] = etape()
        except Exception:
            logger.exception('Passe mobilité : %s en échec', nom)
    try:
        stats.update(fin_de_grace())
    except Exception:
        logger.exception('Passe mobilité : fin de la période de grâce en échec')
    return stats
