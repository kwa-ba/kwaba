import LienContact from "@/components/legal/LienContact";
import FormeSociete from "@/components/legal/FormeSociete";
import { AdresseSociete, CapitalSociete } from "@/components/legal/IdentiteSociete";
import MentionSociete from "@/components/legal/MentionSociete";
import { BaremeCaution, DirectDepositScale } from "@/features/paiements";
import type { LegalVariables } from "@/features/legal";
import type { TauxCgv } from "./taux";

/** Values of the variables of the terms of sale (server/apps/legal/markup.py): rates of the back-office and company
 * numbers of the server settings, read when the page is shown. */
export function variablesCgv(locale: "fr" | "en", taux: TauxCgv, titre: string): LegalVariables {
  const en = locale === "en";
  return {
    "fees.traveller": taux.voyageur,
    "fees.reduced": taux.reduits,
    "driver.extra_hour": taux.driverExtraHour,
    "company.legal_form": <FormeSociete />,
    "company.capital": <CapitalSociete />,
    "company.address": <AdresseSociete />,
    "company.rccm": <MentionSociete cle="rccm" libelle="RCCM" />,
    "company.nif": <MentionSociete cle="nif" libelle="NIF" />,
    "company.ipdcp": <MentionSociete cle="ipdcp" libelle={en ? "declaration number" : "numéro de déclaration"} />,
    "company.e_commerce_number": <MentionSociete cle="commerce_electronique" libelle={en ? "registration number" : "numéro d'enregistrement"} />,
    contact: <LienContact sujet={titre} />,
    direct_deposit_scale: <DirectDepositScale language={locale} />,
    // The deposit held by Kwa-Ba: for the versions published before ADR-095
    deposit_scale: <BaremeCaution langue={locale} />,
  };
}
