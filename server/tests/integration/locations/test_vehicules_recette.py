"""The five rental vehicles of the acceptance tests on the preprod (creer_vehicules_recette)."""
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.locations import services
from apps.locations.models import CategorieVehiculeModel
from apps.mobilite import api as mobilite


def test_five_published_vehicles_open_the_rental(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    assert not services.active()
    call_command('creer_vehicules_recette')
    vehicules = CategorieVehiculeModel.objects.filter(immatriculation__endswith='-RC')
    assert vehicules.count() == 5
    assert services.categories_proposees().filter(pk__in=vehicules).count() == 5 and services.active()
    yaris = vehicules.get(immatriculation='TG-0001-RC')
    assert yaris.propose('sans_chauffeur') and yaris.photos.count() == 4
    assert mobilite.dossier_partenaire('vehicule', yaris.pk)['complet']
    assert not vehicules.get(immatriculation='TG-0003-RC').propose('sans_chauffeur')

    call_command('creer_vehicules_recette')  # idempotent
    assert CategorieVehiculeModel.objects.filter(immatriculation__endswith='-RC').count() == 5
    assert yaris.photos.count() == 4


def test_refused_in_production(settings):
    settings.FRONTEND_URL = 'https://kwa-ba.com'
    with pytest.raises(CommandError, match='production'):
        call_command('creer_vehicules_recette')
