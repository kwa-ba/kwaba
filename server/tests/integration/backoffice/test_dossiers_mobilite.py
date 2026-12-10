"""Records of the mobility partners (harmonisation of 26 November 2026, lot 2): the documents of the drivers, vehicles
and owners with their automatic checks (T-H21), the team's decision that deletes the file, the consultation log
(T-H22), the missing fields of the records (T-H4/5/6, T-H18 to T-H20), the availability calendar and the check-in /
check-out report of a rental (T-H5)."""
import io
from datetime import date, timedelta

import pytest
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from apps.locations import services as locations_services
from apps.locations.models import (
    CategorieVehiculeModel, LieuRemiseModel, LocationModel, PartenaireLocationModel, PhotoEtatDesLieuxModel,
    PhotoVehiculeModel,
)
from apps.mobilite import api as mobilite
from apps.mobilite.models import DocumentPartenaireModel
from apps.transferts.models import ChauffeurModel
from shared.activity.models import ActivityEntryModel

M = '/api/v1/admin/mobilite/'
L = '/api/v1/admin/location/'
T = '/api/v1/admin/transferts/'
AUJOURD_HUI = date.today()


@pytest.fixture(autouse=True)
def stockage(tmp_path, monkeypatch):
    fs = FileSystemStorage(location=tmp_path)
    monkeypatch.setattr(DocumentPartenaireModel._meta.get_field('fichier'), 'storage', fs)
    monkeypatch.setattr(DocumentPartenaireModel._meta.get_field('fichier_verso'), 'storage', fs)
    monkeypatch.setattr(PhotoVehiculeModel._meta.get_field('image'), 'storage', fs)
    monkeypatch.setattr(PhotoEtatDesLieuxModel._meta.get_field('image'), 'storage', fs)
    return fs


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin'))


@pytest.fixture
def lieu():
    return LieuRemiseModel.objects.create(nom='Aéroport de Lomé', ville='Lomé', fuseau='Africa/Lome')


def _png(nom='piece.png'):
    tampon = io.BytesIO()
    Image.new('RGB', (600, 400), (30, 90, 160)).save(tampon, format='PNG')
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type='image/png')


def _chauffeur(**champs):
    c = ChauffeurModel.objects.create(**{
        'prenom': 'Komi', 'nom': 'Ablodé', 'telephone': '+228 90 11 22 33', 'categorie': 'berline',
        'vehicule': 'Toyota Corolla', 'immatriculation': 'TG-1', 'pays_versement': 'TG', 'operateur_versement': 'togocel',
        'numero_versement': '90112233', 'photo_validee': True, 'date_naissance': date(1990, 5, 1), **champs})
    c.aeroports.add('LFW')
    return c


def _proprietaire(lieu, **champs):
    p = PartenaireLocationModel.objects.create(**{
        'nom': 'Lomé Auto', 'contact': 'Yao', 'telephone': '+22890112233', 'pays_versement': 'TG',
        'operateur_versement': 'togocel', 'numero_versement': '90112233', **champs})
    p.lieux.add(lieu)
    return p


def _deposer(admin, objet, objet_id, **champs):
    corps = {'fichier': _png(), **champs}
    if 'meta' in corps and isinstance(corps['meta'], dict):
        import json
        corps['meta'] = json.dumps(corps['meta'])
    return admin.post(f'{M}dossiers/{objet}/{objet_id}/', corps, format='multipart')


def _valider_tout(admin, objet, objet_id):
    for d in DocumentPartenaireModel.objects.filter(objet_type=objet, objet_id=objet_id, actif=True, statut='soumis'):
        assert admin.post(f'{M}documents/{d.id}/decision/', {'decision': 'verifie'}, format='json').status_code == 200


