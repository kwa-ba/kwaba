"""Products paid online (stays, transfers, rentals, donations, tickets): each module registers its product at start-up
(AppConfig.ready), so that paiements never imports them.
"""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Relance:
    """Payment reminders of a product: objects waiting for a payment, and how the emails describe them."""
    requete: Callable[[], object]       # queryset of the objects (with their traveller)
    champ_statut: str
    en_attente: str
    annule: str
    champ_annule_par: str
    decrire: Callable[[object], dict]   # {'voyageur', 'quoi', 'montant', 'url'}


@dataclass(frozen=True)
class DuePayout:
    """A payout the team is about to make by itself (ADR-086), as its product sees it."""
    line: object             # its payout row, locked
    account: object | None   # PayoutAccount of the beneficiary; None: not given yet
    blocked: str = ''        # why the product does not want it paid now, in French


@dataclass(frozen=True)
class ProduitPaye:
    type: str                                                # reservation, transfert, location, don or billet
    # object id -> {'payeur': user, 'reference', 'libelle', 'moyen'} (receipts, refunds, emails); None if unknown
    decrire: Callable[[object], dict | None] = None
    paiement_recu: Callable[[object], None] | None = None    # in the payment's transaction, once it succeeded
    passe: Callable[[], dict] | None = None                  # the product's part of the worker's pass
    versements: Callable[[str], list] | None = None          # payout id -> its ongoing payout lines (webhook)
    relance: Relance | None = None
    # Finances (back-office): object ids -> Kwa-Ba's revenue on each (fees and commissions)
    revenu: Callable[[list], dict] | None = None
    # Finances: partner payouts sent in [debut, fin) or still due, as rows {categorie, beneficiaire, objet, montant,
    # commission, statut, date_prevue, envoye_le} (statut: planifie, en_cours, envoye, echoue)
    versements_periode: Callable[[object, object], list[dict]] | None = None
    # Ledger of the finance module (grand_livre.py): object id -> its offer (COURTE_DUREE, HOTEL…). None: the product
    # does not write its money in the ledger yet
    offre: Callable[[object], str] | None = None
    # Payouts page (GL-11): its partner payouts still to send (or of the state given), as rows {id, categorie,
    # beneficiaire, objet, montant, retenue, commission, statut, date_prevue, envoye_le, tentatives, derniere_erreur}
    a_verser: Callable[[str | None], list[dict]] | None = None
    # A failed payout of the product planned again (paiements.api.remettre_en_route on its row)
    relancer: Callable[[str], None] | None = None
    # A payout of the product to make by hand, its row locked (ADR-086); None if it does not exist
    payable: Callable[[object], DuePayout | None] | None = None
    # False: bought without an account (tickets), so that no page can ask the payer for their Mobile Money account
    payer_has_account: bool = True


PRODUITS: dict[str, ProduitPaye] = {}


def enregistrer(produit: ProduitPaye) -> None:
    PRODUITS[produit.type] = produit
