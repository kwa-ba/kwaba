import { describe, expect, it } from "vitest";
import { forgetDrafts, forgetExpired } from "./personal-storage";

const NOW = 1_000_000;

function storageWith(entries: Record<string, string>) {
  const kept = new Map(Object.entries(entries));
  return {
    kept,
    get length() { return kept.size; },
    key: (i: number) => [...kept.keys()][i] ?? null,
    getItem: (key: string) => kept.get(key) ?? null,
    removeItem: (key: string) => { kept.delete(key); },
  };
}

describe("forgetExpired", () => {
  it("removes the expired drafts and guest lists, side by side included", () => {
    const storage = storageWith({
      "kwaba-entree:a": JSON.stringify({ expires_at: NOW - 1 }),
      "kwaba-entree:b": JSON.stringify({ expires_at: NOW }),
      "kwaba-entree:c": JSON.stringify({ expires_at: NOW + 1 }),
      kwaba_assistant_chauffeur_u1: JSON.stringify({ expires_at: NOW - 1 }),
    });
    forgetExpired(storage, NOW);
    expect([...storage.kept.keys()]).toEqual(["kwaba-entree:c"]);
  });

  it("leaves everything else alone: other keys, entries without an end, entries not sent yet", () => {
    const entries = {
      theme: "dark",
      other: JSON.stringify({ expires_at: 1 }),
      "kwaba-entree:old": JSON.stringify({ session: {} }),
      "kwaba-entree:unreadable": "{",
      "kwaba-entree:empty": "null",
      "kwaba-entree-attente:a": JSON.stringify([{ attempt: "1" }]),
    };
    const storage = storageWith(entries);
    forgetExpired(storage, NOW);
    expect(Object.fromEntries(storage.kept)).toEqual(entries);
  });
});

describe("forgetDrafts", () => {
  it("removes the drafts of every account, and only them", () => {
    const storage = storageWith({ kwaba_assistant_chauffeur_u1: "{}", kwaba_assistant_vehicule_u2: "{}", "kwaba-entree:a": "{}" });
    forgetDrafts(storage);
    expect([...storage.kept.keys()]).toEqual(["kwaba-entree:a"]);
  });
});
