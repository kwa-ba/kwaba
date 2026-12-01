"""Five rental vehicles for the acceptance tests on the preprod (demande finale mobilité, recette of 12-13 December
2026): a test owner and five vehicles of the five ranges, each with a complete record (registration card, insurance,
roadworthiness test checked, 4 photos, plate, price, formulas and their undertakings, excess for self-drive) and
published. Idempotent (found again by their plate), refused in production.

The workflow steps are written as « Publié » directly, with the reason in the history: these are test records, not
partners checked by an agent.
"""
from datetime import timedelta
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.locations import services
from apps.locations.models import (
    CategorieVehiculeModel, LieuRemiseModel, ParametresLocationModel, PartenaireLocationModel, PhotoVehiculeModel,
)
from apps.mobilite import verification
from apps.mobilite.models import DocumentPartenaireModel, EtapeVerificationModel
from config.demo import refuser_en_production

MOTIF = 'Données de recette (creer_vehicules_recette)'
PROPRIETAIRE = {'nom': 'Propriétaire recette Kwa-Ba', 'contact': 'Recette Kwa-Ba', 'telephone': '+22890009901',
                'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90009901',
                'titulaire_mobile_money': 'Propriétaire recette Kwa-Ba'}
VEHICULES = [
    {'immatriculation': 'TG-0001-RC', 'nom': 'Toyota Yaris (recette)', 'gamme': 'citadine', 'exemple_modele': 'Toyota Yaris',
     'places': 5, 'bagages': 2, 'boite': 'manuelle', 'carburant': 'essence', 'couleur': 'Blanche', 'prix_jour': 20000,
     'caution_jours': 1, 'sans_chauffeur': True, 'avec_chauffeur': True, 'franchise': 100000},
    {'immatriculation': 'TG-0002-RC', 'nom': 'Toyota Corolla (recette)', 'gamme': 'berline', 'exemple_modele': 'Toyota Corolla',
     'places': 5, 'bagages': 3, 'boite': 'automatique', 'carburant': 'essence', 'couleur': 'Grise', 'prix_jour': 30000,
     'caution_jours': 2, 'sans_chauffeur': True, 'avec_chauffeur': True, 'franchise': 150000},
    {'immatriculation': 'TG-0003-RC', 'nom': 'Toyota RAV4 (recette)', 'gamme': 'suv', 'exemple_modele': 'Toyota RAV4',
     'places': 5, 'bagages': 4, 'boite': 'automatique', 'carburant': 'essence', 'couleur': 'Noire', 'prix_jour': 45000,
     'caution_jours': 0, 'sans_chauffeur': False, 'avec_chauffeur': True, 'franchise': None},
    {'immatriculation': 'TG-0004-RC', 'nom': 'Toyota Land Cruiser (recette)', 'gamme': '4x4',
     'exemple_modele': 'Toyota Land Cruiser', 'places': 7, 'bagages': 4, 'boite': 'automatique', 'carburant': 'diesel',
     'couleur': 'Beige', 'prix_jour': 70000, 'caution_jours': 1, 'sans_chauffeur': True, 'avec_chauffeur': True,
     'franchise': 0},
    {'immatriculation': 'TG-0005-RC', 'nom': 'Toyota Hiace (recette)', 'gamme': 'minibus', 'exemple_modele': 'Toyota Hiace',
     'places': 15, 'bagages': 10, 'boite': 'manuelle', 'carburant': 'diesel', 'couleur': 'Blanche', 'prix_jour': 80000,
     'caution_jours': 0, 'sans_chauffeur': False, 'avec_chauffeur': True, 'franchise': None},
]
ANGLES = [('avant', 'Avant'), ('arriere', 'Arrière'), ('interieur_avant', 'Intérieur'), ('gauche', 'Côté gauche')]
COULEURS = [(15, 92, 76), (40, 110, 160), (160, 90, 40), (110, 60, 140), (60, 130, 70)]


def _photo(titre: str, sous_titre: str, couleur) -> ContentFile:
    """A plain JPEG with the name of the vehicle and the angle (a test photo, recognisable at once)."""
    from PIL import Image, ImageDraw

    img = Image.new('RGB', (1200, 800), couleur)
    dessin = ImageDraw.Draw(img)
    dessin.rectangle((40, 40, 1160, 760), outline=(255, 255, 255), width=6)
    dessin.text((80, 340), titre, fill=(255, 255, 255))
    dessin.text((80, 400), f'{sous_titre} · photo de recette', fill=(230, 230, 230))
    sortie = BytesIO()
    img.save(sortie, format='JPEG', quality=85)
    return ContentFile(sortie.getvalue())


def _piece(objet_type: str, objet_id: int, type_: str, *, fin=None, numero: str = '', meta=None) -> None:
    if DocumentPartenaireModel.objects.filter(objet_type=objet_type, objet_id=objet_id, type=type_, actif=True,
                                              statut='verifie').exists():
        return
    DocumentPartenaireModel.objects.create(
        objet_type=objet_type, objet_id=objet_id, type=type_, statut='verifie', numero=numero, valide_jusqu_au=fin,
        delivre_le=timezone.localdate() - timedelta(days=30), meta={**(meta or {}), 'vu_en_original': True},
        verifie_le=timezone.now())


