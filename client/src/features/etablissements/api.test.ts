import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import {
  accepterInvitation, annulerArrivee, changerRole, creerEtablissement, inviterMembre, lireEquipe, lireEtablissement,
  lireInvitation, lireMesEtablissements, lireReception, lireReleve, lireTableau, pointerArrivee, renommerEtablissement,
  renvoyerInvitation, retirerMembre, urlReleveCsv,
} from "./api";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn(), put: vi.fn(), patch: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

describe("etablissements api", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    for (const verbe of ["get", "post", "patch", "delete"] as const) vi.mocked(api[verbe]).mockResolvedValue({ data: {} });
  });

  it("lists and creates the establishments", async () => {
    await lireMesEtablissements();
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/");
    await creerEtablissement("Hôtel du Lac");
    expect(api.post).toHaveBeenCalledWith("/v1/etablissements/", { nom: "Hôtel du Lac" });
    await lireEtablissement("e1");
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/e1/");
    await renommerEtablissement("e1", "Lac Resort");
    expect(api.patch).toHaveBeenCalledWith("/v1/etablissements/e1/", { nom: "Lac Resort" });
  });

  it("asks the dashboard and the reception for a day, today without one", async () => {
    await lireTableau("e1");
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/e1/tableau/", { params: {} });
    await lireReception("e1", "2026-12-01");
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/e1/reception/", { params: { jour: "2026-12-01" } });
  });

  it("reads the statement of a month and gives its spreadsheet", async () => {
    await lireReleve("e1", "2026-11");
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/e1/releves/", { params: { mois: "2026-11" } });
    expect(urlReleveCsv("e1", "2026-11")).toBe("/v1/etablissements/e1/releves/?mois=2026-11&export=csv");
  });

  it("marks and unmarks an arrival", async () => {
    await pointerArrivee("e1", "r1");
    expect(api.post).toHaveBeenCalledWith("/v1/etablissements/e1/reception/r1/arrivee/");
    await annulerArrivee("e1", "r1");
    expect(api.delete).toHaveBeenCalledWith("/v1/etablissements/e1/reception/r1/arrivee/");
  });

  it("manages the team", async () => {
    await lireEquipe("e1");
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/e1/membres/");
    await inviterMembre("e1", "ama@test.tg", "reception");
    expect(api.post).toHaveBeenCalledWith("/v1/etablissements/e1/membres/", { email: "ama@test.tg", role: "reception" });
    await changerRole("e1", "m1", "gerant");
    expect(api.patch).toHaveBeenCalledWith("/v1/etablissements/e1/membres/m1/", { role: "gerant" });
    await renvoyerInvitation("e1", "m1");
    expect(api.post).toHaveBeenCalledWith("/v1/etablissements/e1/membres/m1/renvoi/");
    await retirerMembre("e1", "m1");
    expect(api.delete).toHaveBeenCalledWith("/v1/etablissements/e1/membres/m1/");
  });

  it("reads and accepts an invitation", async () => {
    await lireInvitation("abc_1-2");
    expect(api.get).toHaveBeenCalledWith("/v1/etablissements/invitations/abc_1-2/");
    await accepterInvitation("abc_1-2");
    expect(api.post).toHaveBeenCalledWith("/v1/etablissements/invitations/abc_1-2/");
  });
});
