import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import * as espace from "./api";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

const MULTIPART = { headers: { "Content-Type": "multipart/form-data" } };

describe("espaces partenaires (T-H12)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    for (const m of [api.get, api.post, api.patch, api.put, api.delete]) vi.mocked(m).mockResolvedValue({ data: {} });
  });

  it("lit les profils du compte et l'espace chauffeur", async () => {
    await espace.lireProfils();
    expect(api.get).toHaveBeenLastCalledWith("/v1/mobilite/espace/");
    await espace.lireEspaceChauffeur();
    expect(api.get).toHaveBeenLastCalledWith("/v1/transferts/espace-chauffeur/");
    await espace.inscrireChauffeur({ prenom: "Kofi" });
    expect(api.post).toHaveBeenLastCalledWith("/v1/transferts/espace-chauffeur/", { prenom: "Kofi" });
    await espace.modifierChauffeurEspace({ disponibilites: "soirs" });
    expect(api.patch).toHaveBeenLastCalledWith("/v1/transferts/espace-chauffeur/", { disponibilites: "soirs" });
  });

  it("gère l'espace propriétaire et ses véhicules", async () => {
    await espace.lireEspaceProprietaire();
    expect(api.get).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/");
    await espace.inscrireProprietaire({ nom: "Agence" });
    expect(api.post).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/", { nom: "Agence" });
    await espace.creerVehiculeEspace({ nom: "RAV4" });
    expect(api.post).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/vehicules/", { nom: "RAV4" });
    await espace.modifierVehiculeEspace(4, { couleur: "gris" });
    expect(api.patch).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/vehicules/4/", { couleur: "gris" });
  });

  it("envoie et retire les photos par angle", async () => {
    const image = new File(["x"], "avant.jpg", { type: "image/jpeg" });
    await espace.envoyerPhotoAngle(4, image, "avant");
    const [url, corps, options] = vi.mocked(api.post).mock.lastCall!;
    expect(url).toBe("/v1/locations/espace-proprietaire/vehicules/4/photos/");
    expect((corps as FormData).get("angle")).toBe("avant");
    expect(options).toEqual(MULTIPART);
    await espace.supprimerPhotoEspace(4, 9);
    expect(api.delete).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/vehicules/4/photos/9/");
  });

  it("gère le calendrier et les prix de transfert du véhicule", async () => {
    await espace.listerIndisponibilitesEspace(4);
    expect(api.get).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/vehicules/4/indisponibilites/");
    const periode = { debut: "2026-12-01", fin: "2026-12-03", motif: "" };
    await espace.ajouterIndisponibiliteEspace(4, periode);
    expect(api.post).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/vehicules/4/indisponibilites/", periode);
    await espace.retirerIndisponibiliteEspace(4, 2);
    expect(api.delete).toHaveBeenLastCalledWith("/v1/locations/espace-proprietaire/vehicules/4/indisponibilites/2/");
    await espace.lirePrixTransfertEspace(4);
    expect(api.get).toHaveBeenLastCalledWith("/v1/transferts/espace-proprietaire/vehicules/4/prix/");
    await espace.enregistrerPrixTransfertEspace(4, [{ aeroport: "LFW", prix: 20000 }]);
    expect(api.put).toHaveBeenLastCalledWith("/v1/transferts/espace-proprietaire/vehicules/4/prix/", [{ aeroport: "LFW", prix: 20000 }]);
  });

  it("dépose les pièces et soumet le dossier", async () => {
    await espace.lireDossierEspace("vehicule", 4);
    expect(api.get).toHaveBeenLastCalledWith("/v1/mobilite/espace/dossier/vehicule/4/");
    const piece = new FormData();
    await espace.deposerDocumentEspace("chauffeur", 7, piece);
    expect(api.post).toHaveBeenLastCalledWith("/v1/mobilite/espace/dossier/chauffeur/7/", piece, MULTIPART);
    await espace.soumettreEspace("proprietaire", 3);
    expect(api.post).toHaveBeenLastCalledWith("/v1/mobilite/espace/verification/proprietaire/3/soumettre/", {});
  });
});
