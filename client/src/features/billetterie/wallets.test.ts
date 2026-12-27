import { describe, expect, it } from "vitest";
import { walletsFor } from "./wallets";

describe("walletsFor", () => {
  const both = ["apple", "google"] as const;
  it("offers to each phone the wallet it can open", () => {
    expect(walletsFor([...both], "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X)")).toEqual(["apple"]);
    expect(walletsFor([...both], "Mozilla/5.0 (Linux; Android 11; TECNO KE5)")).toEqual(["google"]);
    expect(walletsFor([...both], "Mozilla/5.0 (Windows NT 10.0; Win64; x64)")).toEqual(both);
  });
  it("never offers a wallet without its keys", () => {
    expect(walletsFor(["google"], "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X)")).toEqual([]);
  });
});
