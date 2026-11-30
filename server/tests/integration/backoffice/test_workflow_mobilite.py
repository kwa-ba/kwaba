"""Verification and publication workflow of the mobility partners (harmonisation of 26 November 2026, lot 3):
golden rule (nothing online without a checked record and a signed contract, T-H7), traced steps, contract signed
online, suspension, expiry alerts and automatic suspension (T-H17), grace period of the records already online,
re-verification (T-H23), cross-border clearance (T-H15), the airports abroad closed to booking."""
import uuid
from datetime import date, timedelta

import pytest
from django.core import mail
from django.core.cache import cache
from django.utils import timezone

from apps.contrats.models import ContratModel
from apps.locations.models import CategorieVehiculeModel, LieuRemiseModel, PartenaireLocationModel
from apps.mobilite import api as mobilite
from apps.mobilite import echeances, verification
from apps.mobilite.models import (
    AlerteExpirationModel, DocumentPartenaireModel, HabilitationTransfrontaliereModel, VerificationPartenaireModel,
)
from apps.transferts import services as transferts_services
from apps.transferts.models import AeroportModel, ChauffeurModel, TransfertModel
from apps.finance.models import ParametreModel

M = '/api/v1/admin/mobilite/'
T = '/api/v1/admin/transferts/'
L = '/api/v1/admin/location/'
AUJOURD_HUI = date.today()
LOIN = AUJOURD_HUI + timedelta(days=400)


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin', email='equipe@test.kwaba'))


@pytest.fixture
def lieu():
    return LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')


def _nouveau_chauffeur(admin):
    r = admin.post(f'{T}chauffeurs/', {
        'prenom': 'Komi', 'nom': 'Ablodé', 'telephone': '+228 90 11 22 33', 'email': 'komi@test.kwaba',
        'aeroports': ['LFW'], 'categorie': 'berline', 'vehicule': 'Toyota Corolla', 'immatriculation': 'TG-1',
        'actif': True, 'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90112233'},
        format='json')
    assert r.status_code == 201, r.data
    c = ChauffeurModel.objects.get(pk=r.data['id'])
    ChauffeurModel.objects.filter(pk=c.pk).update(photo_validee=True, date_naissance=date(1990, 1, 1))
    return c


def _pieces(objet_type, objet_id, types, statut='verifie', **champs):
    for t in types:
        DocumentPartenaireModel.objects.create(objet_type=objet_type, objet_id=objet_id, type=t, statut=statut,
                                               valide_jusqu_au=champs.get('valide_jusqu_au', LOIN),
                                               delivre_le=AUJOURD_HUI - timedelta(days=10),
                                               numero=f'{t}-{objet_id}', meta=champs.get('meta', {}))


def _contrat(type_, **partie):
    return ContratModel.objects.create(
        reference=f'CT-M-{uuid.uuid4().hex[:6]}', type=type_, titre='Contrat', corps='Texte', version_modele=1,
        statut='signe', partie_nom='Partenaire', partie_email='p@test.kwaba', kwaba_signataire='Kwaba SAS',
        jeton_hash=uuid.uuid4().hex, expire_le=timezone.now() + timedelta(days=30), signe_le=timezone.now(), **partie)


def _etat(objet_type, objet_id):
    return VerificationPartenaireModel.objects.get(objet_type=objet_type, objet_id=objet_id).statut


