"""The records of the acceptance tests on the preprod (mobilite creer_donnees_recette)."""
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.locations import services
from apps.locations.models import CategorieVehiculeModel
from apps.mobilite import api as mobilite
from apps.transferts import api as transferts
from apps.transferts.models import ChauffeurModel


def test_five_vehicles_and_a_driver_published(settings, tmp_path, make_user):
    settings.MEDIA_ROOT = tmp_path
    assert not services.active()
    compte = make_user(email='chauffeur.recette@test.kwaba')
    call_command('creer_donnees_recette', compte_chauffeur='chauffeur.recette@test.kwaba')
    vehicules = CategorieVehiculeModel.objects.filter(immatriculation__endswith='-RC')
    assert vehicules.count() == 5
    assert services.categories_proposees().filter(pk__in=vehicules).count() == 5 and services.active()
    yaris = vehicules.get(immatriculation='TG-0001-RC')
    assert yaris.propose('sans_chauffeur') and yaris.photos.count() == 4
    assert mobilite.dossier_partenaire('vehicule', yaris.pk)['complet']
    assert not vehicules.get(immatriculation='TG-0003-RC').propose('sans_chauffeur')

    chauffeur = ChauffeurModel.objects.get(telephone='+22890009902')
    assert chauffeur.compte_id == compte.pk and chauffeur.pk in {c['id'] for c in transferts.chauffeurs_actifs()}
    assert mobilite.dossier_partenaire('chauffeur', chauffeur.pk)['complet']

    call_command('creer_donnees_recette')  # idempotent
    assert CategorieVehiculeModel.objects.filter(immatriculation__endswith='-RC').count() == 5
    assert ChauffeurModel.objects.filter(telephone='+22890009902').count() == 1 and yaris.photos.count() == 4


def test_refused_in_production(settings):
    settings.FRONTEND_URL = 'https://kwa-ba.com'
    with pytest.raises(CommandError, match='production'):
        call_command('creer_donnees_recette')