def test_les_controles_automatiques_du_permis(admin):
    """T-H4 / T-H21: licence 3 years old at least, valid, with its categories; one licence per driver."""
    c = _chauffeur()
    base = {'type': 'permis', 'numero': 'TG-P-123', 'valide_jusqu_au': f'{AUJOURD_HUI + timedelta(days=400)}',
            'meta': {'categories': ['b']}}

    r = _deposer(admin, 'chauffeur', c.pk, **base, delivre_le=f'{AUJOURD_HUI - timedelta(days=365 * 2)}')
    assert r.status_code == 400 and '3 ans' in r.data['delivre_le']
    # F-16: only the date the licence was obtained is required (categories, number and validity are optional)
    r = _deposer(admin, 'chauffeur', c.pk, **{**base, 'meta': {}}, delivre_le='2015-01-10')
    assert r.status_code == 201
    r = _deposer(admin, 'chauffeur', c.pk, **{**base, 'valide_jusqu_au': f'{AUJOURD_HUI - timedelta(days=1)}'},
                 delivre_le='2015-01-10')
    assert r.status_code == 400 and 'expiré' in r.data['valide_jusqu_au']

    r = _deposer(admin, 'chauffeur', c.pk, **base, delivre_le='2015-01-10')
    assert r.status_code == 201
    permis = next(p for p in r.data['pieces'] if p['type'] == 'permis')
    assert permis['etat'] == 'soumis' and permis['document']['meta']['categories'] == ['B']
    # The same licence for another driver is refused
    autre = _chauffeur(immatriculation='TG-2')
    r = _deposer(admin, 'chauffeur', autre.pk, **{**base, 'numero': 'tg p 123'}, delivre_le='2015-01-10')
    assert r.status_code == 400 and 'autre partenaire' in r.data['numero']
    # A piece that does not concern a driver
    assert _deposer(admin, 'chauffeur', c.pk, type='carte_grise', numero='X').status_code == 400


def test_le_casier_judiciaire_date_de_moins_de_trois_mois(admin):
    c = _chauffeur()
    assert _deposer(admin, 'chauffeur', c.pk, type='casier',
                    delivre_le=f'{AUJOURD_HUI - timedelta(days=120)}').status_code == 400
    assert _deposer(admin, 'chauffeur', c.pk, type='casier',
                    delivre_le=f'{AUJOURD_HUI - timedelta(days=20)}').status_code == 201


def test_la_verification_supprime_le_fichier_et_garde_le_resultat(admin, stockage):
    """Decision of 28 November 2026: as for the hosts, the file goes once checked; the viewing is logged."""
    c = _chauffeur()
    _deposer(admin, 'chauffeur', c.pk, type='identite', numero='CNI-1',
             valide_jusqu_au=f'{AUJOURD_HUI + timedelta(days=900)}')
    doc = DocumentPartenaireModel.objects.get(objet_type='chauffeur', objet_id=c.pk)
    nom = doc.fichier.name

    r = admin.get(f'{M}documents/{doc.id}/fichier/')
    assert r.status_code == 200 and r['Cache-Control'] == 'no-store'
    assert ActivityEntryModel.objects.filter(action='document_partenaire_consulte').count() == 1
    r = admin.post(f'{M}documents/{doc.id}/decision/', {'decision': 'refuse', 'motif': 'flou'}, format='json')
    assert r.status_code == 400 and 'motif' in r.data

    r = admin.post(f'{M}documents/{doc.id}/decision/', {'decision': 'verifie'}, format='json')

    assert r.status_code == 200
    doc.refresh_from_db()
    assert doc.statut == 'verifie' and not doc.fichier and not stockage.exists(nom)
    assert (doc.numero, doc.valide_jusqu_au) == ('CNI-1', AUJOURD_HUI + timedelta(days=900))
    assert admin.get(f'{M}documents/{doc.id}/fichier/').status_code == 404
    assert admin.post(f'{M}documents/{doc.id}/decision/', {'decision': 'verifie'}, format='json').status_code == 400


def _pdf(nom='verso.pdf'):
    return SimpleUploadedFile(nom, b'%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n', content_type='application/pdf')


