"""Partners' spaces (harmonisation of 26 November 2026, lot 5: T-H12): a TEST owner and a TEST driver register end to
end and see their dashboard; the roles add up on one account; a partner reaches only their own records."""
import io
import json
from datetime import date, timedelta

import pytest
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.locations.models import CategorieVehiculeModel, LieuRemiseModel, PhotoVehiculeModel
from apps.mobilite.models import DocumentPartenaireModel, VerificationPartenaireModel
from apps.transferts.models import ChauffeurModel

C = '/api/v1/transferts/espace-chauffeur/'
P = '/api/v1/locations/espace-proprietaire/'
M = '/api/v1/mobilite/espace/'
LOIN = f'{date.today() + timedelta(days=500)}'


@pytest.fixture(autouse=True)
def stockage(tmp_path, monkeypatch):
    fs = FileSystemStorage(location=tmp_path)
    monkeypatch.setattr(DocumentPartenaireModel._meta.get_field('fichier'), 'storage', fs)
    monkeypatch.setattr(PhotoVehiculeModel._meta.get_field('image'), 'storage', fs)


@pytest.fixture
def lieu():
    return LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')


def _png():
    tampon = io.BytesIO()
    Image.new('RGB', (800, 600), (40, 100, 160)).save(tampon, format='PNG')
    return SimpleUploadedFile('photo.png', tampon.getvalue(), content_type='image/png')


CHAUFFEUR = {'prenom': 'Kossi', 'nom': 'Test', 'telephone': '+22890123456', 'aeroports': ['LFW'],
             'date_naissance': '1992-06-15', 'langues': ['fr', 'ee'], 'types_missions': ['transfert', 'avec_chauffeur'],
             'contact_urgence_nom': 'Ama Test', 'contact_urgence_telephone': '+22890654321', 'pays_versement': 'TG',
             'operateur_versement': 'togocel', 'numero_versement': '90123456', 'titulaire_mobile_money': 'Kossi Test'}


def test_un_chauffeur_test_s_inscrit_de_bout_en_bout(client_for, make_user):
    """T-H12 recipe (driver): registration, documents, submission, dashboard."""
    compte = make_user(email='chauffeur.test@test.kwaba')
    moi = client_for(compte)
    assert moi.get(C).data == {'chauffeur': None}
    assert moi.post(C, CHAUFFEUR, format='json').status_code == 400  # no consent
    assert moi.post(C, {**CHAUFFEUR, 'consentement': True, 'date_naissance': f'{date.today() - timedelta(days=3650)}'},
                    format='json').status_code == 400  # under 18

    r = moi.post(C, {**CHAUFFEUR, 'consentement': True}, format='json')

    assert r.status_code == 201, r.data
    c = ChauffeurModel.objects.get(compte_id=compte.pk)
    assert not c.actif and c.email == 'chauffeur.test@test.kwaba' and c.consentement_donnees_le
    assert r.data['verification']['statut'] == 'inscrit' and len(r.data['dossier']['pieces']) == 4
    assert moi.post(C, {**CHAUFFEUR, 'consentement': True}, format='json').status_code == 400  # once

    url = f'{M}dossier/chauffeur/{c.pk}/'
    assert moi.post(url, {'type': 'formation', 'delivre_le': f'{date.today()}'}, format='multipart').status_code == 400
    depots = [
        {'type': 'identite', 'valide_jusqu_au': LOIN},
        {'type': 'permis', 'numero': 'TG-P-77', 'delivre_le': '2015-01-01', 'valide_jusqu_au': LOIN,
         'meta': json.dumps({'categories': ['B']})},
        {'type': 'casier', 'delivre_le': f'{date.today() - timedelta(days=3)}'},
        {'type': 'formation', 'delivre_le': f'{date.today()}'},
    ]
    for d in depots:
        assert moi.post(url, {**d, 'fichier': _png()}, format='multipart').status_code == 201
    r = moi.post(f'{M}verification/chauffeur/{c.pk}/soumettre/', {}, format='json')
    assert r.status_code == 200 and r.data['statut'] == 'visite_planifiee'

    tableau = moi.get(C).data
    assert tableau['chauffeur']['niveau'] == 'standard' and tableau['missions'] == []
    assert tableau['revenus'] == {'verse': 0, 'a_venir': 0, 'lignes': []}
    assert moi.patch(C, {'disponibilites': 'Tous les jours'}, format='json').data['chauffeur']['disponibilites'] == \
        'Tous les jours'


