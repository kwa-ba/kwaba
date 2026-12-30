import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "@/lib/api";
import { followOrder, openOrder, orderRefusal, readOrder, startPayment } from "./api";
import { clock } from "./countdown";

const failure = (status: number, data: unknown) => Object.assign(new Error("refused"), { isAxiosError: true, response: { status, data } });

describe("ticket orders", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("sends the category and the quantity", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: { token: "t" } });
    await openOrder("vip", 2);
    expect(post).toHaveBeenCalledWith("/v1/billetterie/orders/", { category_id: "vip", quantity: 2 });
  });

  it("tells an unknown order from a failure of the network", async () => {
    const get = vi.spyOn(api, "get").mockRejectedValueOnce(failure(404, {})).mockRejectedValueOnce(failure(500, {}));
    expect(await readOrder("a/b")).toBeNull();
    expect(get).toHaveBeenCalledWith("/v1/billetterie/orders/a%2Fb/");
    await expect(readOrder("t")).rejects.toThrow();
  });

  it("reads why the places were refused", () => {
    expect(orderRefusal(failure(409, { code: "sold_out", available: 1 }))).toEqual({ code: "sold_out", available: 1 });
    expect(orderRefusal(failure(429, {}))).toBeNull();
    expect(orderRefusal(new Error("network"))).toBeNull();
  });

  it("starts the payment with the chosen method", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: { url: "https://lk.semoa.tg/1" } });
    expect(await startPayment("t", "mobile_money")).toBe("https://lk.semoa.tg/1");
    expect(post).toHaveBeenCalledWith("/v1/billetterie/orders/t/payment/", { method: "mobile_money" });
  });

  it("reads a waiting payment again at the provider, and only then", async () => {
    const paid = { status: "paid", payment: "paid" };
    const get = vi.spyOn(api, "get").mockResolvedValue({ data: { status: "pending", payment: null } });
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: paid });
    await followOrder("t");
    expect(post).not.toHaveBeenCalled();
    for (const status of ["pending", "expired"]) {
      get.mockResolvedValue({ data: { status, payment: "waiting" } });
      expect(await followOrder("t")).toEqual(paid);
    }
    expect(post).toHaveBeenCalledWith("/v1/billetterie/orders/t/payment/check/");
  });

  it("writes the time left", () => {
    expect([900, 61, 9, 0].map(clock)).toEqual(["15:00", "1:01", "0:09", "0:00"]);
  });
});
