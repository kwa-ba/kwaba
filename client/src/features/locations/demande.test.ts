import { describe, expect, it } from "vitest";
import { BROUILLON, DUREE_BROUILLON_MS, ecrireBrouillon, etapeAccessible, lireBrouillon, manquantsEtape, type SaisieLocation } from "./demande";

const complet: SaisieLocation = {
  formule: "avec_chauffeur", vehicule: true, lieuPrise: "1", lieuRetour: "1",
  adressePriseRequise: false, adressePrise: "", adresseRetourRequise: false, adresseRetour: "",
  debut: "2026-12-20T10:00", fin: "2026-12-23T10:00", conducteur: "", naissance: "", permisObtenu: "",
  telephone: "+22890000000", precisions: "Trois jours à Lomé puis Kpalimé", accepte: true,
};

function stockage() {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) };
}

describe("location : étapes (véhicule, location, confirmer)", () => {
  it("tout rempli : rien ne manque et la confirmation s'ouvre", () => {
    expect(etapeAccessible(complet)).toBe("confirmer");
    expect(manquantsEtape(complet, "confirmer")).toEqual([]);
  });

  it("sans véhicule choisi on reste sur le choix, sauf pour un chauffeur seul", () => {
    expect(etapeAccessible({ ...complet, vehicule: false })).toBe("vehicule");
    expect(etapeAccessible({ ...complet, vehicule: false, formule: "chauffeur_seul" })).toBe("confirmer");
  });

  it("l'adresse n'est demandée que pour un lieu qui l'exige", () => {
    expect(manquantsEtape({ ...complet, adressePriseRequise: true }, "location")).toEqual(["adressePrise"]);
    expect(manquantsEtape({ ...complet, adressePriseRequise: true, adressePrise: "Bè Kpota" }, "location")).toEqual([]);
  });

  it("un retour avant la prise est refusé", () => {
    expect(manquantsEtape({ ...complet, fin: "2026-12-19T10:00" }, "location")).toEqual(["fin"]);
    expect(etapeAccessible({ ...complet, fin: "2026-12-19T10:00" })).toBe("location");
  });

  it("sans chauffeur, le conducteur est demandé", () => {
    expect(manquantsEtape({ ...complet, formule: "sans_chauffeur" }, "location")).toEqual(["conducteur", "naissance", "permisObtenu"]);
  });

  it("la confirmation demande le téléphone, des précisions et l'accord", () => {
    expect(manquantsEtape({ ...complet, telephone: "", precisions: "court", accepte: false }, "confirmer"))
      .toEqual(["telephone", "precisions", "accepte"]);
  });
});

describe("location : brouillon de l'onglet", () => {
  it("relu tant qu'il est récent, effacé ensuite", () => {
    const s = stockage();
    ecrireBrouillon(s, { lieuPrise: "2", passagers: 3 }, 1000);
    expect(lireBrouillon(s, 2000)).toEqual({ lieuPrise: "2", passagers: 3 });
    expect(lireBrouillon(s, 1000 + DUREE_BROUILLON_MS)).toBeNull();
    expect(s.getItem(BROUILLON)).toBeNull();
  });
});
