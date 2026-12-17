import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { previewText, publishDraft, saveDraft } from "./api";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

describe("legal documents", () => {
  beforeEach(() => vi.clearAllMocks());

  it("saves the draft texts of the document", async () => {
    vi.mocked(api.put).mockResolvedValue({ data: { document: "terms_of_sale" } });
    await saveDraft("terms_of_sale", { body_fr: "## 1. Objet" });
    expect(api.put).toHaveBeenCalledWith("/v1/admin/legal/terms_of_sale/draft/", { body_fr: "## 1. Objet" });
  });

  it("asks the server for the preview of a text", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { blocks: [], errors: [] } });
    await expect(previewText("terms_of_sale", "texte")).resolves.toEqual({ blocks: [], errors: [] });
    expect(api.post).toHaveBeenCalledWith("/v1/admin/legal/terms_of_sale/preview/", { text: "texte" });
  });

  it("publishes with the kind of change and its date", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: {} });
    await publishDraft("terms_of_sale", { minor: false, effective_on: "2027-01-20" });
    expect(api.post).toHaveBeenCalledWith("/v1/admin/legal/terms_of_sale/publish/", { minor: false, effective_on: "2027-01-20" });
  });
});
