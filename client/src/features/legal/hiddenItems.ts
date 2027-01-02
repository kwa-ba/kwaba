import type { Block, Inline } from "./types";

/** The blocks without the list items that use one of these variables (a number the company does not have yet). */
export function withoutItemsAbout(blocks: Block[], variables: string[]): Block[] {
  if (!variables.length) return blocks;
  return blocks
    .map((block) => (block.type === "list" ? { ...block, items: block.items.filter((item) => !uses(item, variables)) } : block))
    .filter((block) => block.type !== "list" || block.items.length > 0);
}

function uses(content: Inline[], variables: string[]): boolean {
  return content.some((node) => {
    if (node.type === "variable") return variables.includes(node.name);
    return node.type !== "text" && uses(node.content, variables);
  });
}
