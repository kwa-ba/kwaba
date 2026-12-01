"""Demande finale mobilité du 30 novembre 2026, lot C: expiry and automatic suspension (F-14), levels (F-15), checks at
the entry (F-16), labels (F-17)."""
from datetime import date, timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.finance.models import ParametreModel
from apps.locations import services as locations_services
from apps.locations.models import CategorieVehiculeModel, PartenaireLocationModel
from apps.mobilite import api as mobilite, echeances, verification
from apps.mobilite.models import DocumentPartenaireModel, HabilitationTransfrontaliereModel, VerificationPartenaireModel
from apps.transferts.models import ChauffeurModel

M = '/api/v1/admin/mobilite/'
T = '/api/v1/admin/transferts/'
AUJOURD_HUI = date.today()


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin', email='equipe@test.kwaba'))


def _proprietaire():
    return PartenaireLocationModel.objects.create(nom='Yao Mensah', contact='Yao', telephone='+22890112233',
                                                  pays_versement='TG', operateur_versement='togocel',
                                                  numero_versement='90112233', actif=True)


def _en_ligne(objet_type, objet_id):
    v = verification.etat(objet_type, objet_id)
    VerificationPartenaireModel.objects.filter(pk=v.pk).update(statut=verification.EN_LIGNE)


def _piece(objet_type, objet_id, type_, fin, **meta):
    return DocumentPartenaireModel.objects.create(objet_type=objet_type, objet_id=objet_id, type=type_, statut='verifie',
                                                  numero=f'{type_}-{objet_id}', valide_jusqu_au=fin,
                                                  delivre_le=AUJOURD_HUI - timedelta(days=10), meta=meta)


def _vehicule(**champs):
    p = _proprietaire()
    v = CategorieVehiculeModel.objects.create(nom='Yaris', gamme='citadine', places=5, proprietaire=p, prix_jour=20000,
                                              actif=True, avec_chauffeur=True, sans_chauffeur=False, **champs)
    return v


def test_an_expired_test_with_an_appointment_is_tolerated_7_days(settings):
    """R-32: online 7 days with an appointment, then suspended; without one, suspended at once."""
    hier = AUJOURD_HUI - timedelta(days=1)
    avec_rdv = _vehicule(visite_technique_fin=hier, visite_technique_rdv=AUJOURD_HUI + timedelta(days=3))
    sans_rdv = _vehicule(visite_technique_fin=hier)
    for v in (avec_rdv, sans_rdv):
        _en_ligne('vehicule', v.pk)
        _piece('vehicule', v.pk, 'visite_technique', hier)
    echeances.suspendre_expires()
    assert verification.en_ligne('vehicule', avec_rdv.pk) and not verification.en_ligne('vehicule', sans_rdv.pk)
    proposes = set(locations_services.categories_proposees().values_list('pk', flat=True))
    assert avec_rdv.pk in proposes and sans_rdv.pk not in proposes

    # 8 days after the end of the test: suspended, even with the appointment
    DocumentPartenaireModel.objects.filter(objet_id=avec_rdv.pk).update(valide_jusqu_au=AUJOURD_HUI - timedelta(days=8))
    CategorieVehiculeModel.objects.filter(pk=avec_rdv.pk).update(visite_technique_fin=AUJOURD_HUI - timedelta(days=8))
    echeances.suspendre_expires()
    assert not verification.en_ligne('vehicule', avec_rdv.pk)
    assert avec_rdv.pk not in set(locations_services.categories_proposees().values_list('pk', flat=True))


def test_only_the_insurance_and_the_licence_suspend_at_once():
    """F-14: the insurance and the licence suspend at their date; the identity document does not any more."""
    hier = AUJOURD_HUI - timedelta(days=1)
    c1 = ChauffeurModel.objects.create(prenom='A', nom='B', telephone='+22890000011', categorie='berline',
                                       pays_versement='TG', operateur_versement='togocel', numero_versement='1')
    c2 = ChauffeurModel.objects.create(prenom='C', nom='D', telephone='+22890000012', categorie='berline',
                                       pays_versement='TG', operateur_versement='togocel', numero_versement='2')
    for c, type_ in ((c1, 'permis'), (c2, 'identite')):
        _en_ligne('chauffeur', c.pk)
        _piece('chauffeur', c.pk, type_, hier)
    echeances.suspendre_expires()
    assert not verification.en_ligne('chauffeur', c1.pk) and verification.en_ligne('chauffeur', c2.pk)


def test_an_expired_travel_document_deactivates_the_clearance_only():
    c = ChauffeurModel.objects.create(prenom='A', nom='B', telephone='+22890000013', categorie='berline',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='1')
    _en_ligne('chauffeur', c.pk)
    HabilitationTransfrontaliereModel.objects.create(chauffeur_id=c.pk, pays=['BJ'], actif=True,
                                                     valide_jusqu_au=AUJOURD_HUI + timedelta(days=100))
    _piece('chauffeur', c.pk, 'passeport', AUJOURD_HUI - timedelta(days=1))
    echeances.suspendre_expires()
    assert not HabilitationTransfrontaliereModel.objects.get(chauffeur_id=c.pk).actif
    assert verification.en_ligne('chauffeur', c.pk)  # still active in Togo


