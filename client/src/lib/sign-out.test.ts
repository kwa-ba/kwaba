import { afterEach, describe, expect, it, vi } from "vitest";
import { signOutAndForget } from "./sign-out";

const { signOut, forgetDrafts } = vi.hoisted(() => ({ signOut: vi.fn(), forgetDrafts: vi.fn() }));
vi.mock("next-auth/react", () => ({ signOut }));
vi.mock("./personal-storage", () => ({ forgetDrafts }));

describe("signOutAndForget", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it("empties the device, then closes the session", async () => {
    const clear = vi.fn();
    vi.stubGlobal("localStorage", {});
    vi.stubGlobal("sessionStorage", { clear });
    await signOutAndForget("/en");
    expect(forgetDrafts).toHaveBeenCalledOnce();
    expect(clear).toHaveBeenCalledOnce();
    expect(signOut).toHaveBeenCalledWith({ callbackUrl: "/en" });
  });

  it("closes the session even when the storage is unavailable", async () => {
    vi.stubGlobal("localStorage", {});
    vi.stubGlobal("sessionStorage", { clear: () => { throw new Error("denied"); } });
    await signOutAndForget("/");
    expect(signOut).toHaveBeenCalledOnce();
  });
});
