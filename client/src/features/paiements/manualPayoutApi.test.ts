import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { readManualPayout, recordManualPayout } from "./manualPayoutApi";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn() } }));

const URL = "/v1/admin/paiements/finances/versements/hote/v1/manual/";
const PAYOUT = { amount: 45_000, reference: "SEMOA-42", money_account: "SEMOA" };

describe("payout made by hand", () => {
  beforeEach(() => vi.clearAllMocks());

  it("reads what to pay", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { amount: 45_000 } });
    await expect(readManualPayout("hote", "v1")).resolves.toEqual({ amount: 45_000 });
    expect(api.get).toHaveBeenCalledWith(URL);
  });

  it("tells a recorded payout from one that waits for a second person", async () => {
    vi.mocked(api.post).mockResolvedValueOnce({ status: 200, data: { detail: "Versement enregistré." } });
    await expect(recordManualPayout("hote", "v1", PAYOUT)).resolves.toEqual({ waiting: false, message: "Versement enregistré." });
    expect(api.post).toHaveBeenCalledWith(URL, PAYOUT);
    vi.mocked(api.post).mockResolvedValueOnce({ status: 202, data: { detail: "À valider" } });
    await expect(recordManualPayout("hote", "v1", PAYOUT)).resolves.toEqual({ waiting: true, message: "À valider" });
  });
});
