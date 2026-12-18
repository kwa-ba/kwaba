import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  // tsconfig keeps JSX for Next.js ("preserve"): the tests of components compile it themselves
  oxc: { jsx: { runtime: "automatic" } },
});
