import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { deleteOffer, readProposals, saveDraft, saveOffer, uploadFile } from "./api";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn(), put: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

const LISTING = "/v1/evasion/listings/h1/";

describe("evasion host api", () => {
  beforeEach(() => vi.clearAllMocks());

  it("reads the proposals, with the zone the host chose", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: {} });
    await readProposals("h1", "");
    expect(api.get).toHaveBeenCalledWith(`${LISTING}proposals/`, { params: {} });
    await readProposals("h1", "aneho");
    expect(api.get).toHaveBeenLastCalledWith(`${LISTING}proposals/`, { params: { zone: "aneho" } });
  });

  it("saves an offer and a draft by collection, then deletes the offer", async () => {
    vi.mocked(api.put).mockResolvedValue({ data: {} });
    await saveOffer("h1", "seaside", { view: "sea" }, "aneho");
    expect(api.put).toHaveBeenCalledWith(`${LISTING}offers/seaside/`, { data: { view: "sea" }, zone: "aneho" });
    await saveDraft("h1", "seaside", { view: "sea" });
    expect(api.put).toHaveBeenLastCalledWith(`${LISTING}drafts/seaside/`, { data: { view: "sea" } });
    await deleteOffer("h1", "seaside");
    expect(api.delete).toHaveBeenCalledWith(`${LISTING}offers/seaside/`);
  });

  it("sends a file with its collection and field", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { id: "f1", kind: "photo", url: "/media/f1.jpg" } });
    await expect(uploadFile("h1", "seaside", "beach_photo", new File(["x"], "plage.jpg"))).resolves.toEqual(
      { id: "f1", kind: "photo", url: "/media/f1.jpg" });
    const form = vi.mocked(api.post).mock.calls[0][1] as FormData;
    expect([form.get("collection"), form.get("field")]).toEqual(["seaside", "beach_photo"]);
  });
});