def test_un_proprietaire_test_s_inscrit_et_publie_son_vehicule(client_for, make_user, lieu):
    """T-H12 recipe (owner): registration, vehicle (fields, 8 photos by angle, prices, calendar), dashboard."""
    compte = make_user(email='proprio.test@test.kwaba')
    moi = client_for(compte)
    assert moi.get(P).data['proprietaire'] is None
    r = moi.post(P, {'nom': 'Yao Test', 'contact': 'Yao Test', 'telephone': '+22890111222', 'lieux': [lieu.pk],
                     'type_partenaire': 'particulier', 'pays_versement': 'TG', 'operateur_versement': 'togocel',
                     'numero_versement': '90111222', 'titulaire_mobile_money': 'Yao Test', 'consentement': True},
                 format='json')
    assert r.status_code == 201, r.data
    assert r.data['verification']['statut'] == 'inscrit' and r.data['fidelite'] == {'locations_sans_incident': 0, 'seuil': 20}

    r = moi.post(f'{P}vehicules/', {'nom': 'Toyota Corolla 2018', 'gamme': 'berline', 'places': 5, 'bagages': 2,
                                    'boite': 'automatique', 'carburant': 'essence', 'prix_jour': 30000,
                                    'immatriculation': 'tg 4321 cd', 'kilometrage': 90000,
                                    'equipements_securite': ['airbags']}, format='json')
    assert r.status_code == 201, r.data
    v = CategorieVehiculeModel.objects.get(pk=r.data['id'])
    assert not v.actif and v.immatriculation == 'TG 4321 CD' and r.data['verification']['statut'] == 'inscrit'
    for angle, _ in PhotoVehiculeModel.ANGLES:
        r = moi.post(f'{P}vehicules/{v.pk}/photos/', {'image': _png(), 'angle': angle}, format='multipart')
        assert r.status_code == 201
    assert len(r.data['photos']) == 8
    assert not any('photos' in m for m in r.data['dossier']['manquants'])

    prix = f'/api/v1/transferts/espace-proprietaire/vehicules/{v.pk}/prix/'
    assert moi.put(prix, [{'aeroport': 'LFW', 'prix': 15000}], format='json').status_code == 400
    assert moi.put(prix, [{'aeroport': 'LFW', 'prix': 11000}], format='json').status_code == 200
    r = moi.post(f'{P}vehicules/{v.pk}/indisponibilites/', {'debut': LOIN, 'fin': LOIN}, format='json')
    assert r.status_code == 200 and len(r.data) == 1

    tableau = moi.get(P).data
    assert [x['nom'] for x in tableau['vehicules']] == ['Toyota Corolla 2018'] and tableau['locations'] == []

    # Checked by the team: what identifies the vehicle is locked for the owner
    VerificationPartenaireModel.objects.filter(objet_type='vehicule', objet_id=v.pk).update(statut='verifie')
    r = moi.patch(f'{P}vehicules/{v.pk}/', {'immatriculation': 'TG 9999 ZZ', 'prix_jour': 32000}, format='json')
    assert r.status_code == 400 and 'immatriculation' in r.data
    assert moi.patch(f'{P}vehicules/{v.pk}/', {'prix_jour': 32000}, format='json').status_code == 200


def test_les_roles_se_cumulent_et_chacun_ne_voit_que_ses_fiches(client_for, make_user, lieu):
    compte, autre = make_user(), make_user()
    moi, lui = client_for(compte), client_for(autre)
    moi.post(C, {**CHAUFFEUR, 'consentement': True}, format='json')
    moi.post(P, {'nom': 'Kossi Test', 'contact': 'Kossi', 'telephone': '+22890123456', 'lieux': [lieu.pk],
                 'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90123456',
                 'titulaire_mobile_money': 'Kossi Test', 'consentement': True}, format='json')
    profils = moi.get(M).data
    assert profils['chauffeur'] and profils['proprietaire']

    assert lui.get(f"{M}dossier/chauffeur/{profils['chauffeur']}/").status_code == 404
    assert lui.post(f"{M}verification/proprietaire/{profils['proprietaire']}/soumettre/", {}).status_code == 404
    v = CategorieVehiculeModel.objects.create(nom='X', gamme='berline', places=4, bagages=2, boite='manuelle',
                                              proprietaire_id=profils['proprietaire'])
    assert lui.get(f'{P}vehicules/{v.pk}/').status_code == 404
    assert lui.get(f'/api/v1/transferts/espace-proprietaire/vehicules/{v.pk}/prix/').status_code == 404
    assert moi.get(f'{P}vehicules/{v.pk}/').status_code == 200


def test_conditions_partenaires_publiques_et_lues_dans_les_parametres(api_client):
    """« Devenir partenaire » montre les taux en vigueur (Finance → Paramètres), sans compte."""
    r = api_client.get('/api/v1/mobilite/conditions-partenaires/')
    assert r.status_code == 200
    d = r.json()
    assert d['commission'] == 15 and d['commission_fondateur'] == 10 and d['commission_fidele'] == 12
    assert d['locations_fidele'] == 20
    assert d['chauffeur_jour'] == 6000 and d['chauffeur_jour_excellence'] == 6500
    assert d['marge_transfert'] == 20
