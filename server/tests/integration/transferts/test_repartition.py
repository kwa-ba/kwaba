"""Split of a transfer price by role (harmonisation of 26 November 2026, lot 4): T-H14 (Kwa-Ba keeps 15 %, a partner
driver 3,000 F in Grand Lomé, the owner the rest; an owner who drives gets 85 % on two lines; abroad, the day rate,
the allowance and the nights) and T-H25 (the owner's price within ± 20 % of the Kwa-Ba fare)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.finance.models import ParametreModel
from apps.locations.models import CategorieVehiculeModel, PartenaireLocationModel
from apps.transferts import paiement, services, tarifs
from apps.transferts.models import (
    ChauffeurModel, PrixVehiculeTransfertModel, TransfertModel, VersementChauffeurModel,
    VersementProprietaireTransfertModel,
)

T = '/api/v1/admin/transferts/'


@pytest.fixture
def admin(make_user, client_for):
    return client_for(make_user(role='admin'))


@pytest.fixture
def proprietaire():
    return PartenaireLocationModel.objects.create(nom='Lomé Auto', contact='Yao', telephone='+22890112233',
                                                  pays_versement='TG', operateur_versement='togocel',
                                                  numero_versement='90112233')


def _vehicule(proprietaire, gamme='suv'):
    return CategorieVehiculeModel.objects.create(nom='Toyota RAV4', gamme=gamme, places=5, bagages=4, boite='manuelle',
                                                 proprietaire=proprietaire)


def _chauffeur(vehicule=None, aeroport='LFW', **champs):
    c = ChauffeurModel.objects.create(**{
        'prenom': 'Komi', 'nom': 'A', 'telephone': '+22890000000', 'categorie': vehicule.gamme if vehicule else 'suv',
        'vehicule': 'Toyota', 'immatriculation': 'TG-1', 'pays_versement': 'TG', 'operateur_versement': 'togocel',
        'numero_versement': '90112233', 'actif': True, 'photo_validee': True,
        'vehicule_id': vehicule.pk if vehicule else None, **champs})
    c.aeroports.add(aeroport)
    return c


def _transfert(make_user, prix=15000, categorie='suv', aeroport='LFW'):
    calcul = tarifs.calculer(prix)
    return TransfertModel.objects.create(
        voyageur_id=make_user().pk, aeroport_id=aeroport, arrivee=timezone.now() + timedelta(days=3), numero_vol='AF1',
        passagers=1, bagages=1, categorie=categorie, destination='Lomé', telephone='+22890000000', prix=prix,
        commission=calcul.commission, statut='confirme')


def test_un_chauffeur_partenaire_sur_le_vehicule_d_un_proprietaire(make_user, proprietaire):
    """Recipe B17/B18: 15,000 → Kwa-Ba 2,250, driver 3,000, owner 9,750, on two payout lines."""
    t = _transfert(make_user)
    services.assigner_chauffeur(t, _chauffeur(_vehicule(proprietaire)))

    t.refresh_from_db()
    assert (t.commission, t.part_chauffeur, t.part_proprietaire) == (2250, 3000, 9750)
    assert t.proprietaire_id == proprietaire.pk and t.montant_chauffeur == 3000
    assert VersementChauffeurModel.objects.get(transfert=t).montant == 3000
    assert VersementProprietaireTransfertModel.objects.get(transfert=t).montant == 9750
    lignes = paiement.PRODUIT_PAYE.a_verser()
    assert sorted((ligne['categorie'], ligne['montant']) for ligne in lignes) == [
        ('Chauffeur (transfert)', 3000), ('Propriétaire (transfert)', 9750)]


def test_un_proprietaire_qui_conduit_recoit_85_pour_cent_sur_deux_lignes(make_user, proprietaire):
    t = _transfert(make_user)
    services.assigner_chauffeur(t, _chauffeur(_vehicule(proprietaire)))
    t.refresh_from_db()
    assert t.part_chauffeur + t.part_proprietaire == 12750  # 85 % of 15,000: pay and income kept apart


def test_un_chauffeur_sans_fiche_vehicule_garde_ses_85_pour_cent(make_user):
    t = _transfert(make_user)
    services.assigner_chauffeur(t, _chauffeur())
    t.refresh_from_db()
    assert (t.commission, t.part_chauffeur, t.part_proprietaire) == (2250, 12750, 0)
    assert not VersementProprietaireTransfertModel.objects.exists()


def test_le_transfert_transfrontalier_paie_la_journee_la_prime_et_la_nuitee(make_user, proprietaire):
    """Decision 7 (R7, F-08): 6,500 a day for an Excellence driver, 2,000 allowance a day, and the board and lodging
    set at the booking (5,000 F here), paid in full to the driver, on top of the price of the ride."""
    t = _transfert(make_user, prix=40000 + 5000, aeroport='COO')
    TransfertModel.objects.filter(pk=t.pk).update(logement_repas=5000, logement_fixe=True)
    t.refresh_from_db()
    c = _chauffeur(_vehicule(proprietaire), aeroport='COO', excellence=True)

    services.assigner_chauffeur(t, c, jours=2, nuitees=1)

    t.refresh_from_db()
    assert t.part_chauffeur == (6500 + 2000) * 2 + 5000 == 22000
    # Kwa-Ba keeps 15 % of the ride only (6,000 F), never of the board and lodging
    assert (t.part_proprietaire, t.commission) == (34000 - 17000, 6000)
    # A fare too low for the driver's days is refused
    t2 = _transfert(make_user, prix=15000, aeroport='COO')
    with pytest.raises(services.TransfertErreur, match='part du chauffeur'):
        services.assigner_chauffeur(t2, c, jours=2, nuitees=1)


def test_le_prix_du_proprietaire_dans_la_fourchette(admin, proprietaire):
    """T-H25 recipe: fare Lomé Berline 10,000 → accepted from 8,000 to 12,000, 13,000 refused; a margin of 10 % applies
    without any deployment."""
    v = _vehicule(proprietaire, gamme='berline')
    url = f'{T}vehicules/{v.pk}/prix/'
    lfw = next(ligne for ligne in admin.get(url).data['lignes'] if ligne['aeroport'] == 'LFW')
    assert (lfw['bareme'], lfw['minimum'], lfw['maximum']) == (10000, 8000, 12000)

    assert admin.put(url, [{'aeroport': 'LFW', 'prix': 13000}], format='json').status_code == 400
    r = admin.put(url, [{'aeroport': 'LFW', 'prix': 12000}], format='json')
    assert r.status_code == 200 and PrixVehiculeTransfertModel.objects.get().prix == 12000
    assert admin.put(url, [{'aeroport': 'LFW', 'prix': 8000}], format='json').status_code == 200

    ParametreModel.objects.filter(cle='transfert_marge_proprio').update(valeur=10)
    assert admin.put(url, [{'aeroport': 'LFW', 'prix': 11500}], format='json').status_code == 400
    assert admin.put(url, [{'aeroport': 'LFW', 'prix': ''}], format='json').status_code == 200
    assert not PrixVehiculeTransfertModel.objects.exists()


def test_l_attribution_guidee_par_le_prix_du_vehicule(admin, make_user, proprietaire):
    """The traveller pays the fare; the owner's part follows their price; a vehicle whose parts exceed the price paid
    cannot be assigned."""
    t = _transfert(make_user, prix=10000, categorie='berline')
    cher, raisonnable = _vehicule(proprietaire, 'berline'), _vehicule(proprietaire, 'berline')
    PrixVehiculeTransfertModel.objects.create(vehicule_id=cher.pk, aeroport_id='LFW', prix=12000)
    PrixVehiculeTransfertModel.objects.create(vehicule_id=raisonnable.pk, aeroport_id='LFW', prix=11000)
    c1, c2 = _chauffeur(cher, immatriculation='TG-A'), _chauffeur(raisonnable, immatriculation='TG-B')

    choix = admin.get(f'{T}transferts/{t.pk}/chauffeurs/').data
    assert [(x['id'], x['attribuable']) for x in choix] == [(c2.pk, True), (c1.pk, False)]
    assert choix[0]['part_kwaba'] == 10000 - 3000 - 6350  # 85 % of 11,000 = 9,350 for the partners
    r = admin.post(f'{T}transferts/{t.pk}/attribuer/', {'chauffeur': c1.pk}, format='json')
    assert r.status_code == 400 and 'dépasse' in r.data['detail']
    r = admin.post(f'{T}transferts/{t.pk}/attribuer/', {'chauffeur': c2.pk}, format='json')
    assert r.status_code == 200 and r.data['repartition']['proprietaire'] == 6350


def test_l_annulation_annule_aussi_la_part_du_proprietaire(make_user, proprietaire, monkeypatch):
    from apps.paiements import api as paiements

    monkeypatch.setattr(paiements, 'paiement_reussi', lambda *a: True)
    monkeypatch.setattr(paiements, 'rembourser_en_partie', lambda *a, **k: None)
    t = _transfert(make_user)
    services.assigner_chauffeur(t, _chauffeur(_vehicule(proprietaire)))
    services.annuler(TransfertModel.objects.get(pk=t.pk), par='plateforme')
    assert VersementProprietaireTransfertModel.objects.get(transfert=t).statut == 'annule'
