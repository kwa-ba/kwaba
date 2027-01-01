"""Self-drive rental open at launch (demande finale mobilité du 30 novembre 2026, R11, F-10) and the simplified vehicle
record (§2 bis, F-11)."""
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.finance.models import ParametreModel
from apps.locations import services
from apps.locations.models import (
    CategorieVehiculeModel, LieuRemiseModel, LocationModel, ParametresLocationModel, PartenaireLocationModel,
    PhotoVehiculeModel,
)
from apps.mobilite import api as mobilite
from apps.mobilite.models import DocumentPartenaireModel

L = '/api/v1/admin/location/'
LOCATIONS = '/api/v1/locations/'


def _png():
    from io import BytesIO

    from PIL import Image

    sortie = BytesIO()
    Image.new('RGB', (500, 400), (200, 30, 30)).save(sortie, format='PNG')
    return SimpleUploadedFile('photo.png', sortie.getvalue(), content_type='image/png')


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin'))


@pytest.fixture
def lieu():
    return LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')


@pytest.fixture
def proprietaire(lieu):
    p = PartenaireLocationModel.objects.create(nom='Yao Mensah', contact='Yao', telephone='+22890112233',
                                               pays_versement='TG', operateur_versement='togocel',
                                               numero_versement='90112233')
    p.lieux.add(lieu)
    return p


def _location(v, lieu, make_user, **champs):
    debut = timezone.now() - timedelta(days=2)
    return LocationModel.objects.create(
        voyageur_id=make_user().pk, categorie=v, formule='sans_chauffeur', lieu_prise=lieu, lieu_retour=lieu,
        debut=debut, fin=debut + timedelta(days=1), passagers=1, telephone='+22890000000', precisions='-', jours=1,
        prix_jour=20000, frais_lieux=0, prix=20000, commission=3000, caution=40000, caution_en_ligne=True,
        statut='partenaire_assigne', **champs)


def test_the_caps_and_the_loyal_customer_are_settings(proprietaire):
    v = CategorieVehiculeModel.objects.create(nom='RAV4', gamme='suv', places=5, proprietaire=proprietaire,
                                              prix_jour=80000, caution_jours=2)
    assert v.caution == 100000  # 2 × 80,000 capped at 100,000
    ParametreModel.objects.filter(cle='caution_vehicule_plafond').update(valeur=150000)
    v.save()
    assert v.caution == 150000
    assert services.reduction_client_fidele() == 50 and services.locations_client_fidele() == 3


def test_self_drive_needs_the_excess_and_the_undertaking(proprietaire):
    """R-22 / R-29: without the excess or the owner's undertaking, the vehicle is not offered without a driver."""
    v = CategorieVehiculeModel.objects.create(nom='Yaris', gamme='citadine', places=5, proprietaire=proprietaire,
                                              prix_jour=20000, sans_chauffeur=True, avec_chauffeur=False)
    assert not v.propose('sans_chauffeur')
    v.franchise = 0
    v.save()
    assert not v.propose('sans_chauffeur')
    v.assurance_autre_conducteur = True
    v.save()
    assert v.propose('sans_chauffeur')
    manquants = mobilite.dossier_partenaire('vehicule', v.pk)['manquants']
    assert 'Franchise à la charge du conducteur (sans chauffeur)' not in manquants


def test_the_withholdings_of_r30():
    """R-30: 2 h late on a 20,000 F per day rental: 4,000 F; 2 eighths of fuel missing: pump price + 2,000 F."""
    loc = LocationModel(prix_jour=20000, caution=40000, caution_en_ligne=True, fin=timezone.now() - timedelta(hours=2))
    r = services.calculer_retenues(loc, rendu_le=loc.fin + timedelta(hours=2), carburant_depart=8, carburant_retour=6,
                                   prix_huitieme=5000)
    assert r['retard']['montant'] == 4000
    assert r['carburant'] == {'huitiemes': 2, 'prix_huitieme': 5000, 'forfait': 2000, 'montant': 12000}
    assert (r['total'], r['a_retenir']) == (16000, 16000)
    # 30 minutes allowed; beyond 3 hours, a whole day
    assert services.calculer_retenues(loc, rendu_le=loc.fin + timedelta(minutes=30), carburant_depart=8,
                                      carburant_retour=8)['total'] == 0
    assert services.calculer_retenues(loc, rendu_le=loc.fin + timedelta(hours=4), carburant_depart=8,
                                      carburant_retour=8)['retard']['montant'] == 20000


