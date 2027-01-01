"""Documents of a stay: voucher, payment receipt and invoice lines (registered in documents at start-up)."""
from django.utils import timezone

from apps.documents.api import Document, Produit, date, fcfa, nom as _nom
from apps.hebergements import api as hebergements
from apps.paiements import api as paiements
from apps.users import api as users

from .models import ReservationModel


def _heure(t) -> str:
    return t.strftime('%H h %M').replace(' 00', '') if t else ''


def _annonce(r) -> dict:
    return hebergements.fiche(r.hebergement_id, archivees=True)


def _petit_dejeuner(r) -> str:
    if r.petit_dejeuner == 'inclus':
        return 'inclus'
    if r.petit_dejeuner == 'option':
        return f"en option, {fcfa(r.petit_dejeuner_prix)} par personne et par jour" if r.petit_dejeuner_prix else 'en option'
    return ''


def bon(r) -> bytes:
    h = _annonce(r)
    hote = users.compte(h['host_id'])
    doc = Document('Bon de réservation', r.reference, sous_titre=f"émis le {date(timezone.now())}",
                   destinataire=[_nom(r.guest), r.guest.email])
    doc.bloc('Votre séjour', [
        ('Logement', h['name']), ('Adresse', ', '.join(x for x in (h['location'], h['city']) if x)),
        # Hours and breakfast as accepted at booking (frozen on the booking), whatever the listing says now
        ('Arrivée', f"{date(r.check_in, 'l j F Y')}" + (f", à partir de {_heure(r.arrivee_a_partir)}" if r.arrivee_a_partir else '')),
        ('Départ', f"{date(r.check_out, 'l j F Y')}" + (f", avant {_heure(r.depart_avant)}" if r.depart_avant else '')),
        *([('Petit-déjeuner', _petit_dejeuner(r))] if _petit_dejeuner(r) else []),
        *([('Point de repère', h['point_repere'])] if h.get('point_repere') else []),
        ('Durée', f"{r.nights} nuit(s)"), ('Voyageurs', str(r.guests_count)),
        ('Hôte', _nom(hote) + ', contact par la messagerie Kwa-Ba'),
        *([('Payé par', _nom(payeur))] if (payeur := paiements.paye_par_un_tiers('reservation', r.pk)) else []),
    ])
    lignes = []
    if r.prix_nuits is not None:
        lignes.append((f"Hébergement, {r.nights} nuit(s)", str(r.nights), fcfa(r.prix_nuits // max(r.nights, 1)), fcfa(r.prix_nuits)))
        if r.frais_menage:
            lignes.append(('Frais de ménage', '1', fcfa(r.frais_menage), fcfa(r.frais_menage)))
        lignes.append(('Frais de service Kwa-Ba', '1', fcfa(r.frais_service or 0), fcfa(r.frais_service or 0)))
        if r.guarantee_fee:
            lignes.append((f"Garantie Kwa-Ba renforcée (dommages jusqu'à {fcfa(r.guarantee_cover)})", '1',
                           fcfa(r.guarantee_fee), fcfa(r.guarantee_fee)))
        if r.deposit_amount:
            lignes.append(('Caution, rendue après le séjour', '1', fcfa(r.deposit_amount), fcfa(r.deposit_amount)))
    else:
        lignes.append(('Séjour', '1', fcfa(r.total_price), fcfa(r.total_price)))
    doc.montants(lignes, [('Total payé', fcfa(r.total_price))])
    if r.direct_deposit_amount:
        doc.bloc('Caution', [
            ("À remettre à l'hôte", f"{fcfa(r.direct_deposit_amount)} à l'arrivée, contre reçu (non compris dans le total payé)"),
            ('Restitution', "par l'hôte au départ, au plus tard sous "
                            f"{paiements.direct_deposit_return_hours()} heures"),
        ])
    doc.bloc('Annulation', [('Conditions', paiements.texte_politique(r))])
    doc.paragraphe("Présentez ce bon (sur votre téléphone ou imprimé) à votre arrivée.", 'petit')
    return doc.en_pdf()


def lignes_facture(r) -> list[dict]:
    """Invoice lines of a paid stay (amounts including tax in FCFA)."""
    h = _annonce(r)
    if r.prix_nuits is None:
        return [{'libelle': f"Séjour « {h['name']} » du {date(r.check_in)} au {date(r.check_out)}",
                 'quantite': 1, 'prix_unitaire': int(r.total_price)}]
    lignes = [{'libelle': f"Hébergement « {h['name']} », {h['city']}, du {date(r.check_in)} au {date(r.check_out)}",
               'quantite': r.nights, 'prix_unitaire': r.prix_nuits // max(r.nights, 1)}]
    reste = r.prix_nuits - lignes[0]['quantite'] * lignes[0]['prix_unitaire']
    if reste:
        lignes.append({'libelle': 'Arrondi', 'quantite': 1, 'prix_unitaire': reste})
    if r.frais_menage:
        lignes.append({'libelle': 'Frais de ménage', 'quantite': 1, 'prix_unitaire': r.frais_menage})
    lignes.append({'libelle': 'Frais de service Kwa-Ba', 'quantite': 1, 'prix_unitaire': r.frais_service or 0})
    if r.guarantee_fee:
        # The escrowed deposit is not sold: it stays the traveller's money, out of the invoice
        lignes.append({'libelle': 'Garantie Kwa-Ba renforcée', 'quantite': 1, 'prix_unitaire': r.guarantee_fee})
    return lignes


PRODUIT = Produit(
    type='reservation',
    charger=lambda pk: ReservationModel.objects.filter(pk=pk).first(),
    proprietaire_id=lambda r: r.guest_id,
    reference=lambda r: r.reference,
    paye=lambda r: paiements.paiement_reussi('reservation', r.pk),
    rembourse=lambda r: paiements.total_rembourse('reservation', r.pk),
    recu=lambda r: paiements.recu_pdf('reservation', r.pk),
    bon=bon,
    facture=lambda r: {'client_nom': _nom(r.guest), 'client_email': r.guest.email, 'lignes': lignes_facture(r)},
)
