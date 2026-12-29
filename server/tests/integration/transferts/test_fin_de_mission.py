"""End of the rides and rentals (demande finale mobilité du 30 novembre 2026, F-12, decision 16): the mission end
code ends the booking and frees the payouts; without it, the booking is closed 24 h after its planned end and its
payouts wait for an agent."""
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.locations import services as locations_services
from apps.locations.models import LieuRemiseModel, LocationModel, VersementPartenaireModel, PartenaireLocationModel
from apps.mobilite import api as mobilite
from apps.transferts import services
from apps.transferts.models import AeroportModel, ChauffeurModel, TransfertModel, VersementChauffeurModel

T = '/api/v1/admin/transferts/'
L = '/api/v1/admin/location/'


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin'))


def _chauffeur(compte=None):
    return ChauffeurModel.objects.create(prenom='Kodjo', nom='A', telephone='+22890000001', categorie='berline',
                                         pays_versement='TG', operateur_versement='togocel', numero_versement='90000001',
                                         actif=True, photo_validee=True, compte_id=getattr(compte, 'pk', None))


def _transfert(voyageur, chauffeur, heures=-2):
    t = TransfertModel.objects.create(
        voyageur_id=voyageur.pk, aeroport=AeroportModel.objects.get(pk='LFW'), arrivee=timezone.now() + timedelta(hours=heures),
        numero_vol='AF1', passagers=1, bagages=1, categorie='berline', destination='Lomé', telephone='+22890000000',
        prix=10000, commission=1500, statut='chauffeur_assigne', chauffeur=chauffeur, code_fin='4821')
    VersementChauffeurModel.objects.create(transfert=t, chauffeur=chauffeur, montant_brut=8500, commission=0, montant=8500,
                                           date_prevue=timezone.now() + timedelta(days=1))
    return t


def test_the_code_is_four_digits():
    assert len(mobilite.code_fin()) == 4 and mobilite.code_fin().isdigit()
    assert mobilite.code_fin_valide('4821', ' 48 21 ') and not mobilite.code_fin_valide('4821', '0000')
    assert not mobilite.code_fin_valide('', '')


def test_the_driver_ends_the_ride_with_the_code(make_user, client_for):
    """R-10: with the code, « Terminée » and the payout follows (within 48 h)."""
    compte, voyageur = make_user(), make_user()
    c = _chauffeur(compte)
    t = _transfert(voyageur, c)
    assert client_for(voyageur).get(f'/api/v1/transferts/{t.pk}/').data['code_fin'] == '4821'
    client = client_for(compte)
    url = f'/api/v1/transferts/espace-chauffeur/missions/transfert/{t.pk}/terminer/'
    r = client.post(url, {'code': '1111'}, format='json')
    assert r.status_code == 400 and 'incorrect' in r.data['detail']
    assert client.post(url, {'code': '4821'}, format='json').status_code == 200
    t.refresh_from_db()
    assert (t.statut, t.cloture, t.fin_a_confirmer) == ('termine', 'code', False)
    assert VersementChauffeurModel.objects.get(transfert=t).date_prevue <= timezone.now()
    assert client_for(voyageur).get(f'/api/v1/transferts/{t.pk}/').data['code_fin'] is None


def test_without_the_code_the_ride_is_closed_after_24_hours_and_its_payout_waits(make_user, admin, settings):
    """R-11 / R-31: closed « Terminée » 24 h after the planned end, payouts blocked until an agent confirms."""
    c = _chauffeur()
    t = _transfert(make_user(), c, heures=-30)
    recent = _transfert(make_user(), c, heures=-3)
    assert services.cloturer_sans_code() == 1
    t.refresh_from_db()
    recent.refresh_from_db()
    assert (t.statut, t.cloture, t.fin_a_confirmer) == ('termine', 'auto', True) and recent.statut == 'chauffeur_assigne'
    assert mobilite.LIBELLES_CYCLE[mobilite.statut_unifie(t.statut, t.arrivee)] == 'Terminée'
    VersementChauffeurModel.objects.filter(transfert=t).update(date_prevue=timezone.now() - timedelta(hours=1))
    du = VersementChauffeurModel.objects.filter(statut='planifie', date_prevue__lte=timezone.now(), transfert__statut='termine',
                                                transfert__fin_a_confirmer=False)
    assert not du.exists()  # nothing goes without the code or an agent

    a_traiter = admin.get('/api/v1/admin/mobilite/a-traiter/').data['versements_a_confirmer']
    assert [x['reference'] for x in a_traiter] == [t.reference]
    r = admin.post(f'{T}transferts/{t.pk}/fin/', {'action': 'litige', 'motif': 'court'}, format='json')
    assert r.status_code == 400
    r = admin.post(f'{T}transferts/{t.pk}/fin/', {'action': 'litige', 'motif': 'Le voyageur dit ne pas avoir été pris.'},
                   format='json')
    assert r.status_code == 200 and r.data['fin_a_confirmer'] is True and r.data['fin_litige']
    r = admin.post(f'{T}transferts/{t.pk}/fin/', {'action': 'confirmer'}, format='json')
    assert r.status_code == 200 and r.data['fin_a_confirmer'] is False
    assert du.exists()


def test_the_agent_enters_the_code_given_on_the_phone(make_user, admin):
    t = _transfert(make_user(), _chauffeur())
    r = admin.post(f'{T}transferts/{t.pk}/fin/', {'action': 'code', 'code': '4821'}, format='json')
    assert r.status_code == 200 and (r.data['statut'], r.data['cloture']) == ('termine', 'agent')


