import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import * as mobilite from "./api";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn() } }));

describe("mobilite", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.get).mockResolvedValue({ data: [] });
    vi.mocked(api.post).mockResolvedValue({ data: {} });
    vi.mocked(api.patch).mockResolvedValue({ data: {} });
  });

  it("lit les gammes publiques, toutes ou par usage", async () => {
    await mobilite.listerGammes();
    expect(api.get).toHaveBeenLastCalledWith("/v1/mobilite/gammes/", { params: {} });
    await mobilite.listerGammes("transfert");
    expect(api.get).toHaveBeenLastCalledWith("/v1/mobilite/gammes/", { params: { usage: "transfert" } });
  });

  it("gère les gammes dans le back-office", async () => {
    await mobilite.listerGammesAdmin();
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/gammes/");
    await mobilite.creerGamme({ code: "van" });
    expect(api.post).toHaveBeenLastCalledWith("/v1/admin/mobilite/gammes/", { code: "van" });
    await mobilite.modifierGamme("suv", { actif: false });
    expect(api.patch).toHaveBeenLastCalledWith("/v1/admin/mobilite/gammes/suv/", { actif: false });
  });

  it("lit et complète le dossier d'un partenaire", async () => {
    await mobilite.lireDossier("chauffeur", 12);
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/dossiers/chauffeur/12/");
    const piece = new FormData();
    await mobilite.deposerDocument("vehicule", 3, piece);
    expect(api.post).toHaveBeenLastCalledWith("/v1/admin/mobilite/dossiers/vehicule/3/", piece,
      { headers: { "Content-Type": "multipart/form-data" } });
    await mobilite.deciderDocument("d1", "refuse", "Photo floue");
    expect(api.post).toHaveBeenLastCalledWith("/v1/admin/mobilite/documents/d1/decision/", { decision: "refuse", motif: "Photo floue" });
    await mobilite.lireFichierDocument("d1");
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/documents/d1/fichier/", { responseType: "blob" });
    await mobilite.lireFichierDocument("d1", "verso");
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/documents/d1/fichier/", { responseType: "blob", params: { face: "verso" } });
    await mobilite.listerDocumentsAControler();
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/documents/a-controler/");
  });

  it("fait avancer le workflow et lit la file à traiter", async () => {
    vi.mocked(api.put).mockResolvedValue({ data: {} });
    await mobilite.lireVerification("vehicule", 4);
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/verifications/vehicule/4/");
    await mobilite.agirVerification("vehicule", 4, "suspendre", { motif: "Assurance expirée" });
    expect(api.post).toHaveBeenLastCalledWith("/v1/admin/mobilite/verifications/vehicule/4/suspendre/", { motif: "Assurance expirée" });
    await mobilite.lireATraiter();
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/a-traiter/");
    const h = { pays: ["BJ"], valide_jusqu_au: "2027-12-31", autorisation: "", actif: true };
    await mobilite.enregistrerHabilitation(7, h);
    expect(api.put).toHaveBeenLastCalledWith("/v1/admin/mobilite/habilitations/7/", h);
  });

  it("lit la liste unique des réservations et le référentiel des lieux", async () => {
    await mobilite.listerReservations({ produit: "location", statut: "", q: "LOC" });
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/reservations/", { params: { produit: "location", q: "LOC" } });
    await mobilite.listerLieux();
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/mobilite/lieux/");
  });
});
