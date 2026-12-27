"""Transfer routes (demande finale mobilité du 30 novembre 2026, lot B): reference price = departure × arrival zone ×
range (F-04), Cotonou to Togo only (F-05), the driver's part per zone and the price safeguard (F-07), the driver's
board and lodging abroad set before the payment (F-08)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.finance.models import ParametreModel
from apps.legal import api as legal
from apps.locations.models import CategorieVehiculeModel, PartenaireLocationModel
from apps.transferts import services, tarifs
from apps.transferts.models import (
    AeroportModel, ChauffeurModel, PrixVehiculeTransfertModel, TarifTransfertModel, TransfertModel, ZoneTransfertModel,
)

ADMIN = '/api/v1/admin/transferts/'
DEVIS = '/api/v1/transferts/devis/'


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin'))


@pytest.fixture
def lome():
    a = AeroportModel.objects.get(pk='LFW')
    TarifTransfertModel.objects.update_or_create(aeroport=a, zone='grand_lome', categorie='berline',
                                                 defaults={'prix': 10000, 'actif': True})
    return a


@pytest.fixture
def cotonou():
    a, _ = AeroportModel.objects.update_or_create(pk='COO', defaults={
        'nom': 'Aéroport de Cotonou', 'ville': 'Cotonou', 'pays': 'BJ', 'fuseau': 'Africa/Porto-Novo', 'actif': True,
        'reservation_ouverte': True})
    return a


def _arrivee(jours=3):
    return (timezone.localtime() + timedelta(days=jours)).strftime('%Y-%m-%dT%H:%M')


def test_the_zones_are_those_of_evasion_and_grand_lome_is_open():
    assert list(ZoneTransfertModel.objects.values_list('code', flat=True)) == [
        'grand_lome', 'lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho']
    assert tarifs.part_chauffeur_zone('grand_lome') == 3000
    assert tarifs.part_chauffeur_zone('baguida') is None


def test_lome_to_grand_lome_in_berline_still_costs_10000(api_client, lome):
    options = api_client.get(DEVIS, {'aeroport': 'LFW', 'arrivee': _arrivee(), 'passagers': 2, 'bagages': 1}).data['options']

    assert ('berline', 10000) in [(o['categorie'], o['prix']) for o in options]


def test_a_zone_without_price_or_driver_part_is_not_bookable(api_client, lome):
    q = {'aeroport': 'LFW', 'arrivee': _arrivee(), 'passagers': 2, 'bagages': 1, 'zone': 'baguida'}
    assert api_client.get(DEVIS, q).data['options'] == []

    TarifTransfertModel.objects.create(aeroport=lome, zone='baguida', categorie='berline', prix=15000)
    assert api_client.get(DEVIS, q).data['options'] == []  # still no driver's part for the zone
    ZoneTransfertModel.objects.filter(pk='baguida').update(part_chauffeur=4000)
    assert [o['prix'] for o in api_client.get(DEVIS, q).data['options']] == [15000]

    zones = {a['code']: a['zones'] for a in api_client.get('/api/v1/transferts/aeroports/').data}['LFW']
    assert [z['code'] for z in zones] == ['grand_lome', 'baguida']
    with pytest.raises(services.TransfertErreur):
        services.creer(voyageur=_voyageur(), aeroport=lome, arrivee=timezone.now() + timedelta(days=3),
                       categorie='berline', passagers=1, bagages=0, zone='avepozo', destination='Avépozo',
                       numero_vol='AF1', telephone='+22890000000')


def _voyageur():
    from apps.users.infrastructure.persistence.models import UserModel

    return UserModel.objects.create_user(email='v@test.kwaba', password='Passe-mot-1234!', role='voyageur',
                                         first_name='V', last_name='T', is_verified=True)


def test_the_price_paid_is_frozen_at_the_booking(lome):
    t = services.creer(voyageur=_voyageur(), aeroport=lome, arrivee=timezone.now() + timedelta(days=3),
                       categorie='berline', passagers=1, bagages=0, destination='Tokoin', numero_vol='AF1',
                       telephone='+22890000000')
    TarifTransfertModel.objects.filter(aeroport=lome, zone='grand_lome', categorie='berline').update(prix=12000)

    t.refresh_from_db()
    assert (t.prix, t.zone, t.tarifs_snapshot['prix_reference']) == (10000, 'grand_lome', 10000)


def test_the_terms_of_sale_accepted_are_kept_with_the_transfer(lome):
    t = services.creer(voyageur=_voyageur(), aeroport=lome, arrivee=timezone.now() + timedelta(days=3),
                       categorie='berline', passagers=1, bagages=0, destination='Tokoin', numero_vol='AF1',
                       telephone='+22890000000')

    assert t.terms_of_sale_version_id is not None
    assert t.terms_of_sale_version_id == legal.version_in_force_id(legal.TERMS_OF_SALE)


def test_from_cotonou_only_togolese_destinations(admin, api_client, cotonou):
    refus = admin.put(f'{ADMIN}aeroports/COO/tarifs/', [{'zone': 'lome_beach', 'categorie': 'berline', 'prix': 40000,
                                                         'actif': True}], format='json')
    assert refus.status_code == 400
    ok = admin.put(f'{ADMIN}aeroports/COO/tarifs/', [{'zone': 'aneho', 'categorie': 'berline', 'prix': 40000,
                                                      'actif': True}], format='json')
    assert ok.status_code == 200, ok.data
    zones = {a['code']: a['zones'] for a in api_client.get('/api/v1/transferts/aeroports/').data}['COO']
    assert [z['code'] for z in zones] == ['aneho']
    assert tarifs.zones_autorisees(cotonou) == ('grand_lome', 'agbodrafo', 'aneho')


def test_a_reference_price_must_cover_the_driver_and_the_commission(admin, cotonou):
    """R-33: from Cotonou, the driver's day (6,000 F + 2,000 F abroad) plus 15 %: 9,412 F at least."""
    r = admin.put(f'{ADMIN}aeroports/COO/tarifs/', [{'zone': 'aneho', 'categorie': 'berline', 'prix': 9000,
                                                     'actif': True}], format='json')

    assert r.status_code == 400
    assert '9412' in str(r.data)
    lfw = admin.put(f'{ADMIN}aeroports/LFW/tarifs/', [{'zone': 'grand_lome', 'categorie': 'berline', 'prix': 3000,
                                                       'actif': True}], format='json')
    assert lfw.status_code == 400 and '3530' in str(lfw.data)


