import { beforeEach, describe, expect, it, vi } from "vitest";
import { POST } from "./route";

const store = vi.hoisted(() => ({ get: vi.fn(), set: vi.fn() }));
vi.mock("next/headers", () => ({ cookies: async () => store }));

const post = (origin?: string) =>
  POST(new Request("https://kwa-ba.com/api/proxy/guest-phone", { method: "POST", headers: { host: "kwa-ba.com", ...(origin ? { origin } : {}) } }));

describe("guest-phone", () => {
  beforeEach(() => {
    store.get.mockReset();
    store.set.mockReset();
  });

  it("gives this phone a key, kept in a cookie", async () => {
    const answer = await post("https://kwa-ba.com");
    const { phone } = await answer.json();
    expect(phone).toMatch(/^[0-9a-f]{64}$/);
    expect(store.set).toHaveBeenCalledWith("kwaba_guest_phone", phone, expect.objectContaining({ httpOnly: true }));
  });

  it("gives back the key it already has", async () => {
    store.get.mockReturnValue({ value: "a".repeat(64) });
    expect(await (await post("https://kwa-ba.com")).json()).toEqual({ phone: "a".repeat(64) });
  });

  it.each([["https://evil.example"], [undefined]])("refuses a request from %s and leaves the cookie alone", async (origin) => {
    expect((await post(origin)).status).toBe(403);
    expect(store.set).not.toHaveBeenCalled();
  });
});