def test_check_in_report_without_a_driver(admin, proprietaire, lieu, make_user, client_for):
    """Decision 14: 5 photos (one per angle), the licence seen at the handover; the return computes the proposed
    withholding, the traveller may contest it within 7 days, the deposit waits for Kwa-Ba's decision."""
    v = CategorieVehiculeModel.objects.create(nom='Yaris', gamme='citadine', places=5, proprietaire=proprietaire,
                                              prix_jour=20000, franchise=0, assurance_autre_conducteur=True)
    voyageur = make_user()
    loc = _location(v, lieu, lambda: voyageur)
    url = f'{L}locations/{loc.pk}/etats-des-lieux/'
    angles = ['avant', 'arriere', 'gauche', 'droite']
    depart = {'moment': 'depart', 'kilometrage': 1000, 'carburant_huitiemes': 8,
              'photos': [_png() for _ in angles], 'angles': angles}
    r = admin.post(url, depart, format='multipart')
    assert r.status_code == 400 and 'Tableau de bord' in str(r.data['photos'])
    complet = {**depart, 'photos': [_png() for _ in range(6)], 'angles': [*angles, 'tableau_de_bord', 'defaut']}
    r = admin.post(url, complet, format='multipart')
    assert r.status_code == 400 and 'permis_numero' in r.data
    r = admin.post(url, {**complet, 'photos': [_png() for _ in range(6)], 'permis_numero': 'TG-123', 'permis_vu': True},
                   format='multipart')
    assert r.status_code == 201 and [p['angle'] for p in r.data['photos']][-1] == 'defaut'
    loc.refresh_from_db()
    assert loc.permis_numero == 'TG-123' and loc.permis_verifie_le

    retour = {'moment': 'retour', 'kilometrage': 1200, 'carburant_huitiemes': 6,
              'photos': [_png() for _ in range(5)], 'angles': [*angles, 'tableau_de_bord'],
              'rendu_le': (loc.fin + timedelta(hours=2)).isoformat()}
    r = admin.post(url, retour, format='multipart')
    assert r.status_code == 400 and 'prix_carburant_huitieme' in r.data
    r = admin.post(url, {**retour, 'photos': [_png() for _ in range(5)], 'prix_carburant_huitieme': 5000},
                   format='multipart')
    assert r.status_code == 201 and r.data['retenues']['total'] == 16000
    loc.refresh_from_db()
    assert loc.retenue_proposee == 16000

    # Not decided yet: the deposit is not given back, even after the 48 h
    LocationModel.objects.filter(pk=loc.pk).update(fin=timezone.now() - timedelta(hours=60))
    assert services.restituer_cautions() == 0
    client = client_for(voyageur)
    assert client.get(f'{LOCATIONS}{loc.pk}/').data['caution_etat']['retenue_proposee'] == 16000
    r = client.post(f'{LOCATIONS}{loc.pk}/contester-retenue/', {'motif': 'court'}, format='json')
    assert r.status_code == 400
    r = client.post(f'{LOCATIONS}{loc.pk}/contester-retenue/', {'motif': "J'ai rendu le plein à la station."},
                    format='json')
    assert r.status_code == 200 and r.data['caution_etat']['contestee'] is True
    assert client.post(f'{LOCATIONS}{loc.pk}/contester-retenue/', {'motif': 'Encore une fois.'},
                       format='json').status_code == 400


def test_contestation_is_closed_after_7_days(proprietaire, lieu, make_user):
    v = CategorieVehiculeModel.objects.create(nom='Yaris', gamme='citadine', places=5, proprietaire=proprietaire)
    loc = _location(v, lieu, make_user, retenue_proposee=4000,
                    retenue_proposee_le=timezone.now() - timedelta(days=7, hours=1))
    with pytest.raises(services.LocationErreur, match='délai de contestation'):
        services.contester_retenue(loc, 'Je conteste ce retard.')


def test_a_vehicle_registers_with_the_minimum(make_user, client_for, lieu):
    """R-25: range, make and model, seats (and a photo): « Inscrit », without error."""
    client = client_for(make_user())
    assert client.post(f'{LOCATIONS}espace-proprietaire/', {
        'nom': 'Yao Mensah', 'contact': 'Yao', 'telephone': '+22890112233', 'lieux': [lieu.pk],
        'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90112233',
        'titulaire_mobile_money': 'Yao Mensah', 'consentement': True}, format='json').status_code == 201
    r = client.post(f'{LOCATIONS}espace-proprietaire/vehicules/', {'gamme': 'suv', 'exemple_modele': 'Toyota RAV4',
                                                                   'places': 5}, format='json')
    assert r.status_code == 201, r.data
    assert r.data['nom'] == 'Toyota RAV4' and r.data['verification']['statut'] == 'inscrit'


def test_four_photos_and_a_registration_card_in_another_name(proprietaire):
    """R-26 / R-28: 4 photos (front, back, inside, one side) are enough; a registration card in another name is a
    warning, never a refusal."""
    v = CategorieVehiculeModel.objects.create(nom='Yaris', gamme='citadine', places=5, proprietaire=proprietaire,
                                              prix_jour=20000, immatriculation='TG-1', sans_chauffeur=False,
                                              avec_chauffeur=True, assurance_chauffeur_passagers=True)
    for angle in ('avant', 'arriere', 'interieur_avant', 'gauche'):
        PhotoVehiculeModel.objects.create(categorie=v, image='locations/x.jpg', angle=angle)
    for type_ in ('carte_grise', 'assurance', 'visite_technique'):
        DocumentPartenaireModel.objects.create(objet_type='vehicule', objet_id=v.pk, type=type_, statut='verifie',
                                               numero='1', valide_jusqu_au=timezone.localdate() + timedelta(days=90),
                                               meta={'titulaire': 'Kossi Agbeko', 'lien_titulaire': 'frère'}
                                               if type_ == 'carte_grise' else {})
    d = mobilite.dossier_partenaire('vehicule', v.pk)
    assert d['complet'], d['manquants']
    assert d['avertissements'] and 'frère' in d['avertissements'][0]


def test_the_market_price_ranges_are_a_setting():
    params = ParametresLocationModel(delai_min_jours=2, duree_max_jours=30, annulation_gratuite_heures=48)
    assert params.fourchettes_prix['suv'] == [35000, 50000] and params.restitution_caution_heures == 48