def _publier(objet_type: str, objet_id: int) -> None:
    v = verification.etat(objet_type, objet_id)
    if v.statut == verification.EN_LIGNE:
        return
    EtapeVerificationModel.objects.create(verification=v, avant=v.statut, apres=verification.EN_LIGNE, motif=MOTIF)
    maintenant = timezone.now()
    v.statut, v.verifie_le, v.publie_le = verification.EN_LIGNE, maintenant, maintenant
    v.derniere_verification_le, v.grace_jusqu_au = timezone.localdate(), None
    v.save()


class Command(BaseCommand):
    help = ('Crée un propriétaire de test et cinq véhicules publiés (citadine, berline, SUV, 4x4, minibus) pour la '
            'recette de la location (idempotent, refusé en production).')

    def handle(self, *args, **options):
        refuser_en_production()
        aujourd_hui = timezone.localdate()
        dans_un_an = aujourd_hui + timedelta(days=365)
        with transaction.atomic():
            if ParametresLocationModel.courants() is None:
                ParametresLocationModel.objects.create(
                    delai_min_jours=2, duree_max_jours=30, annulation_gratuite_heures=48,
                    conditions='Conducteur de 23 ans au moins, permis depuis 2 ans. Carburant rendu au même niveau.')
                self.stdout.write('Règles de la location créées (2 jours avant, 30 jours au plus, annulation 48 h).')
            lieu = LieuRemiseModel.objects.filter(actif=True).order_by('ordre', 'pk').first()
            if lieu is None:
                lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome',
                                                      aeroport_code='LFW')
                self.stdout.write('Lieu de remise créé : Aéroport de Lomé.')

            proprietaire, cree = PartenaireLocationModel.objects.get_or_create(
                telephone=PROPRIETAIRE['telephone'],
                defaults={**PROPRIETAIRE, 'actif': True, 'consentement_donnees_le': timezone.now()})
            if not proprietaire.actif:
                PartenaireLocationModel.objects.filter(pk=proprietaire.pk).update(actif=True)
            proprietaire.lieux.add(lieu)
            _piece('proprietaire', proprietaire.pk, 'identite', fin=dans_un_an, numero='ID-RECETTE')
            _publier('proprietaire', proprietaire.pk)
            self.stdout.write(f"Propriétaire #{proprietaire.pk} « {proprietaire.nom} » {'créé' if cree else 'déjà là'}, publié.")

            for i, fiche in enumerate(VEHICULES):
                donnees = {k: v for k, v in fiche.items() if k != 'immatriculation'}
                v, cree = CategorieVehiculeModel.objects.get_or_create(
                    immatriculation=fiche['immatriculation'], defaults={**donnees, 'proprietaire': proprietaire})
                for cle, valeur in {**donnees, 'proprietaire': proprietaire, 'assurance_fin': dans_un_an,
                                    'visite_technique_fin': dans_un_an, 'actif': True,
                                    'assurance_autre_conducteur': fiche['sans_chauffeur'],
                                    'assurance_chauffeur_passagers': True}.items():
                    setattr(v, cle, valeur)
                v.save()
                proprietaire.categories.add(v)
                _piece('vehicule', v.pk, 'carte_grise', numero=f'CG-RC-{i + 1:04d}',
                       meta={'titulaire': proprietaire.nom, 'lien_titulaire': ''})
                _piece('vehicule', v.pk, 'assurance', fin=dans_un_an, numero=f'AS-RC-{i + 1:04d}',
                       meta={'pays': ['TG'], 'type': 'tous risques', 'passagers': True})
                _piece('vehicule', v.pk, 'visite_technique', fin=dans_un_an, numero=f'VT-RC-{i + 1:04d}')
                presents = set(v.photos.values_list('angle', flat=True))
                for ordre, (angle, libelle) in enumerate(ANGLES):
                    if angle in presents:
                        continue
                    photo = PhotoVehiculeModel(categorie=v, angle=angle, ordre=ordre)
                    photo.image.save(f'recette-{v.pk}-{angle}.jpg', _photo(v.nom, libelle, COULEURS[i]), save=False)
                    photo.save()
                _publier('vehicule', v.pk)
                formules = ' et '.join(f for f, ok in (('avec chauffeur', v.avec_chauffeur),
                                                       ('sans chauffeur', v.sans_chauffeur)) if ok)
                self.stdout.write(f"Véhicule #{v.pk} « {v.nom} » ({v.gamme}, {v.places} places, {v.prix_jour} F/jour, "
                                  f"{formules}) {'créé' if cree else 'mis à jour'}, publié.")

        proposes = list(services.categories_proposees().filter(proprietaire=proprietaire).values_list('nom', flat=True))
        self.stdout.write(self.style.SUCCESS(
            f'{len(proposes)} véhicule(s) proposé(s) aux voyageurs ; location ouverte : {services.active()}.'))