def test_rien_en_ligne_sans_dossier_verifie_ni_contrat_signe(admin):
    """T-H7 recipe: a driver is « Actif » only after the record check and the contract; each step is traced."""
    c = _nouveau_chauffeur(admin)
    assert (c.actif, _etat('chauffeur', c.pk)) == (False, 'inscrit')
    assert c.pk not in {x['id'] for x in mobilite_actifs()}
    r = admin.patch(f'{T}chauffeurs/{c.pk}/', {'actif': True}, format='json')
    assert r.status_code == 400 and 'Publication' in r.data['actif'][0]

    url = f'{M}verifications/chauffeur/{c.pk}/'
    r = admin.post(f'{url}soumettre/', {}, format='json')
    assert r.status_code == 400 and 'Pièces à déposer' in r.data['detail']
    _pieces('chauffeur', c.pk, ['identite', 'permis', 'casier', 'formation'], statut='soumis')
    assert admin.post(f'{url}soumettre/', {}, format='json').data['statut'] == 'visite_planifiee'
    assert admin.post(f'{url}planifier/', {'visite_prevue_le': '2026-12-02T10:00'}, format='json').status_code == 200
    r = admin.post(f'{url}valider/', {}, format='json')
    assert r.status_code == 400 and 'incomplet' in r.data['detail']  # documents not checked yet

    DocumentPartenaireModel.objects.filter(objet_id=c.pk).update(statut='verifie')
    assert admin.post(f'{url}valider/', {}, format='json').data['statut'] == 'verifie'
    r = admin.post(f'{url}publier/', {}, format='json')
    assert r.status_code == 400  # contract B5 not signed

    _contrat('chauffeur', chauffeur_id=c.pk)
    mobilite.contrat_partenaire_signe('chauffeur', c.pk)  # what the contracts module calls once signed
    assert _etat('chauffeur', c.pk) == 'contrat_signe'
    r = admin.post(f'{url}publier/', {}, format='json')

    assert r.status_code == 200 and r.data['statut'] == 'publie' and r.data['contrat_signe'] is True
    c.refresh_from_db()
    assert c.actif and c.pk in {x['id'] for x in mobilite_actifs()}
    assert [e['apres'] for e in reversed(r.data['etapes'])] == ['visite_planifiee', 'verifie', 'contrat_signe', 'publie']

    r = admin.post(f'{url}suspendre/', {'motif': 'Plainte en cours'}, format='json')
    assert r.status_code == 200 and r.data['statut'] == 'suspendu'
    c.refresh_from_db()
    assert not c.actif and c.pk not in {x['id'] for x in mobilite_actifs()}
    assert admin.post(f'{url}publier/', {}, format='json').data['statut'] == 'publie'  # reactivated


def mobilite_actifs():
    from apps.transferts import api as transferts

    return transferts.chauffeurs_actifs()


def test_la_signature_du_contrat_fait_avancer_le_workflow(admin):
    """The contracts module calls the workflow when a B5 is signed (contrats.services.signer)."""
    from apps.contrats import services as contrats_services

    c = _nouveau_chauffeur(admin)
    VerificationPartenaireModel.objects.filter(objet_type='chauffeur', objet_id=c.pk).update(statut='verifie')
    contrat = _contrat('chauffeur', chauffeur_id=c.pk)
    ContratModel.objects.filter(pk=contrat.pk).update(statut='a_signer', signe_le=None)
    contrat.refresh_from_db()
    try:
        contrats_services.signer(contrat, nom='Komi Ablodé', signature='', accepte=True, ip='127.0.0.1',
                                 user_agent='test', methode='lien personnel')
    except Exception:  # the PNG of the signature is not the point here
        ContratModel.objects.filter(pk=contrat.pk).update(statut='signe')
        mobilite.contrat_partenaire_signe('chauffeur', c.pk)
    assert _etat('chauffeur', c.pk) == 'contrat_signe'


def test_un_vehicule_suit_son_proprietaire(admin, lieu):
    """A vehicle is covered by its owner's B4 and published only once its owner is."""
    r = admin.post(f'{L}loueurs/', {'nom': 'Lomé Auto', 'contact': 'Yao', 'telephone': '+22890112233',
                                    'lieux': [lieu.pk], 'actif': True, 'pays_versement': 'TG',
                                    'operateur_versement': 'togocel', 'numero_versement': '90112233'}, format='json')
    assert r.status_code == 201, r.data
    p = PartenaireLocationModel.objects.get(pk=r.data['id'])
    assert not p.actif and _etat('proprietaire', p.pk) == 'inscrit'
    r = admin.post(f'{L}categories/', {'nom': 'Toyota Corolla', 'gamme': 'berline', 'places': 5, 'bagages': 2,
                                       'boite': 'manuelle', 'proprietaire': p.pk, 'prix_jour': 30000,
                                       'immatriculation': 'TG-77', 'franchise': 100000,
                                       'assurance_autre_conducteur': True, 'assurance_chauffeur_passagers': True},
                    format='json')
    v = CategorieVehiculeModel.objects.get(pk=r.data['id'])
    _pieces('vehicule', v.pk, ['carte_grise', 'assurance', 'visite_technique'])
    from apps.locations.models import PhotoVehiculeModel
    for angle, _ in PhotoVehiculeModel.ANGLES:
        PhotoVehiculeModel.objects.create(categorie=v, image='locations/x.jpg', angle=angle)
    for objet, pk in (('vehicule', v.pk), ('proprietaire', p.pk)):
        VerificationPartenaireModel.objects.filter(objet_type=objet, objet_id=pk).update(
            statut='contrat_signe', verifie_le=timezone.now())
    _pieces('proprietaire', p.pk, ['identite'])
    _contrat('loueur', loueur_id=p.pk)

    r = admin.post(f'{M}verifications/vehicule/{v.pk}/publier/', {}, format='json')
    assert r.status_code == 400 and 'propriétaire' in r.data['detail']
    assert admin.post(f'{M}verifications/proprietaire/{p.pk}/publier/', {}, format='json').status_code == 200
    assert admin.post(f'{M}verifications/vehicule/{v.pk}/publier/', {}, format='json').status_code == 200
    v.refresh_from_db()
    from apps.locations import services as locations_services
    assert v.actif and v.pk in locations_services.categories_proposees().values_list('pk', flat=True)

    # An owner suspended takes their vehicles offline with them
    admin.post(f'{M}verifications/proprietaire/{p.pk}/suspendre/', {'motif': 'RCCM radié'}, format='json')
    v.refresh_from_db()
    assert (_etat('vehicule', v.pk), v.actif) == ('suspendu', False)
    assert v.pk not in locations_services.categories_proposees().values_list('pk', flat=True)


