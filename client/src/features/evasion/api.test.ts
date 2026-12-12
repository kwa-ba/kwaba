import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { readCollections, readListingOffers, readOffers } from "./api";
import type { TravellerOffer } from "./types";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn(), put: vi.fn(), patch: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

const VISIBLE: TravellerOffer = {
  listing_id: "h1", collection: "seaside", zone: "aneho", country: "TG", answers: [], host_notes: "",
};

/** What the API client rejects with on a 404 (an Axios error). */
function notFound() {
  return Object.assign(new Error("Not found"), { isAxiosError: true, response: { status: 404 } });
}

describe("evasion api", () => {
  beforeEach(() => vi.clearAllMocks());

  it("reads the offers of a listing", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { results: [VISIBLE] } });
    await expect(readListingOffers("h1")).resolves.toEqual([VISIBLE]);
    expect(api.get).toHaveBeenCalledWith("/v1/evasion/listings/h1/");
  });

  it("gives no offer while the module is hidden", async () => {
    vi.mocked(api.get).mockRejectedValue(notFound());
    await expect(readListingOffers("h1")).resolves.toEqual([]);
  });

  it("lets other errors through", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("network"));
    await expect(readListingOffers("h1")).rejects.toThrow("network");
  });

  it("reads the active collections", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { results: [] } });
    await expect(readCollections()).resolves.toEqual([]);
    expect(api.get).toHaveBeenCalledWith("/v1/evasion/collections/");
  });

  it("groups the offers of a page of results by listing", async () => {
    const nature = { ...VISIBLE, collection: "nature_forest" };
    vi.mocked(api.get).mockResolvedValue({ data: { results: [VISIBLE, nature] } });
    await expect(readOffers(["h1", "h2"])).resolves.toEqual({ h1: [VISIBLE, nature] });
    expect(api.get).toHaveBeenCalledWith("/v1/evasion/listings/", { params: { ids: "h1,h2" } });
  });

  it("asks nothing for an empty page", async () => {
    await expect(readOffers([])).resolves.toEqual({});
    expect(api.get).not.toHaveBeenCalled();
  });
});