def test_a_criminal_record_receipt_is_reminded_after_30_days(admin):
    """R-27: the receipt is enough; the partner is reminded once after 30 days."""
    c = ChauffeurModel.objects.create(prenom='A', nom='B', telephone='+22890000014', categorie='berline',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='1')
    r = admin.post(f'{M}dossiers/chauffeur/{c.pk}/', {
        'type': 'casier', 'delivre_le': f'{AUJOURD_HUI - timedelta(days=5)}', 'meta': '{"recepisse": true}'},
        format='multipart')
    assert r.status_code == 201, r.data
    doc = DocumentPartenaireModel.objects.get(objet_id=c.pk, type='casier')
    assert doc.meta['recepisse'] is True
    assert echeances.relancer_recepisses() == 0
    DocumentPartenaireModel.objects.filter(pk=doc.pk).update(depose_le=timezone.now() - timedelta(days=31))
    assert echeances.relancer_recepisses() == 1
    assert echeances.relancer_recepisses() == 0  # once


def test_the_licence_needs_only_its_date(admin):
    """F-16 / R-02: number, categories and validity optional; a licence of less than 3 years refused."""
    c = ChauffeurModel.objects.create(prenom='A', nom='B', telephone='+22890000015', categorie='berline',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='1')
    url = f'{M}dossiers/chauffeur/{c.pk}/'
    r = admin.post(url, {'type': 'permis', 'delivre_le': f'{AUJOURD_HUI - timedelta(days=2 * 365)}'}, format='multipart')
    assert r.status_code == 400 and '3 ans' in str(r.data)
    r = admin.post(url, {'type': 'permis', 'delivre_le': f'{AUJOURD_HUI - timedelta(days=5 * 365)}'}, format='multipart')
    assert r.status_code == 201, r.data


def test_one_driver_per_phone_number(admin):
    corps = {'prenom': 'Komi', 'nom': 'A', 'telephone': '+228 90 11 22 99', 'aeroports': ['LFW'], 'categorie': 'berline',
             'pays_versement': 'TG', 'operateur_versement': 'togocel', 'numero_versement': '90112299'}
    assert admin.post(f'{T}chauffeurs/', corps, format='json').status_code == 201
    r = admin.post(f'{T}chauffeurs/', {**corps, 'telephone': '90112299'}, format='json')
    assert r.status_code == 400 and 'numéro' in str(r.data['telephone'])


def test_warnings_for_a_mobile_money_account_in_another_name():
    """R-28: a warning for the agent, never a refusal."""
    c = ChauffeurModel.objects.create(prenom='Komi', nom='Ablodé', telephone='+22890000016', categorie='berline',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='1',
                                      titulaire_mobile_money='Afi Mensah')
    assert 'Mobile Money' in mobilite.dossier_partenaire('chauffeur', c.pk)['avertissements'][0]


def test_a_minibus_of_more_than_8_passengers_needs_the_category_d():
    v = _vehicule()
    CategorieVehiculeModel.objects.filter(pk=v.pk).update(gamme='minibus', places=15)
    c = ChauffeurModel.objects.create(prenom='A', nom='B', telephone='+22890000017', categorie='minibus',
                                      pays_versement='TG', operateur_versement='togocel', numero_versement='1',
                                      vehicule_id=v.pk)
    cle = 'Permis catégorie D vu (plus de 8 passagers)'
    assert mobilite.dossier_partenaire('chauffeur', c.pk)['autres'][cle] is False
    _piece('chauffeur', c.pk, 'permis', AUJOURD_HUI + timedelta(days=900), categorie_d_vue=True)
    assert mobilite.dossier_partenaire('chauffeur', c.pk)['autres'][cle] is True


def test_the_labels_of_the_settings_have_their_accents():
    assert ParametreModel.objects.get(cle='transfert_part_chauffeur').libelle == 'Part du chauffeur partenaire, Grand Lomé'
    assert ParametreModel.objects.get(cle='visite_technique_tolerance_jours').valeur == 7


def test_the_minibus_capacity_follows_the_published_vehicles():
    """Decision of 1 December 2026: the smallest number of seats of the published minibuses, never under the
    referential (7)."""
    from apps.transferts import tarifs

    assert tarifs.vehicle('minibus')['passagers'] == 7
    v = _vehicule()
    CategorieVehiculeModel.objects.filter(pk=v.pk).update(gamme='minibus', places=15)
    assert tarifs.vehicle('minibus')['passagers'] == 15
    w = _vehicule()
    CategorieVehiculeModel.objects.filter(pk=w.pk).update(gamme='minibus', places=12)
    assert tarifs.vehicle('minibus')['passagers'] == 12
    CategorieVehiculeModel.objects.filter(pk=w.pk).update(actif=False)
    assert tarifs.vehicle('minibus')['passagers'] == 15
    assert tarifs.capacite_suffisante('minibus', 14, 2) is None


def test_the_agent_sees_the_documents_ending_within_30_days(admin):
    v = _vehicule()
    _piece('vehicule', v.pk, 'assurance', AUJOURD_HUI + timedelta(days=10))
    _piece('vehicule', v.pk, 'visite_technique', AUJOURD_HUI + timedelta(days=90))
    echeances = admin.get(f'{M}a-traiter/').data['echeances']
    assert [(e['piece'], e['jours'], e['telephone']) for e in echeances] == [
        ("Attestation d'assurance", 10, '+22890112233')]