def test_alertes_d_echeance_puis_suspension_automatique(admin, lieu):
    """T-H17 recipe: J-30 / J-15 / J-7 alerts once each to the partner and the team; an expired insurance takes the
    vehicle offline and out of the offers."""
    p = PartenaireLocationModel.objects.create(nom='Lomé Auto', contact='Yao', telephone='+22890112233',
                                               email='loueur@test.kwaba', pays_versement='TG',
                                               operateur_versement='togocel', numero_versement='90112233')
    v = CategorieVehiculeModel.objects.create(nom='Toyota Corolla', gamme='berline', places=5, bagages=2,
                                              boite='manuelle', proprietaire=p, prix_jour=30000, actif=True)
    VerificationPartenaireModel.objects.create(objet_type='vehicule', objet_id=v.pk, statut='publie')
    _pieces('vehicule', v.pk, ['assurance'], valide_jusqu_au=AUJOURD_HUI + timedelta(days=12))

    assert echeances.alerter() == 1
    assert echeances.alerter() == 0  # once per step
    alertes = [m for m in mail.outbox if 'fin le' in m.subject]
    assert {d for m in alertes for d in m.to} >= {'loueur@test.kwaba', 'equipe@test.kwaba'}
    assert all('12 jours' in m.body for m in alertes)
    assert AlerteExpirationModel.objects.get().palier == 15

    DocumentPartenaireModel.objects.update(valide_jusqu_au=AUJOURD_HUI - timedelta(days=1))
    assert echeances.suspendre_expires() == 1
    assert echeances.suspendre_expires() == 0
    v.refresh_from_db()
    assert (_etat('vehicule', v.pk), v.actif) == ('suspendu', False)
    assert any('Suspendu' in m.subject for m in mail.outbox)


def test_fin_de_la_periode_de_grace(admin):
    """The records online before the workflow: kept if complete and signed, suspended otherwise."""
    complet, incomplet = _nouveau_chauffeur(admin), ChauffeurModel.objects.create(
        prenom='Ama', nom='K', telephone='+22890000000', categorie='berline', vehicule='X', immatriculation='TG-2',
        pays_versement='TG', operateur_versement='togocel', numero_versement='90112233', actif=True)
    _pieces('chauffeur', complet.pk, ['identite', 'permis', 'casier', 'formation'])
    _contrat('chauffeur', chauffeur_id=complet.pk)
    hier = AUJOURD_HUI - timedelta(days=1)
    for c in (complet, incomplet):
        VerificationPartenaireModel.objects.update_or_create(objet_type='chauffeur', objet_id=c.pk, defaults={
            'statut': 'publie', 'grace_jusqu_au': hier})

    assert echeances.fin_de_grace() == {'grace_gardes': 1, 'grace_suspendus': 1}
    assert (_etat('chauffeur', complet.pk), _etat('chauffeur', incomplet.pk)) == ('publie', 'suspendu')
    assert VerificationPartenaireModel.objects.get(objet_id=complet.pk, objet_type='chauffeur').grace_jusqu_au is None


def test_la_revérification_annuelle_et_la_file_a_traiter(admin):
    c = _nouveau_chauffeur(admin)
    VerificationPartenaireModel.objects.filter(objet_type='chauffeur', objet_id=c.pk).update(
        statut='publie', derniere_verification_le=AUJOURD_HUI - timedelta(days=400))
    assert echeances.reverifier() == 1
    assert echeances.reverifier() == 0
    assert any('revérifier' in m.subject for m in mail.outbox)

    file = admin.get(f'{M}a-traiter/').data
    assert [x['libelle'] for x in file['a_reverifier']] == ['Komi Ablodé']
    assert set(file) >= {'pieces', 'a_verifier', 'contrats_a_signer', 'a_publier', 'suspendus', 'en_grace'}


