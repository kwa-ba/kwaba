"""Drafts of the partners' wizards kept on the account: the partner resumes on another device."""
from datetime import timedelta

from django.utils import timezone

from apps.mobilite.models import BrouillonParcoursModel

URL = '/api/v1/mobilite/brouillons/{}/'


def test_un_brouillon_se_reprend_sur_un_autre_appareil(make_user, client_for):
    compte = make_user()
    reponse = client_for(compte).put(URL.format('chauffeur'), {
        'donnees': {'prenom': 'Kofi', 'langues': ['fr', 'ee']}, 'etape': 'langues'}, format='json')
    assert reponse.status_code == 200

    lu = client_for(compte).get(URL.format('chauffeur'))
    assert lu.status_code == 200
    assert lu.data['donnees'] == {'prenom': 'Kofi', 'langues': ['fr', 'ee']}
    assert lu.data['etape'] == 'langues'


def test_le_brouillon_remplace_le_precedent(make_user, client_for):
    client = client_for(make_user())
    client.put(URL.format('vehicule'), {'donnees': {'gamme': 'suv'}}, format='json')
    client.put(URL.format('vehicule'), {'donnees': {'gamme': 'berline'}, 'etape': 'modele'}, format='json')
    assert BrouillonParcoursModel.objects.count() == 1
    assert client.get(URL.format('vehicule')).data['donnees'] == {'gamme': 'berline'}


def test_jamais_le_numero_de_versement_ni_le_consentement(make_user, client_for):
    client = client_for(make_user())
    client.put(URL.format('proprietaire'), {'donnees': {
        'nom': 'Lomé Auto', 'numero_versement': '90112233', 'titulaire_mobile_money': 'Kofi', 'consentement': True,
        'Pas une cle': 1}}, format='json')
    assert client.get(URL.format('proprietaire')).data['donnees'] == {'nom': 'Lomé Auto'}


def test_chacun_ne_voit_que_son_brouillon(make_user, client_for):
    client_for(make_user()).put(URL.format('chauffeur'), {'donnees': {'prenom': 'Kofi'}}, format='json')
    autre = client_for(make_user())
    assert autre.get(URL.format('chauffeur')).status_code == 404
    autre.delete(URL.format('chauffeur'))
    assert BrouillonParcoursModel.objects.count() == 1


def test_un_parcours_inconnu_ou_un_brouillon_trop_lourd_est_refuse(make_user, client_for):
    client = client_for(make_user())
    assert client.put(URL.format('hote'), {'donnees': {}}, format='json').status_code == 404
    assert client.put(URL.format('chauffeur'), {'donnees': {'prenom': 'x' * 30_000}}, format='json').status_code == 400
    assert client.put(URL.format('chauffeur'), {'donnees': {}, 'etape': '../x'}, format='json').status_code == 400


def test_oublie_une_fois_envoye_ou_apres_trente_jours(make_user, client_for):
    client = client_for(make_user())
    client.put(URL.format('chauffeur'), {'donnees': {'prenom': 'Kofi'}}, format='json')
    BrouillonParcoursModel.objects.update(modifie_le=timezone.now() - timedelta(days=31))
    assert client.get(URL.format('chauffeur')).status_code == 404

    assert client.delete(URL.format('chauffeur')).status_code == 204
    assert not BrouillonParcoursModel.objects.exists()


def test_effaces_avec_le_compte(make_user, client_for, delete_account):
    compte = make_user()
    client_for(compte).put(URL.format('vehicule'), {'donnees': {'gamme': 'suv'}}, format='json')
    assert delete_account(compte).status_code == 204
    assert not BrouillonParcoursModel.objects.filter(compte_id=compte.pk).exists()


def test_reserve_aux_comptes_connectes(api_client):
    assert api_client.get(URL.format('chauffeur')).status_code in (401, 403)
