import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { deleteOffer, readOffer, readOffers, saveOffer } from "./api";
import type { EvasionOffer } from "./types";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn(), put: vi.fn(), delete: vi.fn() },
}));

const OFFER: EvasionOffer = {
  listing_id: "h1", coastal_zone: "aneho", view: "sea", board_type: "all_inclusive",
  inclusions: ["pool_access"], supervised_beach: null, swimming_rules: "",
};

/** What the API client rejects with on a 404 (an Axios error). */
function notFound() {
  return Object.assign(new Error("Not found"), { isAxiosError: true, response: { status: 404 } });
}

describe("evasion api", () => {
  beforeEach(() => vi.clearAllMocks());

  it("reads the offer of a listing", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: OFFER });
    await expect(readOffer("h1")).resolves.toEqual(OFFER);
    expect(api.get).toHaveBeenCalledWith("/v1/evasion/listings/h1/");
  });

  it("gives null for a listing without offer", async () => {
    vi.mocked(api.get).mockRejectedValue(notFound());
    await expect(readOffer("h1")).resolves.toBeNull();
  });

  it("lets other errors through", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("network"));
    await expect(readOffer("h1")).rejects.toThrow("network");
  });

  it("reads the offers of a page of results by listing", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { results: [OFFER] } });
    await expect(readOffers(["h1", "h2"])).resolves.toEqual({ h1: OFFER });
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
});
