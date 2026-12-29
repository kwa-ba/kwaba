import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import { drawNonce } from "./nonce";

describe("drawNonce", () => {
  it("gives the provider the hash of the secret, as the API computes it", async () => {
    const { secret, nonce } = await drawNonce();
    expect(secret).toMatch(/^[0-9a-f]{64}$/);
    expect(nonce).toBe(`kwaba.${createHash("sha256").update(secret).digest("hex")}`);
  });

  it("draws another one at each sign-in", async () => {
    expect((await drawNonce()).secret).not.toBe((await drawNonce()).secret);
  });
});
