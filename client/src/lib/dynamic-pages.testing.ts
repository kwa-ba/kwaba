import { readdirSync } from "node:fs";
import { join, relative } from "node:path";

const APP = join(__dirname, "..", "app");

/** Address seen by the visitor: without the (groups), nor the language, which has its own prefix. */
const addressOf = (folder: string) =>
  `/${relative(APP, folder).split(/[\\/]/).filter((part) => !part.startsWith("(") && part !== "[locale]").join("/")}`;

/** For the tests: every page of the site whose address has a parameter, as written in app/ (/contrat/[jeton]). */
export function dynamicPages(folder = APP): string[] {
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    if (!entry.isDirectory() || folder === APP && entry.name === "api") return [];
    const path = join(folder, entry.name);
    const here = entry.name.startsWith("[") && entry.name !== "[locale]" ? [addressOf(path)] : [];
    return [...here, ...dynamicPages(path)];
  });
}
