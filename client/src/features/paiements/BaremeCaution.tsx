"use client";

import { useFormat } from "@/lib/format";
import { useConfigPaiement } from "./paiement";

const TEXTES = {
  fr: {
    chargement: "Chargement du barème…",
    intro: "Valeurs en vigueur, lues en direct dans le référentiel de KWA-BA. Le montant applicable à une réservation est figé au paiement : un changement ultérieur du barème ne le modifie pas.",
    ligne: "Élément", valeur: "Valeur",
    taux: "Taux recommandé du dépôt de garantie", tauxMax: "Taux maximal (prix des nuits seul, hors frais de service et de ménage)",
    arrondi: "Arrondi (à l'unité inférieure)", plancher: "En dessous, aucun dépôt", plafond: "Plafond absolu du dépôt",
    restitution: "Restitution du dépôt sans retenue", declaration: "Déclaration d'un dommage par l'hôte",
    reponse: "Réponse du client", contestation: "Contestation de l'avis de retenue",
    garantie: "Garantie Kwa-Ba renforcée : prise en charge commerciale des dommages mineurs",
    heures: (n: number) => `${n} heures après le départ`, delai: (n: number) => `${n} heures`, jours: (n: number) => `${n} jours`,
    fois: (n: number) => `jusqu'à ${n} fois le forfait`,
    formules: (b: boolean, c: boolean) => `Formules proposées aux hôtes particuliers : sans caution${b ? ", Garantie Kwa-Ba renforcée" : ""}${c ? ", dépôt de garantie" : ""}. Les hôtels et résidences ne demandent aucune caution par la Plateforme.`,
  },
  en: {
    chargement: "Loading the scale…",
    intro: "Values in force, read live from KWA-BA's referential. The amount applicable to a booking is frozen at payment: a later change of the scale does not alter it.",
    ligne: "Item", valeur: "Value",
    taux: "Recommended rate of the security deposit", tauxMax: "Maximum rate (price of the nights only, excluding service and cleaning fees)",
    arrondi: "Rounding (down)", plancher: "Below this, no deposit", plafond: "Absolute cap of the deposit",
    restitution: "Return of the deposit without deduction", declaration: "Damage declared by the host",
    reponse: "Customer's reply", contestation: "Contestation of the deduction notice",
    garantie: "Enhanced Kwa-Ba Guarantee: commercial handling of minor damage",
    heures: (n: number) => `${n} hours after departure`, delai: (n: number) => `${n} hours`, jours: (n: number) => `${n} days`,
    fois: (n: number) => `up to ${n} times the fee`,
    formules: (b: boolean, c: boolean) => `Options offered to private hosts: no deposit${b ? ", Enhanced Kwa-Ba Guarantee" : ""}${c ? ", security deposit" : ""}. Hotels and residences do not ask for any deposit through the Platform.`,
  },
};

/** The scale of the stays' deposit (terms of sale 13.5 to 13.7, D-CGV-3): published and readable before the payment,
 * read from the finance referential (never written in the code). */
export default function BaremeCaution({ langue }: { langue: "fr" | "en" }) {
  const t = TEXTES[langue];
  const { formatPrice } = useFormat();
  const { data } = useConfigPaiement();
  const r = data?.deposit;
  if (!r) return <p>{t.chargement}</p>;
  const lignes: [string, string][] = [
    [t.taux, `${r.rate_proposed} %`],
    [t.tauxMax, `${r.rate_max} %`],
    [t.arrondi, formatPrice(r.rounding)],
    [t.plancher, formatPrice(r.minimum)],
    [t.plafond, formatPrice(r.ceiling)],
    [t.restitution, t.heures(r.restitution_hours ?? 72)],
    [t.declaration, t.delai(r.host_claim_hours ?? 48)],
    [t.reponse, t.delai(r.customer_reply_hours ?? 48)],
    [t.contestation, t.jours(r.contest_days ?? 7)],
    [t.garantie, t.fois(r.guarantee_multiple)],
  ];
  return (
    <>
      <p>{t.intro}</p>
      <table>
        <thead><tr><th>{t.ligne}</th><th>{t.valeur}</th></tr></thead>
        <tbody>{lignes.map(([libelle, valeur]) => <tr key={libelle}><td>{libelle}</td><td>{valeur}</td></tr>)}</tbody>
      </table>
      <p>{t.formules(r.guarantee_open, r.escrow_open)}</p>
    </>
  );
}
