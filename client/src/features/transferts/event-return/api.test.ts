import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import * as transferts from "../api";

vi.mock("@/lib/api", () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }));

describe("guaranteed return", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    for (const m of [api.get, api.post]) vi.mocked(m).mockResolvedValue({ data: { id: "t1" } });
  });

  it("reads, books and guarantees a return from an event", async () => {
    await transferts.readReturnOffer("e1");
    expect(api.get).toHaveBeenLastCalledWith("/v1/transferts/event-returns/e1/", { params: undefined });
    const choice = { departure: "2027-01-10T23:30", passengers: 2 };
    await transferts.readReturnOffer("e1", choice);
    expect(api.get).toHaveBeenLastCalledWith("/v1/transferts/event-returns/e1/", { params: choice });
    const booking = { ...choice, category: "berline", destination: "Agoè", phone: "+22890000001", message: "" };
    await expect(transferts.bookReturn("e1", booking)).resolves.toMatchObject({ id: "t1" });
    expect(api.post).toHaveBeenLastCalledWith("/v1/transferts/event-returns/e1/", booking);
    await transferts.reportNoDriver("t1");
    expect(api.post).toHaveBeenLastCalledWith("/v1/transferts/t1/no-driver/");
  });

  it("sends the taxi receipt with its amount", async () => {
    await transferts.sendTaxiReceipt("t1", 8000, [new File(["x"], "taxi.jpg")]);
    const [url, form] = vi.mocked(api.post).mock.lastCall as [string, FormData];
    expect(url).toBe("/v1/transferts/t1/taxi-receipt/");
    expect([form.get("amount"), (form.get("files") as File).name]).toEqual(["8000", "taxi.jpg"]);
  });

  it("opens the returns and answers the guarantees in the back-office", async () => {
    vi.mocked(api.put).mockResolvedValue({ data: { seats: 3 } });
    await expect(transferts.openReturns("e1", 4)).resolves.toEqual({ seats: 3 });
    expect(api.put).toHaveBeenLastCalledWith("/v1/admin/transferts/event-returns/e1/", { confirmed_drivers: 4 });
    await transferts.readAdminReturnOffer("e1");
    expect(api.get).toHaveBeenLastCalledWith("/v1/admin/transferts/event-returns/e1/");
    await transferts.decideGuarantee("g1", false, "Présent");
    expect(api.post).toHaveBeenLastCalledWith("/v1/admin/transferts/return-guarantees/g1/decision/", { accepted: false, reason: "Présent" });
    const refund = { amount: 8000, paid_on: "2027-01-11", supplier: "s1", associate: "a1" };
    await transferts.recordTaxiRefund("g1", refund);
    expect(api.post).toHaveBeenLastCalledWith("/v1/admin/transferts/return-guarantees/g1/taxi/", refund);
  });
});