def test_la_piece_d_identite_recto_verso_en_photo_ou_pdf(admin, stockage):
    """The identity card has two sides: the back is sent with the front (PDF or image), read apart, and both files go
    once the team decides."""
    c = _chauffeur()
    validite = f'{AUJOURD_HUI + timedelta(days=900)}'
    # A back alone is refused, and the back follows the same formats as the front
    r = admin.post(f'{M}dossiers/chauffeur/{c.pk}/', {'type': 'identite', 'valide_jusqu_au': validite,
                                                       'fichier_verso': _pdf()}, format='multipart')
    assert r.status_code == 400 and 'recto' in r.data['fichier']
    faux = SimpleUploadedFile('verso.txt', b'pas une image', content_type='text/plain')
    r = _deposer(admin, 'chauffeur', c.pk, type='identite', valide_jusqu_au=validite, fichier_verso=faux)
    assert r.status_code == 400 and 'fichier_verso' in r.data

    r = _deposer(admin, 'chauffeur', c.pk, type='identite', valide_jusqu_au=validite, fichier=_pdf('recto.pdf'),
                 fichier_verso=_png('verso.png'))

    assert r.status_code == 201
    identite = next(p for p in r.data['pieces'] if p['type'] == 'identite')['document']
    assert identite['fichier'] and identite['fichier_verso']
    doc = DocumentPartenaireModel.objects.get(objet_type='chauffeur', objet_id=c.pk, actif=True)
    assert (doc.type_contenu, doc.type_contenu_verso) == ('application/pdf', 'image/jpeg')
    recto = admin.get(f'{M}documents/{doc.id}/fichier/')
    verso = admin.get(f'{M}documents/{doc.id}/fichier/', {'face': 'verso'})
    assert recto['Content-Type'] == 'application/pdf' and verso['Content-Type'] == 'image/jpeg'
    assert 'identite-verso.jpg' in verso['Content-Disposition']
    assert ActivityEntryModel.objects.filter(action='document_partenaire_consulte').count() == 2

    noms = (doc.fichier.name, doc.fichier_verso.name)
    assert admin.post(f'{M}documents/{doc.id}/decision/', {'decision': 'verifie'}, format='json').status_code == 200
    doc.refresh_from_db()
    assert not doc.fichier and not doc.fichier_verso and not any(stockage.exists(n) for n in noms)
    assert admin.get(f'{M}documents/{doc.id}/fichier/', {'face': 'verso'}).status_code == 404


def test_un_dossier_chauffeur_complet(admin):
    """T-H4 / T-H18: identity, licence, criminal record, training checked, a validated photo and 18 years old."""
    c = _chauffeur(date_naissance=AUJOURD_HUI - timedelta(days=365 * 17))
    dossier = admin.get(f'{M}dossiers/chauffeur/{c.pk}/').data
    assert not dossier['complet'] and len(dossier['pieces']) == 4 and '18 ans au moins' in dossier['manquants']

    _deposer(admin, 'chauffeur', c.pk, type='identite', valide_jusqu_au=f'{AUJOURD_HUI + timedelta(days=900)}')
    _deposer(admin, 'chauffeur', c.pk, type='permis', numero='P-9', delivre_le='2012-03-01',
             valide_jusqu_au=f'{AUJOURD_HUI + timedelta(days=900)}', meta={'categories': ['B', 'D']})
    _deposer(admin, 'chauffeur', c.pk, type='casier', delivre_le=f'{AUJOURD_HUI - timedelta(days=5)}')
    _deposer(admin, 'chauffeur', c.pk, type='formation', delivre_le=f'{AUJOURD_HUI - timedelta(days=2)}')
    _valider_tout(admin, 'chauffeur', c.pk)
    assert admin.get(f'{M}dossiers/chauffeur/{c.pk}/').data['manquants'] == ['18 ans au moins']

    # The date of birth is checked on the driver form too
    r = admin.patch(f'{T}chauffeurs/{c.pk}/', {'date_naissance': f'{AUJOURD_HUI - timedelta(days=365 * 10)}'},
                    format='json')
    assert r.status_code == 400
    r = admin.patch(f'{T}chauffeurs/{c.pk}/', {'date_naissance': '1992-04-02', 'langues': ['FR', 'ee', 'fr'],
                                               'types_missions': ['avec_chauffeur', 'transfert'],
                                               'contact_urgence_nom': 'Ama', 'contact_urgence_telephone': '+22890000000',
                                               'titulaire_mobile_money': 'Komi Ablodé', 'consentement': True},
                    format='json')
    assert r.status_code == 200, r.data
    assert r.data['langues'] == ['fr', 'ee'] and r.data['types_missions'] == ['transfert', 'avec_chauffeur']
    assert r.data['consentement_donnees_version'] == mobilite.CONSENTEMENT_VERSION
    assert r.data['dossier'] == {'complet': True, 'manquants': []}
    assert admin.patch(f'{T}chauffeurs/{c.pk}/', {'types_missions': ['livraison']}, format='json').status_code == 400


