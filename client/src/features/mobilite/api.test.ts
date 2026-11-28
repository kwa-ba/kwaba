import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import * as mobilite from "./api";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } }));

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
});
