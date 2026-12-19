import { defineConfig } from "cf/config";
import * as entrypoint from "./src/server/index.ts" with { type: "cf-worker" };

export default defineConfig({
  worker: {
    name: "sona-api",
    compatibilityDate: "2026-12-16",
    compatibilityFlags: ["nodejs_compat"],
    entrypoint,
    observability: { enabled: true },
  },
});
