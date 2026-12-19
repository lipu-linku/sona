import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite";
import { sona } from "./build/sona.ts";

export default defineConfig({
  plugins: [sona(), cloudflare()],
});
