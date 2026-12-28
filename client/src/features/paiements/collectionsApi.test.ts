import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { blockingReasons, notificationsRefused, refusalLabel } from "./admin/collections/providerStatus";
import * as collections from "./collectionsApi";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn() } }));

const URL = "/v1/admin/paiements/finances/collections/";
const SEMOA: collections.ProviderState = {
  name: "semoa", label: "Semoa", active: true, mode: "sandbox", missing_settings: [],
  account: { label: "Compte marchand Semoa", open: true }, last_paid_at: null, notifications: { received: null, refused: null },
};

describe("follow-up of the payments", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    for (const method of [api.get, api.post]) vi.mocked(method).mockResolvedValue({ data: {} });
  });

  it("sends only the filters that are set", async () => {
    await collections.readPayments({ q: "", status: "", toReview: false }, 1);
    expect(api.get).toHaveBeenLastCalledWith(URL, { params: { page: 1 } });
    await collections.readPayments({ q: "ORDER-1", status: "reussi", toReview: true }, 2);
    expect(api.get).toHaveBeenLastCalledWith(URL, { params: { q: "ORDER-1", status: "reussi", to_review: true, page: 2 } });
  });

  it("reads the providers and the rates, checks a payment and handles an issue", async () => {
    await collections.readProvidersState();
    expect(api.get).toHaveBeenLastCalledWith(`${URL}providers/`);
    await collections.readPaymentStats();
    expect(api.get).toHaveBeenLastCalledWith(`${URL}stats/`);
    await collections.recheckPayment("p1");
    expect(api.post).toHaveBeenLastCalledWith(`${URL}p1/recheck/`, {});
    await collections.markIssueHandled("p1", "Client rappelé");
    expect(api.post).toHaveBeenLastCalledWith(`${URL}p1/issue-handled/`, { note: "Client rappelé" });
  });

  it("tells what stops a provider from collecting", () => {
    expect(blockingReasons(SEMOA)).toEqual([]);
    const reasons = blockingReasons({ ...SEMOA, missing_settings: ["SEMOA_PASSWORD"], account: { label: "Compte marchand Semoa", open: false } });
    expect(reasons).toHaveLength(2);
    expect(reasons[0]).toContain("SEMOA_PASSWORD");
    expect(reasons[1]).toContain("Finance → Virements");
    // Switched off on purpose: nothing to fix
    expect(blockingReasons({ ...SEMOA, mode: "off", missing_settings: ["SEMOA_API_URL"] })).toEqual([]);
  });

  it("warns only when the latest notification was refused", () => {
    const refused = { at: "2026-12-28T10:00:00Z", reason: "signature_invalide" };
    expect(notificationsRefused(SEMOA)).toBe(false);
    expect(notificationsRefused({ ...SEMOA, notifications: { received: null, refused } })).toBe(true);
    expect(notificationsRefused({ ...SEMOA, notifications: { received: { at: "2026-12-28T11:00:00Z" }, refused } })).toBe(false);
    expect(refusalLabel(refused.reason)).toBe("signature invalide");
  });
});
