import { describe, expect, it } from "vitest";
import {
  BROUILLON, champsManquants, DUREE_BROUILLON_MS, effacerBrouillon, ecrireBrouillon, erreursManquants, etapeAccessible, lireBrouillon,
  manquantsEtape,
} from "./demande";

function stockage() {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
  };
}

const complet = { aeroport: "LFW", date: "2026-12-20", heure: "18:30", vol: "AF 520", vehicule: true, destination: "Bè", telephone: "+22890000000" };

describe("demande de transfert : champs requis (recette 25/11, M-07)", () => {
  it("rien ne manque", () => {
    expect(champsManquants(complet)).toEqual([]);
  });

  it("le numéro de vol vide est nommé, au lieu de bloquer en silence", () => {
    expect(champsManquants({ ...complet, vol: "  " })).toEqual(["vol"]);
  });

  it("dans l'ordre de la page, véhicule compris", () => {
    expect(champsManquants({ ...complet, telephone: "", vehicule: false, aeroport: "" })).toEqual(["aeroport", "vehicule", "telephone"]);
  });

  it("un message sous chaque champ, la date et l'heure partageant le leur", () => {
    expect(erreursManquants(["date", "heure", "vol"], "Champ requis.")).toEqual({ arrivee: "Champ requis.", numero_vol: "Champ requis." });
  });
});

describe("demande de transfert : brouillon (M-06)", () => {
  it("relu après un changement de langue ou de devise, sans être effacé", () => {
    const s = stockage();
    ecrireBrouillon(s, { aeroport: "LFW", vol: "AF 520", passagers: 3 }, 1000);
    expect(lireBrouillon(s, 2000)).toEqual({ aeroport: "LFW", vol: "AF 520", passagers: 3 });
    expect(lireBrouillon(s, 3000)).toEqual({ aeroport: "LFW", vol: "AF 520", passagers: 3 });
  });

  it("un brouillon trop ancien (il contient un téléphone) ou illisible est supprimé", () => {
    const s = stockage();
    ecrireBrouillon(s, { telephone: "+22890000000" }, 0);
    expect(lireBrouillon(s, DUREE_BROUILLON_MS + 1)).toBeNull();
    expect(s.getItem(BROUILLON)).toBeNull();
    s.setItem(BROUILLON, "{pas du json");
    expect(lireBrouillon(s)).toBeNull();
    expect(s.getItem(BROUILLON)).toBeNull();
  });

  it("effacé une fois la demande envoyée", () => {
    const s = stockage();
    ecrireBrouillon(s, { vol: "AF 520" });
    effacerBrouillon(s);
    expect(lireBrouillon(s)).toBeNull();
  });
});

describe("demande de transfert : étapes (trajet, véhicule, confirmer)", () => {
  it("tout rempli : les trois étapes s'ouvrent", () => {
    expect(etapeAccessible(complet)).toBe("confirmer");
  });

  it("un champ du trajet vide : on reste sur le trajet", () => {
    expect(etapeAccessible({ ...complet, destination: "" })).toBe("trajet");
  });

  it("trajet rempli sans véhicule choisi : le véhicule, pas la confirmation", () => {
    expect(etapeAccessible({ ...complet, vehicule: false })).toBe("vehicule");
  });

  it("le téléphone vide n'empêche pas d'ouvrir la confirmation, où il se saisit", () => {
    expect(etapeAccessible({ ...complet, telephone: "" })).toBe("confirmer");
  });

  it("les champs manquants d'une étape seulement, dans l'ordre de la page", () => {
    const vide = { ...complet, vol: "", destination: "", telephone: "" };
    expect(manquantsEtape(vide, "trajet")).toEqual(["vol", "destination"]);
    expect(manquantsEtape(vide, "vehicule")).toEqual([]);
    expect(manquantsEtape(vide, "confirmer")).toEqual(["telephone"]);
  });
});
