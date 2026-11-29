"""Single booking cycle and list of the mobility (T-H11), single referential of the places (T-H8)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.locations.models import CategorieVehiculeModel, LieuRemiseModel, LocationModel
from apps.mobilite import api as mobilite
from apps.transferts.models import TransfertModel

M = '/api/v1/admin/mobilite/'


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin'))


@pytest.fixture
def lieu():
    return LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')


def _transfert(voyageur, statut, dans_heures):
    return TransfertModel.objects.create(
        voyageur_id=voyageur.pk, aeroport_id='LFW', arrivee=timezone.now() + timedelta(hours=dans_heures),
        numero_vol='AF1', passagers=1, bagages=1, categorie='berline', destination='Lomé', telephone='+22890000000',
        prix=10000, commission=1500, statut=statut)


def _location(voyageur, lieu, statut, debut_jours, fin_jours):
    return LocationModel.objects.create(
        voyageur_id=voyageur.pk, categorie=CategorieVehiculeModel.objects.get(nom='Berline'), formule='sans_chauffeur',
        lieu_prise=lieu, lieu_retour=lieu, debut=timezone.now() + timedelta(days=debut_jours),
        fin=timezone.now() + timedelta(days=fin_jours), passagers=1, telephone='+22890000000', precisions='-', jours=2,
        prix_jour=30000, frais_lieux=0, prix=60000, commission=9000, statut=statut)


def test_une_liste_reservations_unique_aux_memes_libelles(admin, make_user, lieu):
    """T-H11 recipe: one « Réservations » list, filterable by product, with the same status labels."""
    v = make_user()
    _transfert(v, 'confirme', 48)
    _transfert(v, 'chauffeur_assigne', -2)  # the plane has landed: in progress
    _location(v, lieu, 'partenaire_assigne', 3, 5)
    _location(v, lieu, 'terminee', -10, -8)

    r = admin.get(f'{M}reservations/').data
    assert [c['libelle'] for c in r['cycle']] == ['En attente de paiement', 'À attribuer', 'Attribuée', 'En cours',
                                                  'Terminée', 'Annulée']
    assert sorted((x['produit'], x['statut_libelle']) for x in r['reservations']) == [
        ('location', 'Attribuée'), ('location', 'Terminée'), ('transfert', 'En cours'), ('transfert', 'À attribuer')]
    assert {x['produit'] for x in admin.get(f'{M}reservations/', {'produit': 'location'}).data['reservations']} == {'location'}
    en_cours = admin.get(f'{M}reservations/', {'statut': 'en_cours'}).data['reservations']
    assert [x['produit'] for x in en_cours] == ['transfert']
    # The lists of each product read the same words
    statuts = {x['statut_libelle'] for x in admin.get('/api/v1/admin/transferts/transferts/').data['results']}
    assert statuts == {'À attribuer', 'En cours'}


def test_l_aeroport_de_lome_n_existe_qu_une_fois(admin, lieu):
    """T-H8 recipe: « Aéroport de Lomé » exists once, used by the transfers and the rentals."""
    import importlib

    from django.apps import apps

    importlib.import_module('apps.locations.migrations.0016_lieux_unifies').lier(apps, None)
    lieu.refresh_from_db()
    assert lieu.aeroport_code == 'LFW'

    lieux = admin.get(f'{M}lieux/').data
    lome = [x for x in lieux if x['ville'] == 'Lomé']
    assert len(lome) == 1 and lome[0]['type'] == 'aeroport' and lome[0]['code'] == 'LFW'
    assert lome[0]['transfert'] and lome[0]['location'] and lome[0]['lieu_remise_ids'] == [lieu.pk]

    # Renamed in the transfers, the place follows in the rentals
    assert admin.patch('/api/v1/admin/transferts/aeroports/LFW/', {'nom': 'Aéroport international de Lomé'},
                       format='json').status_code == 200
    lieu.refresh_from_db()
    assert lieu.nom == 'Aéroport international de Lomé'


def test_un_lieu_de_remise_peut_etre_un_aeroport(admin):
    r = admin.post('/api/v1/admin/location/lieux/', {'nom': 'x', 'ville': 'x', 'fuseau': 'Africa/Lome',
                                                     'aeroport_code': 'coo'}, format='json')
    assert r.status_code == 201 and (r.data['aeroport_code'], r.data['ville'], r.data['fuseau']) == (
        'COO', 'Cotonou', 'Africa/Porto-Novo')
    assert admin.post('/api/v1/admin/location/lieux/', {'nom': 'x', 'ville': 'x', 'fuseau': 'Africa/Lome',
                                                        'aeroport_code': 'ZZZ'}, format='json').status_code == 400
    assert any(x['code'] == 'COO' and x['location'] for x in mobilite.lieux())
