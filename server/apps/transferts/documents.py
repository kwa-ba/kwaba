"""Documents of an airport transfer: voucher, payment receipt and invoice lines (registered in documents)."""
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.documents.api import Document, Produit, date, fcfa, nom as _nom
from apps.paiements import api as paiements

from . import tarifs, trips
from .models import TransfertModel


def _ride_lines(t) -> list[tuple[str, str]]:
    """Where and when the ride starts."""
    start = timezone.localtime(t.arrivee, ZoneInfo(t.aeroport.fuseau))
    when = f"{date(start, 'l j F Y')} à {start:%H:%M} (heure locale)"
    if trips.is_event_return(t):
        return [('Lieu de départ', t.pickup_address), ('Départ prévu', when)]
    return [('Aéroport', f"{t.aeroport.nom} ({t.aeroport.code}), {t.aeroport.ville}"), ('Arrivée prévue', when),
            ('Vol', t.numero_vol)]


def _meeting(t) -> str:
    waiting = f"{trips.waiting_minutes(t)} minutes d'attente incluses."
    if trips.is_event_return(t):
        return f"Votre chauffeur vous attend sur le lieu de départ. {waiting}"
    return f"Votre chauffeur vous attend à la sortie avec une pancarte à votre nom. {waiting}"


def bon(t) -> bytes:
    is_return = trips.is_event_return(t)
    doc = Document('Bon de retour' if is_return else 'Bon de transfert', t.reference, sous_titre=f"émis le {date(timezone.now())}",
                   destinataire=[_nom(t.voyageur), t.voyageur.email])
    lignes = [
        *_ride_lines(t),
        ('Destination', t.destination), ('Véhicule', tarifs.nom(t.categorie)),
        ('Passagers', str(t.passagers)) if is_return else ('Passagers · bagages', f"{t.passagers} · {t.bagages}"),
        ('Téléphone' if is_return else 'Téléphone à l’arrivée', t.telephone),
    ]
    if t.chauffeur_id:
        c = t.chauffeur
        lignes += [('Chauffeur', f"{c.prenom} {c.nom} · {c.telephone}"), ('Véhicule du chauffeur', f"{c.vehicule} · {c.immatriculation}")]
    doc.bloc('Votre retour' if is_return else 'Votre transfert', lignes)
    doc.montants([(trips.payment_label(t) if is_return else f"Transfert aéroport{' (tarif de nuit)' if t.majoration_nuit else ''}", '1', fcfa(t.prix), fcfa(t.prix))],
                 [('Total payé', fcfa(t.prix))])
    doc.paragraphe(_meeting(t), 'petit')
    return doc.en_pdf()


def lignes_facture(t) -> list[dict]:
    return [{'libelle': trips.invoice_label(t), 'quantite': 1, 'prix_unitaire': t.prix}]


PRODUIT = Produit(
    type='transfert',
    charger=lambda pk: TransfertModel.objects.filter(pk=pk).first(),
    proprietaire_id=lambda t: t.voyageur_id,
    reference=lambda t: t.reference,
    paye=lambda t: paiements.paiement_reussi('transfert', t.pk),
    rembourse=lambda t: paiements.total_rembourse('transfert', t.pk),
    recu=lambda t: paiements.recu_pdf('transfert', t.pk),
    bon=bon,
    facture=lambda t: {'client_nom': _nom(t.voyageur), 'client_email': t.voyageur.email, 'lignes': lignes_facture(t)},
)
