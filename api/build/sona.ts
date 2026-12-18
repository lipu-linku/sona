import path from "node:path";
import type { Plugin } from "vite";
import { DataPackager } from "./packageData.ts";

const MODULE_ID = "virtual:sona";
const RESOLVED_ID = "\0" + MODULE_ID;

export function sona(): Plugin {
  const packager = new DataPackager(path.join(import.meta.dirname, "../.."));

  return {
    name: "sona-data",

    resolveId(id) {
      if (id === MODULE_ID) return RESOLVED_ID;
    },

    load(id) {
      if (id !== RESOLVED_ID) return;
      const json = JSON.stringify(packager.package());
      return `export default JSON.parse(${JSON.stringify(json)});`;
    },

    configureServer(server) {
      server.watcher.add([packager.collectionsFile, ...packager.inputs()]);

      const onChange = (file: string) => {
        if (
          !/\.(toml|csv)$/.test(file) ||
          !file.startsWith(packager.root + path.sep)
        )
          return;
        if (file.startsWith(path.join(packager.root, "api") + path.sep)) return;
        packager.invalidate(file);

        for (const environment of Object.values(server.environments)) {
          const module = environment.moduleGraph.getModuleById(RESOLVED_ID);
          if (!module) continue;
          environment.moduleGraph.invalidateModule(module);
          environment.hot.send({ type: "full-reload" });
        }
      };

      server.watcher.on("add", onChange);
      server.watcher.on("change", onChange);
      server.watcher.on("unlink", onChange);
    },
  };
}
