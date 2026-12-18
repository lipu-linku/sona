import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { parse as parseCsv } from "csv-parse/sync";
import { parse as parseToml } from "smol-toml";
import type { Packaged } from "../src/server/v2/data.ts";

/** See collections.toml. */
type Collection = { input: string; translations?: string };

const CSV_HEADER = "language,id,field,text";

export class DataPackager {
  readonly root: string;
  readonly collectionsFile: string;
  #cache = new Map<string, any>();

  constructor(root: string) {
    this.root = path.resolve(root);
    this.collectionsFile = path.join(this.root, "collections.toml");
  }

  invalidate(file: string) {
    this.#cache.delete(path.resolve(file));
  }

  collections(): Record<string, Collection> {
    return this.#read(this.collectionsFile);
  }

  /** Input directories and translation files. */
  inputs(): string[] {
    return Object.values(this.collections()).flatMap((collection) =>
      [collection.input, collection.translations ?? []]
        .flat()
        .map((p) => path.join(this.root, p)),
    );
  }

  package(): Packaged {
    const out: Packaged = {};
    for (const [name, collection] of Object.entries(this.collections())) {
      const dir = path.join(this.root, collection.input);
      const objects: Packaged[string]["objects"] = {};
      const ids = readdirSync(dir)
        .filter((file) => file.endsWith(".toml"))
        .map((file) => path.basename(file, ".toml"));
      for (const id of ids.sort()) {
        objects[id] = this.#read(path.join(dir, `${id}.toml`));
      }
      out[name] = {
        objects,
        translations: collection.translations
          ? this.#readTranslations(collection.translations)
          : {},
      };
    }
    return out;
  }

  #readTranslations(file: string): Packaged[string]["translations"] {
    const [header, ...rows] = this.#read(path.join(this.root, file)) as string[][];
    if (header?.join() !== CSV_HEADER) {
      throw new Error(`${file} should start with ${CSV_HEADER}`);
    }
    const out: Packaged[string]["translations"] = {};
    for (const [lang, id, field, text] of rows) {
      ((out[lang!] ??= {})[id!] ??= []).push([field!, text!]);
    }
    return out;
  }

  #read(file: string): any {
    let data = this.#cache.get(file);
    if (!data) {
      try {
        const text = readFileSync(file, "utf-8");
        data = file.endsWith(".csv") ? parseCsv(text) : parseToml(text);
      } catch (e) {
        throw new Error(`Could not read ${path.relative(this.root, file)}`, {
          cause: e,
        });
      }
      this.#cache.set(file, data);
    }
    return data;
  }
}
