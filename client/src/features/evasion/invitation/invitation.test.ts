import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { evasionPageAfterCreation } from "./afterCreation";
import { readHostInvitations, readInvitation } from "./api";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  default: { get: vi.fn() },
}));

const SEASIDE = { code: "seaside", name: "Bord de mer", tagline: "Les pieds dans le sable" };
const notFound = Object.assign(new Error("404"), { isAxiosError: true, response: { status: 404, data: {} } });

describe("evasion invitations", () => {
  beforeEach(() => vi.clearAllMocks());

  it("asks with the type and the place of the listing being created", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { zone: "aneho", collections: [SEASIDE] } });
    await expect(readInvitation({ type: "villa", city: "Aného", place: "Zébé" })).resolves.toEqual({ zone: "aneho", collections: [SEASIDE] });
    expect(api.get).toHaveBeenCalledWith("/v1/evasion/invitation/", { params: { type: "villa", city: "Aného", place: "Zébé" } });
  });

  it("reads no invitation while the module is hidden", async () => {
    vi.mocked(api.get).mockRejectedValue(notFound);
    await expect(readHostInvitations()).resolves.toEqual({});
  });

  it("sends a new listing that could join a collection to its Evasion page", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { results: { h1: [SEASIDE] } } });
    await expect(evasionPageAfterCreation("h1")).resolves.toBe("/hote/espace/evasion/h1");
    await expect(evasionPageAfterCreation("h2")).resolves.toBeNull();
  });

  it("never blocks the creation when the invitations cannot be read", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("network"));
    await expect(evasionPageAfterCreation("h1")).resolves.toBeNull();
  });
});
