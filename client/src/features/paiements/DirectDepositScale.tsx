"use client";

import { useFormat } from "@/lib/format";
import { useConfigPaiement } from "./paiement";

const TEXTS = {
  fr: {
    loading: "Chargement du barème…",
    intro: "Valeurs en vigueur, lues dans les réglages de KWA-BA. Le montant applicable à une réservation est figé au paiement : un changement ultérieur du barème ne le modifie pas.",
    holder: "Le dépôt de garantie est remis directement à l'hôte, contre reçu, et restitué par l'hôte. KWA-BA ne l'encaisse pas et ne le détient pas.",
    item: "Élément", value: "Valeur",
    rate: "Taux recommandé du dépôt de garantie", rateMax: "Taux maximal (prix des nuits seul, hors frais de service et de ménage)",
    rounding: "Arrondi (à l'unité inférieure)", minimum: "En dessous, aucun dépôt",
    ceilingNights: "Plafond selon le prix des nuits", ceiling: "Plafond absolu du dépôt",
    inventory: "État des lieux d'entrée et de sortie", mandatory: "Obligatoire",
    return: "Restitution par l'hôte", claim: "Déclaration d'un dommage par l'hôte",
    reply: "Réponse du client", contest: "Contestation de l'avis de KWA-BA",
    returnValue: (n: number) => `au départ, au plus tard sous ${n} heures`,
    nights: (n: number) => (n > 1 ? `prix de ${n} nuits` : "prix d'une nuit"),
    hours: (n: number) => `${n} heures`, days: (n: number) => `${n} jours`, percent: (n: number) => `${n} %`,
  },
  en: {
    loading: "Loading the scale…",
    intro: "Values in force, read from KWA-BA's settings. The amount applicable to a booking is frozen at payment: a later change of the scale does not alter it.",
    holder: "The security deposit is handed directly to the host, against a receipt, and returned by the host. KWA-BA neither collects nor holds it.",
    item: "Item", value: "Value",
    rate: "Recommended rate of the security deposit", rateMax: "Maximum rate (price of the nights only, excluding service and cleaning fees)",
    rounding: "Rounding (down)", minimum: "Below this, no deposit",
    ceilingNights: "Cap based on the price of the nights", ceiling: "Absolute cap of the deposit",
    inventory: "Check-in and check-out condition report", mandatory: "Mandatory",
    return: "Return by the host", claim: "Damage declared by the host",
    reply: "Customer's reply", contest: "Contestation of KWA-BA's opinion",
    returnValue: (n: number) => `at departure, within ${n} hours at the latest`,
    nights: (n: number) => (n > 1 ? `price of ${n} nights` : "price of one night"),
    hours: (n: number) => `${n} hours`, days: (n: number) => `${n} days`, percent: (n: number) => `${n}%`,
  },
};

/** Scale of the deposit handed directly to the host (ADR-095), for the next terms of sale. The terms published before
 * keep `BaremeCaution`, which describes the deposit held by Kwa-Ba. */
export default function DirectDepositScale({ language }: { language: "fr" | "en" }) {
  const t = TEXTS[language];
  const { formatPrice } = useFormat();
  const scale = useConfigPaiement().data?.direct_deposit;
  if (!scale) return <p>{t.loading}</p>;
  const rows: [string, string][] = [
    [t.rate, t.percent(scale.rate_proposed)],
    [t.rateMax, t.percent(scale.rate_max)],
    [t.rounding, formatPrice(scale.rounding)],
    [t.minimum, formatPrice(scale.minimum)],
    ...(scale.ceiling_nights > 0 ? [[t.ceilingNights, t.nights(scale.ceiling_nights)] as [string, string]] : []),
    [t.ceiling, formatPrice(scale.ceiling)],
    [t.inventory, t.mandatory],
    [t.return, t.returnValue(scale.return_hours)],
    [t.claim, t.hours(scale.host_claim_hours)],
    [t.reply, t.hours(scale.customer_reply_hours)],
    [t.contest, t.days(scale.contest_days)],
  ];
  return (
    <>
      <p>{t.intro}</p>
      <p>{t.holder}</p>
      <table>
        <thead><tr><th>{t.item}</th><th>{t.value}</th></tr></thead>
        <tbody>{rows.map(([label, value]) => <tr key={label}><td>{label}</td><td>{value}</td></tr>)}</tbody>
      </table>
    </>
  );
}
