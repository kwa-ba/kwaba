import { describe, expect, it } from "vitest";
import { etapeAfficheeDans, etapeVoisineDans } from "@/components/assistant/parcours";
import { ETAPES, etapeDesErreurs, languesEnvoyees, majeur, VIDE } from "./etapes";

const complet = {
  ...VIDE, prenom: "Kofi", nom: "Mensah", date_naissance: "1990-05-12", telephone: "+22890112233",
  contact_urgence_nom: "Ama", contact_urgence_telephone: "+22890445566", aeroports: ["LFW"],
  operateur_versement: "tmoney", numero_versement: "90112233", titulaire_mobile_money: "Kofi Mensah", consentement: true,
};

describe("assistant chauffeur", () => {
  it("18 ans au moins", () => {
    const jour = new Date("2026-12-05T12:00:00");
    expect(majeur("2008-12-05", jour)).toBe(true);
    expect(majeur("2008-12-06", jour)).toBe(false);
    expect(majeur("", jour)).toBe(false);
  });

  it("les langues cochées puis celles tapées", () => {
    expect(languesEnvoyees({ langues: ["fr"], autres_langues: "mina ; twi,  " })).toEqual(["fr", "mina", "twi"]);
  });

  it("on ne saute pas une question laissée vide", () => {
    expect(etapeAfficheeDans(ETAPES, "engagement", { ...complet, date_naissance: "" }).cle).toBe("identite");
    expect(etapeAfficheeDans(ETAPES, "engagement", complet).cle).toBe("engagement");
  });

  it("l'écran des aéroports ne concerne que les transferts", () => {
    const sansTransfert = { ...complet, types_missions: ["chauffeur_seul"], aeroports: [] };
    const missions = ETAPES.find((e) => e.cle === "missions")!;
    expect(etapeVoisineDans(ETAPES, missions, 1, undefined, sansTransfert)?.cle).toBe("langues");
    expect(etapeVoisineDans(ETAPES, missions, 1, undefined, complet)?.cle).toBe("aeroports");
  });

  it("un champ refusé par l'API ramène à son écran", () => {
    expect(etapeDesErreurs({ telephone: "déjà inscrit" })?.cle).toBe("telephone");
    expect(etapeDesErreurs({ operateur_versement: "inconnu" })?.cle).toBe("versement");
    expect(etapeDesErreurs({ detail: "erreur" })).toBeUndefined();
  });
});