def test_the_driver_part_of_a_zone(admin, lome, make_user):
    r = admin.patch(f'{ADMIN}zones/baguida/', {'part_chauffeur': 4000}, format='json')
    assert r.status_code == 200 and r.data['part_effective'] == 4000
    assert admin.get(f'{ADMIN}zones/').data['zones'][0]['part_effective'] == 3000

    TarifTransfertModel.objects.create(aeroport=lome, zone='baguida', categorie='suv', prix=20000)
    proprio = PartenaireLocationModel.objects.create(nom='Lomé Auto', contact='Yao', telephone='+22890112233',
                                                     pays_versement='TG', operateur_versement='togocel',
                                                     numero_versement='90112233')
    vehicule = CategorieVehiculeModel.objects.create(nom='RAV4', gamme='suv', places=5, bagages=4, boite='manuelle',
                                                     proprietaire=proprio)
    chauffeur = ChauffeurModel.objects.create(prenom='K', nom='A', telephone='+22890000000', categorie='suv',
                                              pays_versement='TG', operateur_versement='togocel',
                                              numero_versement='90112233', actif=True, photo_validee=True,
                                              vehicule_id=vehicule.pk)
    t = TransfertModel.objects.create(voyageur_id=make_user().pk, aeroport=lome, arrivee=timezone.now() + timedelta(days=3),
                                      numero_vol='AF1', passagers=1, bagages=1, categorie='suv', destination='Baguida',
                                      zone='baguida', telephone='+22890000000', prix=20000, commission=3000,
                                      statut='confirme')

    r = services.repartition(t, chauffeur)
    assert (r.commission, r.part_chauffeur, r.part_proprietaire) == (3000, 4000, 13000)

    # The owner's own price is the one of the zone of the ride, not of Grand Lomé
    chauffeur.aeroports.add(lome)
    PrixVehiculeTransfertModel.objects.create(vehicule_id=vehicule.pk, aeroport=lome, zone='grand_lome', prix=12000)
    PrixVehiculeTransfertModel.objects.create(vehicule_id=vehicule.pk, aeroport=lome, zone='baguida', prix=18000)
    offered = admin.get(f'{ADMIN}transferts/{t.pk}/chauffeurs/').data[0]
    services.assigner_chauffeur(t, chauffeur)
    t.refresh_from_db()
    assert (offered['prix_vehicule'], t.prix_vehicule) == (18000, 18000)
    assert (t.part_chauffeur, t.part_proprietaire) == (4000, 11300)  # 85 % of 18,000, minus the driver's part


def test_abroad_the_board_and_lodging_go_to_the_driver(make_user, cotonou):
    """R-16: 1 night at 12,000 F → the traveller pays 12,000 F more, the driver gets 12,000 F more; Kwa-Ba's commission
    does not change."""
    t = TransfertModel.objects.create(voyageur_id=make_user().pk, aeroport=cotonou,
                                      arrivee=timezone.now() + timedelta(days=5), numero_vol='AF1', passagers=1,
                                      bagages=1, categorie='berline', destination='Aného', zone='aneho',
                                      telephone='+22890000000', prix=40000, commission=6000,
                                      statut='en_attente_paiement')
    with pytest.raises(Exception, match='logement'):
        services.demarrer_paiement(t, 'mobile_money')

    t = services.fixer_logement(t, nuitees=1, montant=12000)
    assert (t.prix, t.logement_repas, t.logement_fixe, t.nuitees) == (52000, 12000, True, 1)
    sans = tarifs.repartir(40000, vehicule_lie=False, transfrontalier=True)
    avec = tarifs.repartir(52000, vehicule_lie=False, transfrontalier=True, logement_repas=12000)
    assert avec.commission == sans.commission == 6000
    assert avec.part_chauffeur == sans.part_chauffeur + 12000


def test_the_night_parameter_is_gone():
    assert not ParametreModel.objects.filter(cle='transfert_nuitee_chauffeur', actif=True).exists()


def test_a_foreign_airport_needs_the_clearance_of_the_driver(admin, cotonou):
    """F-09: Cotonou can be ticked on the driver's record only once cleared for Benin."""
    c = ChauffeurModel.objects.create(prenom='K', nom='A', telephone='+22890000001', categorie='berline',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='90112233')
    r = admin.patch(f'{ADMIN}chauffeurs/{c.pk}/', {'aeroports': ['COO']}, format='json')
    assert r.status_code == 400 and 'habilité' in str(r.data['aeroports'])
    r = admin.patch(f'{ADMIN}chauffeurs/{c.pk}/', {'aeroports': ['LFW']}, format='json')
    assert r.status_code == 200
