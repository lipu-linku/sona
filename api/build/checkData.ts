// Usage: pnpm run check-data

import path from "node:path";
import { z } from "zod/v4";
import { endpoints, localize, type Endpoint } from "../src/server/v2/data.ts";
import { DataPackager } from "./packageData.ts";

const data = new DataPackager(
  path.join(import.meta.dirname, "../.."),
).package();
const langs = Object.keys(data.languages!.objects);

let failed = 0;
for (const endpoint of Object.keys(endpoints) as Endpoint[]) {
  for (const lang of langs) {
    const result = await endpoints[endpoint].schema.safeParseAsync(
      localize(data, endpoint, lang),
    );
    if (!result.success) {
      failed++;
      console.error(
        `${endpoint} (${lang}):\n${z.prettifyError(result.error)}\n`,
      );
    }
  }
}

if (failed) {
  console.error(`${failed} endpoint(s) have invalid data`);
  process.exit(1);
}
console.log(
  `Checked ${Object.keys(endpoints).length} endpoints in ${langs.length} languages`,
);
