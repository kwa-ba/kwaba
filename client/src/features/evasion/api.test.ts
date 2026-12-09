import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import {
  deleteOffer, readCollections, readListingOffers, readOfferAdmin, readOffers, readZonesAdmin, removeOfferFromCollection, restoreOfferToCollection,
  saveOffer, switchZone,
} from "./api";
import type { SeasideBoard, TravellerOffer } from "./types";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn(), put: vi.fn(), patch: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

const OFFER: SeasideBoard = {
  listing_id: "h1", coastal_zone: "aneho", view: "sea", board_type: "all_inclusive",
  inclusions: ["pool_access"], supervised_beach: null, swimming_rules: "",
};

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

  it("saves and removes the offer of a listing", async () => {
    vi.mocked(api.put).mockResolvedValue({ data: OFFER });
    const input = { ...OFFER, listing_id: undefined };
    await expect(saveOffer("h1", input)).resolves.toEqual(OFFER);
    expect(api.put).toHaveBeenCalledWith("/v1/evasion/listings/h1/", input);
    await deleteOffer("h1");
    expect(api.delete).toHaveBeenCalledWith("/v1/evasion/listings/h1/");
  });

  it("reads and switches the zones in the back-office", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { zones: [] } });
    vi.mocked(api.patch).mockResolvedValue({ data: { zones: [] } });
    await readZonesAdmin();
    expect(api.get).toHaveBeenCalledWith("/v1/admin/evasion/zones/");
    await switchZone("aneho", false);
    expect(api.patch).toHaveBeenCalledWith("/v1/admin/evasion/zones/aneho/", { is_open: false });
  });

  it("reads a board, takes it out of the collection with a reason, then puts it back", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: OFFER });
    vi.mocked(api.post).mockResolvedValue({ data: OFFER });
    vi.mocked(api.delete).mockResolvedValue({ data: OFFER });
    await readOfferAdmin("h1");
    expect(api.get).toHaveBeenCalledWith("/v1/admin/evasion/offers/h1/");
    await removeOfferFromCollection("h1", "Prestations non conformes");
    expect(api.post).toHaveBeenCalledWith("/v1/admin/evasion/offers/h1/removal/", { motif: "Prestations non conformes" });
    await restoreOfferToCollection("h1");
    expect(api.delete).toHaveBeenCalledWith("/v1/admin/evasion/offers/h1/removal/");
  });
});
