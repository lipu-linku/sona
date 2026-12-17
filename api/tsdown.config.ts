import { defineConfig } from "tsdown";

export default defineConfig({
  entry: "./src/lib/**/*.ts",
  root: "./src",
  deps: { neverBundle: ["virtual:sona"] },
});
