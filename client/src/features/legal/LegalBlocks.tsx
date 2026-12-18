import { Fragment } from "react";
import { Link } from "@/i18n/navigation";
import type { Block, Inline, LegalVariables } from "./types";

interface RenderOptions {
  variables: LegalVariables;
  /** Back-office preview: links are shown but lead nowhere (the back-office is outside the site's languages). */
  preview?: boolean;
}

/** Id of an article title: its anchor, else its position (the table of contents uses the same). */
export function headingId(block: Extract<Block, { type: "heading" }>, index: number) {
  return block.anchor ?? `article-${index + 1}`;
}

/** Plain text of a title, for the table of contents. */
export function plainText(content: Inline[]): string {
  return content.map((node) => (node.type === "text" ? node.value : node.type === "variable" ? "" : plainText(node.content))).join("");
}

/** Blocks of a legal text, as React elements: the text is never injected as HTML. */
export default function LegalBlocks({ blocks, variables, preview = false }: { blocks: Block[] } & RenderOptions) {
  const articles = articleIndexes(blocks);
  return <>{blocks.map((block, i) => <Fragment key={i}>{renderBlock(block, articles[i], { variables, preview })}</Fragment>)}</>;
}

/** For each block, the position of the article it belongs to (-1 before the first article title). */
function articleIndexes(blocks: Block[]) {
  let article = -1;
  return blocks.map((block) => (block.type === "heading" && block.level === 2 ? ++article : article));
}

function renderBlock(block: Block, article: number, options: RenderOptions) {
  switch (block.type) {
    case "heading":
      return block.level === 2 ? (
        <h2 id={headingId(block, article)} className="font-heading font-bold text-xl text-dark mt-10 mb-3 scroll-mt-28">
          <Inlines nodes={block.content} {...options} />
        </h2>
      ) : (
        <h3 className="font-heading font-semibold text-lg text-dark mt-6 mb-2"><Inlines nodes={block.content} {...options} /></h3>
      );
    case "paragraph":
      return <p><Inlines nodes={block.content} {...options} /></p>;
    case "list":
      return (
        <ul className="list-disc pl-5 space-y-1">
          {block.items.map((item, i) => <li key={i}><Inlines nodes={item} {...options} /></li>)}
        </ul>
      );
    case "table":
      return (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            {block.header && (
              <thead>
                <tr className="border-b border-gray-100">
                  {block.header.map((cell, i) => <th key={i} className="text-left p-2 bg-gray-50 wrap-anywhere"><Inlines nodes={cell} {...options} /></th>)}
                </tr>
              </thead>
            )}
            <tbody>
              {block.rows.map((row, i) => (
                <tr key={i} className="border-b border-gray-100">
                  {row.map((cell, j) => <td key={j} className="p-2 align-top wrap-anywhere"><Inlines nodes={cell} {...options} /></td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case "variable":
      return <div><Variable name={block.name} variables={options.variables} /></div>;
  }
}

function Inlines({ nodes, variables, preview }: { nodes: Inline[] } & RenderOptions) {
  return (
    <>
      {nodes.map((node, i) => {
        switch (node.type) {
          case "text":
            return <Fragment key={i}>{node.value}</Fragment>;
          case "bold":
            return <strong key={i}><Inlines nodes={node.content} variables={variables} preview={preview} /></strong>;
          case "variable":
            return <Variable key={i} name={node.name} variables={variables} />;
          case "link": {
            const label = <Inlines nodes={node.content} variables={variables} preview={preview} />;
            if (preview) return <span key={i} className="text-brand underline" title={node.href}>{label}</span>;
            return node.href.startsWith("#")
              ? <a key={i} href={node.href} className="text-brand underline">{label}</a>
              : <Link key={i} href={node.href} className="text-brand underline">{label}</Link>;
          }
        }
      })}
    </>
  );
}

function Variable({ name, variables }: { name: string; variables: LegalVariables }) {
  if (name in variables) return <>{variables[name]}</>;
  return <mark className="bg-amber-100 text-amber-900 px-1 rounded-sm">{`{{ ${name} }}`}</mark>;
}
