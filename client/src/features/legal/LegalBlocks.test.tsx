import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import LegalBlocks, { plainText } from "./LegalBlocks";
import type { Block } from "./types";

vi.mock("@/i18n/navigation", () => ({ Link: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

const text = (value: string) => ({ type: "text" as const, value });

describe("LegalBlocks", () => {
  it("shows a text as plain text, never as HTML", () => {
    const html = renderToStaticMarkup(<LegalBlocks blocks={[{ type: "paragraph", content: [text("<script>alert(1)</script>")] }]} variables={{}} />);
    expect(html).toBe("<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>");
  });

  it("replaces the variables by their value on the page", () => {
    const blocks: Block[] = [
      { type: "paragraph", content: [text("Frais : "), { type: "variable", name: "fees.traveller" }] },
      { type: "variable", name: "deposit_scale" },
    ];
    const html = renderToStaticMarkup(<LegalBlocks blocks={blocks} variables={{ "fees.traveller": "6 %", deposit_scale: <table /> }} />);
    expect(html).toBe("<p>Frais : 6 %</p><div><table></table></div>");
  });

  it("marks a variable the page does not know", () => {
    const html = renderToStaticMarkup(<LegalBlocks blocks={[{ type: "variable", name: "deposit_scale" }]} variables={{}} />);
    expect(html).toContain("{{ deposit_scale }}");
  });

  it("gives each article title its anchor, else its position", () => {
    const blocks: Block[] = [
      { type: "heading", level: 2, anchor: "objet", content: [text("1. Objet")] },
      { type: "heading", level: 2, anchor: null, content: [text("2. Prix")] },
    ];
    const html = renderToStaticMarkup(<LegalBlocks blocks={blocks} variables={{}} />);
    expect(html).toContain('id="objet"');
    expect(html).toContain('id="article-2"');
  });

  it("keeps links inside the site, and inert in the back-office preview", () => {
    const blocks: Block[] = [{ type: "paragraph", content: [{ type: "link", href: "/cgu", content: [text("CGU")] }] }];
    expect(renderToStaticMarkup(<LegalBlocks blocks={blocks} variables={{}} />)).toContain('<a href="/cgu"');
    expect(renderToStaticMarkup(<LegalBlocks blocks={blocks} variables={{}} preview />)).not.toContain("<a");
  });

  it("reads a title as plain text for the table of contents", () => {
    expect(plainText([text("6. "), { type: "bold", content: [text("Prix")] }])).toBe("6. Prix");
  });
});