def test_un_dossier_vehicule_suit_ses_papiers_et_ses_huit_photos(admin, lieu):
    """T-H5 / T-H20: registration card, insurance, roadworthiness test and the 8 photos by angle; the checked
    insurance gives the vehicle its validity date (the catalogue reads it)."""
    v = CategorieVehiculeModel.objects.create(nom='Toyota Corolla', gamme='berline', places=5, bagages=2,
                                              boite='manuelle', proprietaire=_proprietaire(lieu))
    fin = AUJOURD_HUI + timedelta(days=200)
    _deposer(admin, 'vehicule', v.pk, type='carte_grise', numero='CG-1', meta={'titulaire': 'Yao  Mensah'})
    _deposer(admin, 'vehicule', v.pk, type='assurance', valide_jusqu_au=f'{fin}',
             meta={'pays': ['tg', 'bj'], 'type': 'tous risques'})
    _deposer(admin, 'vehicule', v.pk, type='visite_technique', valide_jusqu_au=f'{fin}')
    assert _deposer(admin, 'vehicule', v.pk, type='carte_grise', numero='CG-2', meta={}).status_code == 400
    _valider_tout(admin, 'vehicule', v.pk)
    v.refresh_from_db()
    assert v.assurance_fin == fin and v.visite_technique_fin == fin
    assurance = DocumentPartenaireModel.objects.get(objet_id=v.pk, type='assurance', actif=True)
    assert assurance.meta['pays'] == ['BJ', 'TG']

    angles = [a for a, _ in PhotoVehiculeModel.ANGLES]
    for angle in angles[:7]:
        assert admin.post(f'{L}categories/{v.pk}/photos/', {'image': _png(), 'angle': angle},
                          format='multipart').status_code == 201
    assert not admin.get(f'{L}categories/{v.pk}/').data['dossier']['complet']
    admin.post(f'{L}categories/{v.pk}/photos/', {'image': _png(), 'angle': angles[7]}, format='multipart')
    # A new photo of an angle replaces the previous one
    r = admin.post(f'{L}categories/{v.pk}/photos/', {'image': _png(), 'angle': 'avant'}, format='multipart')
    assert len(r.data) == 8 and sorted(p['angle'] for p in r.data) == sorted(angles)
    # F-11: the minimum to go online also has the plate, the price, the excess and the undertakings on the insurance
    manquants = admin.get(f'{L}categories/{v.pk}/').data['dossier']['manquants']
    assert 'Immatriculation' in manquants and 'Franchise à la charge du conducteur (sans chauffeur)' in manquants
    assert admin.patch(f'{L}categories/{v.pk}/', {'immatriculation': 'TG-1234-AB', 'prix_jour': 30000, 'franchise': 0,
                                                  'assurance_autre_conducteur': True,
                                                  'assurance_chauffeur_passagers': True},
                       format='json').status_code == 200
    assert admin.get(f'{L}categories/{v.pk}/').data['dossier'] == {'complet': True, 'manquants': []}

    r = admin.patch(f'{L}categories/{v.pk}/', {'numero_chassis': 'jt 123', 'equipements_securite': ['airbags', 'trousse'],
                                              'kilometrage': 84000, 'couleur': 'Grise', 'fumeur': False},
                    format='json')
    assert r.status_code == 200 and r.data['numero_chassis'] == 'JT123'
    autre = CategorieVehiculeModel.objects.create(nom='Autre', gamme='suv', places=5, bagages=2, boite='manuelle')
    assert admin.patch(f'{L}categories/{autre.pk}/', {'numero_chassis': 'JT123'}, format='json').status_code == 400
    assert admin.patch(f'{L}categories/{autre.pk}/', {'equipements_securite': ['jacuzzi']},
                       format='json').status_code == 400


def test_un_proprietaire_entreprise(admin, lieu):
    """T-H6 / T-H19: a company gives its RCCM, NIF and representative, and its trade register document."""
    p = _proprietaire(lieu)
    r = admin.patch(f'{L}loueurs/{p.pk}/', {'type_partenaire': 'entreprise'}, format='json')
    assert r.status_code == 400 and set(r.data) == {'rccm', 'nif', 'representant'}
    r = admin.patch(f'{L}loueurs/{p.pk}/', {'type_partenaire': 'entreprise', 'rccm': 'TG-LOM-01', 'nif': '1000',
                                            'representant': 'Yao Mensah', 'consentement': True}, format='json')
    assert r.status_code == 200 and r.data['consentement_donnees_le']
    dossier = admin.get(f'{M}dossiers/proprietaire/{p.pk}/').data
    assert [x['type'] for x in dossier['pieces']] == ['identite', 'rccm']
    assert admin.get(f'{M}dossiers/proprietaire/999999/').status_code == 404
    assert admin.get(f'{M}dossiers/inconnu/{p.pk}/').status_code == 404


