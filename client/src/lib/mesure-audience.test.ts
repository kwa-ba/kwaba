import { describe, expect, it } from "vitest";
import { dynamicPages } from "./dynamic-pages.testing";
import { cheminMesurable } from "./mesure-audience";

// Destination pages: /[pays], /[pays]/[ville], /[pays]/[ville]/[quartier] (country, city and district names)
const PUBLIQUES = ["/hebergements/secret", "/give/secret", "/evenements/secret", "/preparer-voyage/secret", "/secret", "/secret/secret", "/secret/secret/secret"];

/** Pages the visitors open, with "secret" in place of their parameters. */
const PAGES = dynamicPages().map((page) => page.replace(/\[[^\]]+\]/g, "secret"));

describe("cheminMesurable", () => {
  it("le test voit bien les pages dynamiques", () => {
    expect(PAGES).toEqual(expect.arrayContaining(["/contrat/secret", "/hebergements/secret", "/securite/ce-n-etait-pas-moi/secret", "/retour-app/secret"]));
  });

  it.each(PAGES.filter((p) => !PUBLIQUES.includes(p)))("aucun identifiant de %s ne part chez Google", (page) => {
    expect(cheminMesurable(page) ?? "").not.toContain("secret");
  });

  it.each(["/en/contrat/secret", "/en/securite/ce-n-etait-pas-moi/secret", "/en/reservation/paiement/secret"])("ni de la version anglaise : %s", (page) => {
    expect(cheminMesurable(page)).not.toContain("secret");
  });

  it("masque toute l'adresse de retour à l'application", () => {
    expect(cheminMesurable("/retour-app/kwaba/reservation/secret")).toBe("/retour-app/:id");
  });

  it.each(PUBLIQUES)("%s reste lisible dans les statistiques", (page) => {
    expect(cheminMesurable(page)).toBe(page);
  });

  it("garde les pages sans identifiant", () => {
    expect(cheminMesurable("/")).toBe("/");
    expect(cheminMesurable("/en/recherche")).toBe("/en/recherche");
    expect(cheminMesurable("/location")).toBe("/location");
  });

  it("masque le lien d'invitation sans garder de morceau", () => {
    expect(cheminMesurable("/together/rejoindre/AB12CD")).toBe("/together/rejoindre/:id");
    expect(cheminMesurable("/en/contrat/jeton-long/suite")).toBe("/en/contrat/:id/suite");
  });

  it("ne mesure pas les pages de l'équipe", () => {
    expect(cheminMesurable("/backoffice")).toBeNull();
    expect(cheminMesurable("/backoffice/annonces")).toBeNull();
    expect(cheminMesurable("/agent/a-faire")).toBeNull();
  });

  it("ne confond pas une page publique avec une page de l'équipe", () => {
    expect(cheminMesurable("/agents-de-voyage")).toBe("/agents-de-voyage");
  });

  it("l'accueil d'un événement, hors des pages traduites, garde ses liens secrets", () => {
    expect(cheminMesurable("/entree/secret")).toBe("/entree/:id");
    expect(cheminMesurable("/entree/poste/secret")).toBe("/entree/poste/:id");
  });
});