def test_a_rental_without_its_code_is_closed_and_its_payout_waits(make_user, admin):
    lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')
    p = PartenaireLocationModel.objects.create(nom='Yao', contact='Yao', telephone='+22890112233', pays_versement='TG',
                                               operateur_versement='togocel', numero_versement='90112233')
    debut = timezone.now() - timedelta(days=3)
    loc = LocationModel.objects.create(
        voyageur_id=make_user().pk, formule='avec_chauffeur', lieu_prise=lieu, lieu_retour=lieu, debut=debut,
        fin=debut + timedelta(days=1), passagers=1, telephone='+22890000000', precisions='-', jours=1, prix_jour=20000,
        frais_lieux=0, prix=20000, commission=3000, statut='partenaire_assigne', partenaire=p, code_fin='1234')
    VersementPartenaireModel.objects.create(location=loc, partenaire=p, montant_brut=20000, commission=3000, montant=17000,
                                            date_prevue=timezone.now() - timedelta(hours=1))
    assert locations_services.cloturer_sans_code() == 1
    loc.refresh_from_db()
    assert (loc.statut, loc.fin_a_confirmer) == ('terminee', True)
    assert [x['reference'] for x in admin.get('/api/v1/admin/mobilite/a-traiter/').data['versements_a_confirmer']] == [
        loc.reference]
    assert admin.post(f'{L}locations/{loc.pk}/fin/', {'action': 'confirmer'}, format='json').data['fin_a_confirmer'] is False


def test_the_owner_ends_a_rental_with_the_code(make_user, client_for):
    compte = make_user()
    lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')
    p = PartenaireLocationModel.objects.create(nom='Yao', contact='Yao', telephone='+22890112233', pays_versement='TG',
                                               operateur_versement='togocel', numero_versement='90112233',
                                               compte_id=compte.pk)
    debut = timezone.now() - timedelta(hours=5)
    loc = LocationModel.objects.create(
        voyageur_id=make_user().pk, formule='sans_chauffeur', lieu_prise=lieu, lieu_retour=lieu, debut=debut,
        fin=debut + timedelta(hours=4), passagers=1, telephone='+22890000000', precisions='-', jours=1, prix_jour=20000,
        frais_lieux=0, prix=20000, commission=3000, statut='partenaire_assigne', partenaire=p, code_fin='1234')
    client = client_for(compte)
    assert client.get('/api/v1/locations/espace-proprietaire/').data['locations'][0]['a_terminer'] is True
    r = client.post(f'/api/v1/locations/espace-proprietaire/locations/{loc.pk}/terminer/', {'code': '1234'}, format='json')
    assert r.status_code == 200
    loc.refresh_from_db()
    assert (loc.statut, loc.cloture) == ('terminee', 'code')


def test_after_five_wrong_codes_only_an_agent_ends_the_ride(make_user, client_for, admin):
    """ADR-087: the right code no longer helps the driver, and the team is told once."""
    compte = make_user()
    t = _transfert(make_user(), _chauffeur(compte))
    client, url = client_for(compte), f'/api/v1/transferts/espace-chauffeur/missions/transfert/{t.pk}/terminer/'
    mail.outbox.clear()
    answers = [client.post(url, {'code': code}, format='json').data['detail']
               for code in ('0000', '0001', '0002', '0003', '0004', '4821')]
    assert all('incorrect' in answer for answer in answers[:4]) and all('Trop de codes' in a for a in answers[4:])
    t.refresh_from_db()
    assert t.statut == 'chauffeur_assigne'
    assert [m.subject for m in mail.outbox] == [f'[Kwa-Ba] Code de fin de mission bloqué : {t.reference}']
    assert admin.post(f'{T}transferts/{t.pk}/fin/', {'action': 'code', 'code': '4821'}, format='json').status_code == 200


def test_a_ride_is_not_ended_before_its_time(make_user, client_for):
    compte = make_user()
    t = _transfert(make_user(), _chauffeur(compte), heures=24)
    r = client_for(compte).post(f'/api/v1/transferts/espace-chauffeur/missions/transfert/{t.pk}/terminer/',
                                {'code': '4821'}, format='json')
    assert r.status_code == 400 and 'pas encore commencé' in r.data['detail']


def test_the_owner_has_five_tries_too(make_user, client_for):
    compte = make_user()
    lieu = LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')
    p = PartenaireLocationModel.objects.create(nom='Yao', contact='Yao', telephone='+22890112233', pays_versement='TG',
                                               operateur_versement='togocel', numero_versement='90112233',
                                               compte_id=compte.pk)
    debut = timezone.now() - timedelta(hours=5)
    loc = LocationModel.objects.create(
        voyageur_id=make_user().pk, formule='sans_chauffeur', lieu_prise=lieu, lieu_retour=lieu, debut=debut,
        fin=debut + timedelta(hours=4), passagers=1, telephone='+22890000000', precisions='-', jours=1, prix_jour=20000,
        frais_lieux=0, prix=20000, commission=3000, statut='partenaire_assigne', partenaire=p, code_fin='1234')
    client, url = client_for(compte), f'/api/v1/locations/espace-proprietaire/locations/{loc.pk}/terminer/'
    answers = [client.post(url, {'code': code}, format='json') for code in ('0000', '0001', '0002', '0003', '0004', '1234')]
    assert {r.status_code for r in answers} == {400} and 'Trop de codes' in answers[-1].data['detail']
    loc.refresh_from_db()
    assert loc.statut == 'partenaire_assigne'