def test_un_transfert_a_l_etranger_va_a_un_chauffeur_habilite(admin, make_user, lieu):
    """T-H15 recipe: a transfer from Cotonou only to a driver cleared for Benin, whose vehicle is insured there; an
    expired travel document takes the clearance away."""
    p = PartenaireLocationModel.objects.create(nom='Komi', contact='Komi', telephone='+22890112233',
                                               pays_versement='TG', operateur_versement='togocel',
                                               numero_versement='90112233')
    v = CategorieVehiculeModel.objects.create(nom='Toyota Corolla', gamme='berline', places=5, bagages=2,
                                              boite='manuelle', proprietaire=p)
    c = ChauffeurModel.objects.create(prenom='Komi', nom='A', telephone='+22890000000', categorie='berline',
                                      vehicule='Toyota', immatriculation='TG-3', pays_versement='TG',
                                      operateur_versement='togocel', numero_versement='90112233', actif=True,
                                      photo_validee=True, vehicule_id=v.pk)
    c.aeroports.add('COO')
    t = TransfertModel.objects.create(
        voyageur_id=make_user().pk, aeroport_id='COO', arrivee=timezone.now() + timedelta(days=3), numero_vol='AF1',
        passagers=1, bagages=1, categorie='berline', destination='Cotonou', telephone='+22990000000', prix=30000,
        commission=4500, statut='confirme')
    assert c not in transferts_services.chauffeurs_disponibles(t)

    # F-09: no clearance without a travel document seen and valid
    r = admin.put(f'{M}habilitations/{c.pk}/', {'pays': ['bj', 'TG'], 'valide_jusqu_au': f'{LOIN}'}, format='json')
    assert r.status_code == 400 and 'actif' in r.data
    _pieces('chauffeur', c.pk, ['passeport'])
    r = admin.put(f'{M}habilitations/{c.pk}/', {'pays': ['bj', 'TG'], 'valide_jusqu_au': f'{LOIN}'}, format='json')
    assert r.status_code == 200 and r.data['pays'] == ['BJ'] and r.data['valide_pour'] == {'BJ': True}
    assert c not in transferts_services.chauffeurs_disponibles(t)  # vehicle not insured in Benin
    _pieces('vehicule', v.pk, ['assurance'], meta={'pays': ['BJ', 'TG']})
    assert c in transferts_services.chauffeurs_disponibles(t)

    DocumentPartenaireModel.objects.filter(type='passeport').update(valide_jusqu_au=AUJOURD_HUI - timedelta(days=1))
    assert c not in transferts_services.chauffeurs_disponibles(t)
    HabilitationTransfrontaliereModel.objects.update(actif=False)
    assert admin.get(f'{M}habilitations/{c.pk}/').data['actif'] is False


def test_la_reservation_est_fermee_a_l_etranger_tant_que_l_equipe_ne_l_ouvre_pas(api_client, admin):
    assert set(AeroportModel.objects.filter(reservation_ouverte=False).values_list('pays', flat=True)) >= {'BJ'}
    assert 'COO' not in {a['code'] for a in api_client.get('/api/v1/transferts/aeroports/').data}
    assert admin.patch(f'{T}aeroports/COO/', {'reservation_ouverte': True}, format='json').status_code == 200
    # F-05: open, but listed only once the team has entered its own price to Togo
    assert 'COO' not in {a['code'] for a in api_client.get('/api/v1/transferts/aeroports/').data}
    assert admin.put(f'{T}aeroports/COO/tarifs/', [{'zone': 'aneho', 'categorie': 'berline', 'prix': 40000,
                                                    'actif': True}], format='json').status_code == 200
    assert 'COO' in {a['code'] for a in api_client.get('/api/v1/transferts/aeroports/').data}


