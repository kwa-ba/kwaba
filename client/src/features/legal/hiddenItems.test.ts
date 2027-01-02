import { describe, expect, it } from "vitest";
import { withoutItemsAbout } from "./hiddenItems";
import type { Block, Inline } from "./types";

const ipdcp: Inline = { type: "variable", name: "company.ipdcp" };
const address: Inline[] = [{ type: "text", value: "Siège" }];

describe("withoutItemsAbout", () => {
  it("hides the list items about an empty variable, even in bold, and keeps the others", () => {
    const blocks: Block[] = [{ type: "list", items: [address, [ipdcp], [{ type: "bold", content: [ipdcp] }]] }];
    expect(withoutItemsAbout(blocks, ["company.ipdcp"])).toEqual([{ type: "list", items: [address] }]);
  });

  it("removes a list left without items, never a paragraph", () => {
    const paragraph: Block = { type: "paragraph", content: [ipdcp] };
    expect(withoutItemsAbout([{ type: "list", items: [[ipdcp]] }, paragraph], ["company.ipdcp"])).toEqual([paragraph]);
  });
});