def test_la_file_des_pieces_a_controler(admin):
    c = _chauffeur()
    _deposer(admin, 'chauffeur', c.pk, type='formation', delivre_le=f'{AUJOURD_HUI}')
    file = admin.get(f'{M}documents/a-controler/').data
    assert [(d['objet_type'], d['objet_id'], d['type']) for d in file] == [('chauffeur', c.pk, 'formation')]


def test_le_calendrier_du_vehicule_bloque_la_reservation(admin, lieu, make_user):
    """T-H5: days kept by the owner, or held by another rental of the same vehicle, cannot be booked."""
    v = CategorieVehiculeModel.objects.create(nom='Toyota Corolla', gamme='berline', places=5, bagages=2,
                                              boite='manuelle', proprietaire=_proprietaire(lieu), prix_jour=30000,
                                              actif=True)
    debut = timezone.now() + timedelta(days=10)
    fin = debut + timedelta(days=2)
    assert locations_services.disponible(v, debut, fin)

    r = admin.post(f'{L}categories/{v.pk}/indisponibilites/',
                   {'debut': f'{timezone.localtime(debut).date()}', 'fin': f'{timezone.localtime(debut).date()}',
                    'motif': 'Usage personnel'}, format='json')
    assert r.status_code == 201
    assert not locations_services.disponible(v, debut, fin)
    assert len(admin.get(f'{L}categories/{v.pk}/indisponibilites/').data) == 1
    assert admin.delete(f'{L}categories/{v.pk}/indisponibilites/{r.data["id"]}/').status_code == 204
    assert locations_services.disponible(v, debut, fin)

    LocationModel.objects.create(
        voyageur_id=make_user().pk, categorie=v, formule='sans_chauffeur', lieu_prise=lieu, lieu_retour=lieu,
        debut=debut + timedelta(days=1), fin=fin + timedelta(days=1), passagers=1, telephone='+22890000000',
        precisions='-', jours=2, prix_jour=30000, frais_lieux=0, prix=60000, commission=9000, statut='confirmee')
    assert not locations_services.disponible(v, debut, fin)
    assert locations_services.disponible(v, fin + timedelta(days=3), fin + timedelta(days=4))


def test_l_etat_des_lieux_de_depart_et_de_retour(admin, lieu, make_user):
    """Record C1: mileage, fuel in eighths, time-stamped photos; the return comes after the departure (with a driver:
    two photos at least; without a driver, see test_location_sans_chauffeur)."""
    v = CategorieVehiculeModel.objects.create(nom='Toyota Corolla', gamme='berline', places=5, bagages=2,
                                              boite='manuelle', proprietaire=_proprietaire(lieu))
    loc = LocationModel.objects.create(
        voyageur_id=make_user().pk, categorie=v, formule='avec_chauffeur', lieu_prise=lieu, lieu_retour=lieu,
        debut=timezone.now(), fin=timezone.now() + timedelta(days=2), passagers=1, telephone='+22890000000',
        precisions='-', jours=2, prix_jour=30000, frais_lieux=0, prix=60000, commission=9000, statut='partenaire_assigne')
    url = f'{L}locations/{loc.pk}/etats-des-lieux/'

    retour = {'moment': 'retour', 'kilometrage': 84100, 'carburant_huitiemes': 6, 'photos': [_png(), _png()]}
    assert admin.post(url, retour, format='multipart').status_code == 400  # departure first
    depart = {'moment': 'depart', 'kilometrage': 84000, 'carburant_huitiemes': 8, 'photos': [_png()]}
    assert admin.post(url, depart, format='multipart').status_code == 400  # two photos at least
    r = admin.post(url, {**depart, 'photos': [_png(), _png()]}, format='multipart')
    assert r.status_code == 201 and len(r.data['photos']) == 2 and r.data['carburant_huitiemes'] == 8
    assert admin.post(url, {**retour, 'kilometrage': 83000, 'photos': [_png(), _png()]},
                      format='multipart').status_code == 400
    assert admin.post(url, {**retour, 'carburant_huitiemes': 9, 'photos': [_png(), _png()]},
                      format='multipart').status_code == 400
    assert admin.post(url, {**retour, 'photos': [_png(), _png()]}, format='multipart').status_code == 201
    assert [e['moment'] for e in admin.get(url).data] == ['depart', 'retour']
