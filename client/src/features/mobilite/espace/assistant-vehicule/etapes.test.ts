import { describe, expect, it } from "vitest";
import { etapeAfficheeDans, etapeVoisineDans } from "@/components/assistant/parcours";
import { anneeValide, ETAPES, versApi, VIDE } from "./etapes";

const complet = { ...VIDE, gamme: "suv", exemple_modele: "Toyota RAV4", annee: "2019", franchise: "150000", prix_jour: "35000" };

describe("assistant véhicule", () => {
  it("caution et franchise ne sont demandées que pour la location sans chauffeur", () => {
    const formules = ETAPES.find((e) => e.cle === "formules")!;
    expect(etapeVoisineDans(ETAPES, formules, 1, undefined, complet)?.cle).toBe("conditions");
    expect(etapeVoisineDans(ETAPES, formules, 1, undefined, { ...complet, sans_chauffeur: false })?.cle).toBe("prix");
  });

  it("personne n'arrive au récapitulatif sans gamme, modèle, franchise ni prix", () => {
    expect(etapeAfficheeDans(ETAPES, "recap", complet).cle).toBe("recap");
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, gamme: "" }).cle).toBe("gamme");
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, exemple_modele: " " }).cle).toBe("modele");
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, franchise: "" }).cle).toBe("conditions");
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, sans_chauffeur: false, franchise: "" }).cle).toBe("recap");
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, prix_jour: "0" }).cle).toBe("prix");
  });

  it("la plaque peut attendre les papiers", () => {
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, immatriculation: "" }).cle).toBe("recap");
  });

  it("une année plausible, ou rien", () => {
    const aujourdhui = new Date("2026-12-05");
    expect(anneeValide("2019", aujourdhui)).toBe(true);
    expect(anneeValide("2027", aujourdhui)).toBe(true);
    expect(anneeValide("2028", aujourdhui)).toBe(false);
    expect(anneeValide("1970", aujourdhui)).toBe(false);
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, annee: "" }).cle).toBe("recap");
    expect(etapeAfficheeDans(ETAPES, "recap", { ...complet, annee: "19" }).cle).toBe("modele");
  });

  it("envoie des nombres, et ni caution ni franchise avec chauffeur seulement", () => {
    expect(versApi({ ...complet, immatriculation: " tg-1234-ab " })).toMatchObject({
      annee: 2019, prix_jour: 35000, franchise: 150000, caution_jours: 1, km_inclus_jour: null, immatriculation: "TG-1234-AB",
    });
    expect(versApi({ ...complet, sans_chauffeur: false })).toMatchObject({ caution_jours: 0, franchise: null });
  });
});
