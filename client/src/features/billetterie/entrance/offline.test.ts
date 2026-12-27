import { describe, expect, it } from "vitest";
import { codeKey, countsWith, type KeptPass, readAlone, type Recorded, searchAlone, type Stored } from "./offline";

const pass = (id: string, code: string, more: Partial<KeptPass> = {}): Promise<KeptPass> => codeKey(code).then((key) => ({
  id, key, moment_id: "soir", cancelled: false, honour: false, number: `KB-${id}`, holder: "Famille Agbéko", label: "Invitation", places: 4, entered: 0, left: 4, table: 2, escort: false, phone_end: "123", ...more,
}));
const at = new Date("2027-07-10T18:00:00Z");

async function kept(...more: Partial<KeptPass>[]): Promise<Stored> {
  const passes = [await pass("a", "code-a"), await pass("b", "code-b", { places: 1, left: 1, holder: "Yao" }), ...(await Promise.all(more.map((m, i) => pass(`x${i}`, `code-x${i}`, m))))];
  return {
    at: at.toISOString(), list: { passes: [...passes, { id: "h", key: await codeKey("code-h"), moment_id: "soir", honour: true, cancelled: false }], retired: [{ key: await codeKey("ancien"), pass_id: "a" }] },
    session: { status: "authorized", number: "1", label: "Accueil 1", person: "Kodjo", event: "Mariage", invited: true, role: "reception", is_main: true, moments: [{ id: "soir", name: "Réception", starts_at: "", ends_at: "", entered: 10, expected: 20 }] },
  };
}
const scan = (code: string) => ({ kind: "code" as const, code, attempt: `essai-${code}` });

describe("entrance without network", () => {
  it("lets one person in once, then says when", async () => {
    const list = await kept();
    const first = await readAlone(list, [], "soir", scan("code-b"), at);
    expect(first.reading).toMatchObject({ result: "entered", entry: { count: 1, offline: true }, counts: { entered: 11, expected: 19 } });
    const again = await readAlone(list, [first.recorded!], "soir", scan("code-b"), at);
    expect(again.recorded).toBeNull();
    expect(again.reading).toMatchObject({ result: "used", before: [{ count: 1, at: at.toISOString(), device: "Accueil 1" }] });
  });

  it("counts a family that comes in several times, never beyond its places", async () => {
    const list = await kept();
    const asked = await readAlone(list, [], "soir", scan("code-a"), at);
    expect(asked.reading).toMatchObject({ result: "choose", pass: { left: 4 } });
    const three = await readAlone(list, [], "soir", { kind: "enter", pass: asked.reading.pass!, count: 3, how: "code", attempt: "1" }, at);
    expect(three.reading.pass?.left).toBe(1);
    const two = await readAlone(list, [three.recorded!], "soir", { kind: "enter", pass: asked.reading.pass!, count: 2, how: "code", attempt: "2" }, at);
    expect(two.recorded).toBeNull();
  });

  it("refuses unknown, replaced, cancelled codes and another moment", async () => {
    const list = await kept({ cancelled: true }, { moment_id: "matin" });
    const results = await Promise.all(["autre", "ancien", "code-x0", "code-x1"].map(async (c) => (await readAlone(list, [], "soir", scan(c), at)).reading.result));
    expect(results).toEqual(["unknown", "cancelled", "cancelled", "other_moment"]);
  });

  it("only says to call the protocol for a guest of honour", async () => {
    expect((await readAlone(await kept(), [], "soir", scan("code-h"), at)).reading).toMatchObject({ result: "honour", pass: null });
  });

  it("finds a name without its accents, with the places left", async () => {
    const waiting: Recorded[] = [{ attempt: "1", pass_id: "a", moment_id: "soir", count: 3, how: "code", at: at.toISOString() }];
    expect(searchAlone(await kept(), waiting, "soir", "agbeko famille").map((p) => [p.holder, p.left])).toEqual([["Famille Agbéko", 1]]);
    expect(countsWith({ entered: 5, expected: 2 }, "soir", waiting)).toEqual({ entered: 8, expected: 0 });
  });
});
