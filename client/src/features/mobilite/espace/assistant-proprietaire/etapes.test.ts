import { describe, expect, it } from "vitest";
import { etapeAfficheeDans, etapeVoisineDans } from "@/components/assistant/parcours";
import { ETAPES, VIDE } from "./etapes";

const particulier = { ...VIDE, nom: "Kofi Mensah", contact: "Kofi Mensah", telephone: "+22890112233", lieux: [1],
  operateur_versement: "tmoney", numero_versement: "90112233", titulaire_mobile_money: "Kofi Mensah", consentement: true };

describe("assistant propriétaire", () => {
  it("l'identité de l'entreprise n'est demandée qu'à une entreprise", () => {
    const coordonnees = ETAPES.find((e) => e.cle === "coordonnees")!;
    expect(etapeVoisineDans(ETAPES, coordonnees, 1, undefined, particulier)?.cle).toBe("phase-2");
    expect(etapeVoisineDans(ETAPES, coordonnees, 1, undefined, { ...particulier, type_partenaire: "entreprise" })?.cle).toBe("entreprise");
  });

  it("une entreprise sans RCCM ne passe pas", () => {
    expect(etapeAfficheeDans(ETAPES, "engagement", { ...particulier, type_partenaire: "entreprise" }).cle).toBe("entreprise");
    expect(etapeAfficheeDans(ETAPES, "engagement", particulier).cle).toBe("engagement");
  });

  it("au moins un lieu de remise", () => {
    expect(etapeAfficheeDans(ETAPES, "versement", { ...particulier, lieux: [] }).cle).toBe("lieux");
  });
});
