import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { createCollection, readOfferAdmin, removeOffer, switchOpening } from "./api";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn() },
}));

const ADMIN = "/v1/admin/evasion/";

describe("evasion back-office api", () => {
  beforeEach(() => vi.clearAllMocks());

  it("creates a collection as a draft", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { code: "montagne" } });
    const data = { code: "montagne", name: { fr: "Montagne" }, tagline: {}, presentation: {}, accepted_listing_types: ["villa"] };
    await createCollection(data);
    expect(api.post).toHaveBeenCalledWith(`${ADMIN}collections/`, data);
  });

  it("opens a zone for one collection", async () => {
    vi.mocked(api.patch).mockResolvedValue({ data: {} });
    await switchOpening("seaside", "aneho", false);
    expect(api.patch).toHaveBeenCalledWith(`${ADMIN}collections/seaside/openings/aneho/`, { is_open: false });
  });

  it("reaches an offer through its collection", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: {} });
    vi.mocked(api.post).mockResolvedValue({ data: {} });
    await readOfferAdmin("h1", "seaside");
    expect(api.get).toHaveBeenCalledWith(`${ADMIN}offers/h1/seaside/`);
    await removeOffer("h1", "seaside", "Prestations non conformes");
    expect(api.post).toHaveBeenCalledWith(`${ADMIN}offers/h1/seaside/removal/`, { motif: "Prestations non conformes" });
  });
});
