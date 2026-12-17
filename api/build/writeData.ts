// Usage: pnpm run package-data <out dir>

import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { DataPackager, sortKeys } from "./packageData.ts";

const outDir = process.argv[2];
if (!outDir) {
  console.error("Usage: pnpm run package-data <out dir>");
  process.exit(1);
}

const files = new DataPackager(
  path.join(import.meta.dirname, "../.."),
).package();

rmSync(outDir, { recursive: true, force: true });
for (const [file, data] of Object.entries(files)) {
  const out = path.join(outDir, file);
  mkdirSync(path.dirname(out), { recursive: true });
  writeFileSync(out, JSON.stringify(sortKeys(data)));
}

console.log(`Wrote ${Object.keys(files).length} files to ${outDir}`);
