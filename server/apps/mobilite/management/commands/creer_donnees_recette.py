"""Records of the acceptance tests on the preprod (demande finale mobilité, recette of 12-13 December 2026): a test
owner with five vehicles of the five ranges, and a partner driver, all with their documents checked and published.
The rental opens (and the transfers have a driver to assign). Idempotent, refused in production.

Each module creates its own records (locations, transferts); this one checks their documents and publishes them, with
the reason in the history of the workflow: they are test records, not partners checked by an agent.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.locations import api as locations
from apps.transferts import api as transferts
from apps.users import api as users
from config.demo import refuser_en_production

from ... import verification
from ...models import DocumentPartenaireModel, EtapeVerificationModel

MOTIF = 'Données de recette (creer_donnees_recette)'


def _piece(objet_type: str, objet_id: int, type_: str, *, fin=None, numero: str = '', delivre_le=None, meta=None):
    if DocumentPartenaireModel.objects.filter(objet_type=objet_type, objet_id=objet_id, type=type_, actif=True,
                                              statut='verifie').exists():
        return
    DocumentPartenaireModel.objects.create(
        objet_type=objet_type, objet_id=objet_id, type=type_, statut='verifie', numero=numero, valide_jusqu_au=fin,
        delivre_le=delivre_le or timezone.localdate() - timedelta(days=30),
        meta={**(meta or {}), 'vu_en_original': True}, verifie_le=timezone.now())


def _publier(objet_type: str, objet_id: int) -> None:
    v = verification.etat(objet_type, objet_id)
    if v.statut == verification.EN_LIGNE:
        return
    EtapeVerificationModel.objects.create(verification=v, avant=v.statut, apres=verification.EN_LIGNE, motif=MOTIF)
    maintenant = timezone.now()
    v.statut, v.verifie_le, v.publie_le = verification.EN_LIGNE, maintenant, maintenant
    v.derniere_verification_le, v.grace_jusqu_au = timezone.localdate(), None
    v.save()


def _compte(email: str):
    if not email:
        return None
    compte = users.compte_par_email(email)
    if compte is None:
        raise SystemExit(f"Aucun compte Kwa-Ba actif avec l'email {email}.")
    return compte.id


class Command(BaseCommand):
    help = ('Crée et publie les fiches de la recette de la mobilité : un propriétaire et cinq véhicules (citadine, '
            'berline, SUV, 4x4, minibus), un chauffeur partenaire (idempotent, refusé en production).')

    def add_arguments(self, parser):
        parser.add_argument('--compte-chauffeur', default='',
                            help="Email d'un compte Kwa-Ba à relier au chauffeur (pour son espace /chauffeur/espace).")
        parser.add_argument('--compte-proprietaire', default='',
                            help="Email d'un compte Kwa-Ba à relier au propriétaire (pour son espace /auto/espace).")

    def handle(self, *args, compte_chauffeur='', compte_proprietaire='', **options):
        refuser_en_production()
        aujourd_hui = timezone.localdate()
        dans_un_an = aujourd_hui + timedelta(days=365)
        with transaction.atomic():
            donnees = locations.donnees_recette(compte_id=_compte(compte_proprietaire))
            for cree in donnees['crees']:
                self.stdout.write(f'Créé : {cree}.')
            p = donnees['proprietaire']
            _piece('proprietaire', p, 'identite', fin=dans_un_an, numero='ID-RECETTE')
            _publier('proprietaire', p)
            self.stdout.write(f"Propriétaire #{p} « {donnees['proprietaire_nom']} » publié.")
            for i, v in enumerate(donnees['vehicules']):
                _piece('vehicule', v['id'], 'carte_grise', numero=f'CG-RC-{i + 1:04d}',
                       meta={'titulaire': donnees['proprietaire_nom'], 'lien_titulaire': ''})
                _piece('vehicule', v['id'], 'assurance', fin=dans_un_an, numero=f'AS-RC-{i + 1:04d}',
                       meta={'pays': ['TG'], 'type': 'tous risques', 'passagers': True})
                _piece('vehicule', v['id'], 'visite_technique', fin=dans_un_an, numero=f'VT-RC-{i + 1:04d}')
                _publier('vehicule', v['id'])
                self.stdout.write(f"Véhicule #{v['id']} « {v['nom']} » ({v['gamme']}, {v['places']} places, "
                                  f"{v['prix_jour']} F/jour, {' et '.join(v['formules'])}) publié.")

            # The driver drives the Corolla (transfers in Berline, rentals with a driver)
            berline = next(v for v in donnees['vehicules'] if v['gamme'] == 'berline')
            c = transferts.chauffeur_recette(vehicule_id=berline['id'], gamme='berline',
                                             compte_id=_compte(compte_chauffeur))
            _piece('chauffeur', c['id'], 'identite', fin=dans_un_an, numero='ID-CH-RECETTE')
            _piece('chauffeur', c['id'], 'permis', fin=aujourd_hui + timedelta(days=5 * 365), numero='PC-RECETTE',
                   delivre_le=aujourd_hui - timedelta(days=8 * 365), meta={'categories': ['B'], 'categorie_d_vue': False})
            _piece('chauffeur', c['id'], 'casier', delivre_le=aujourd_hui - timedelta(days=20))
            _piece('chauffeur', c['id'], 'formation', delivre_le=aujourd_hui - timedelta(days=10))
            _publier('chauffeur', c['id'])
            self.stdout.write(f"Chauffeur #{c['id']} « {c['nom']} » {'créé' if c['cree'] else 'déjà là'}, publié "
                              f"(Aéroport de Lomé, tous types de missions, Toyota Corolla).")

        proposes, ouverte = locations.catalogue_recette(v['id'] for v in donnees['vehicules'])
        self.stdout.write(self.style.SUCCESS(f'{proposes} véhicule(s) proposé(s) aux voyageurs ; location ouverte : {ouverte}.'))