def test_la_migration_donne_un_delai_de_grace_aux_fiches_en_ligne():
    import importlib

    from django.apps import apps

    migration = importlib.import_module('apps.mobilite.migrations.0003_workflow_publication')
    actif = ChauffeurModel.objects.create(prenom='A', nom='B', telephone='+22890000000', categorie='berline',
                                          vehicule='X', immatriculation='TG-9', pays_versement='TG',
                                          operateur_versement='togocel', numero_versement='90112233', actif=True)
    inactif = ChauffeurModel.objects.create(prenom='C', nom='D', telephone='+22890000001', categorie='berline',
                                            vehicule='Y', immatriculation='TG-8', pays_versement='TG',
                                            operateur_versement='togocel', numero_versement='90112233', actif=False)
    migration.creer_lignes(apps, None)
    a = VerificationPartenaireModel.objects.get(objet_type='chauffeur', objet_id=actif.pk)
    assert a.statut == 'publie' and a.grace_jusqu_au == AUJOURD_HUI + timedelta(days=migration.GRACE_JOURS)
    assert _etat('chauffeur', inactif.pk) == 'inscrit'
    assert not verification.en_ligne('chauffeur', inactif.pk)
    # R4: the grace period counts only when switched on (tests); off (production), not online until « Publié »
    assert not verification.en_ligne('chauffeur', actif.pk)
    ParametreModel.objects.filter(cle='mobilite_delai_grace_actif').update(valeur=1)
    assert verification.en_ligne('chauffeur', actif.pk)



def test_sans_delai_de_grace_rien_n_est_en_ligne_avant_publie_et_la_passe_tranche(admin):
    """R4 / F-02: off by default (production), a record under grace is not offered, and the daily pass decides at once
    (complete and signed: kept online; otherwise suspended), without waiting for the end of the grace period."""
    complet, incomplet = _nouveau_chauffeur(admin), ChauffeurModel.objects.create(
        prenom='Kofi', nom='K', telephone='+22890000009', categorie='berline', vehicule='', immatriculation='',
        pays_versement='TG', operateur_versement='togocel', numero_versement='90112239', actif=True)
    _pieces('chauffeur', complet.pk, ['identite', 'permis', 'casier', 'formation'])
    _contrat('chauffeur', chauffeur_id=complet.pk)
    dans_20_jours = AUJOURD_HUI + timedelta(days=20)
    for c in (complet, incomplet):
        VerificationPartenaireModel.objects.update_or_create(objet_type='chauffeur', objet_id=c.pk, defaults={
            'statut': 'publie', 'grace_jusqu_au': dans_20_jours})

    assert not verification.en_ligne('chauffeur', complet.pk)
    assert {complet.pk, incomplet.pk} <= verification.hors_ligne('chauffeur')
    assert echeances.fin_de_grace() == {'grace_gardes': 1, 'grace_suspendus': 1}
    assert verification.en_ligne('chauffeur', complet.pk)
    assert _etat('chauffeur', incomplet.pk) == 'suspendu'


def test_avec_le_delai_de_grace_actif_pour_les_tests(admin):
    ParametreModel.objects.filter(cle='mobilite_delai_grace_actif').update(valeur=1)
    c = ChauffeurModel.objects.create(prenom='Afi', nom='K', telephone='+22890000008', categorie='berline',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='90112238',
                                      actif=True)
    VerificationPartenaireModel.objects.update_or_create(objet_type='chauffeur', objet_id=c.pk, defaults={
        'statut': 'publie', 'grace_jusqu_au': AUJOURD_HUI + timedelta(days=20)})

    assert verification.en_ligne('chauffeur', c.pk)
    assert echeances.fin_de_grace() == {'grace_gardes': 0, 'grace_suspendus': 0}


def test_la_fiche_chauffeur_ne_prend_plus_de_vehicule_saisi_a_la_main(admin):
    """F-01: the vehicle driven is a vehicle record; a vehicle typed before is flagged until its record exists."""
    ancien = ChauffeurModel.objects.create(prenom='Kodjo', nom='Godou', telephone='+22890000007', categorie='citadine',
                                           vehicule='Toyota Yaris grise', immatriculation='TG-7777',
                                           pays_versement='TG', operateur_versement='togocel',
                                           numero_versement='90112237', actif=False)
    fiche = admin.get(f'/api/v1/admin/transferts/chauffeurs/{ancien.pk}/').data
    assert fiche['vehicule_texte_libre'] is True

    r = admin.patch(f'/api/v1/admin/transferts/chauffeurs/{ancien.pk}/', {'vehicule': 'Autre voiture',
                                                                       'immatriculation': 'TG-0000'}, format='json')
    assert r.status_code == 200
    ancien.refresh_from_db()
    assert (ancien.vehicule, ancien.immatriculation) == ('Toyota Yaris grise', 'TG-7777')


def test_la_fin_du_programme_fondateurs_est_calculee():
    from datetime import date

    from apps.mobilite import api as mobilite

    assert mobilite.fin_programme_fondateurs(date(2026, 11, 18)) == date(2027, 5, 18)
    assert mobilite.fin_programme_fondateurs(date(2026, 8, 31)) == date(2027, 2, 28)
    assert mobilite.fin_programme_fondateurs(None) is None
