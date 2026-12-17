import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { parse } from "smol-toml";

type Json = Record<string, any>;

export type Collection = {
  input: string;
  output: string;
  sandbox_output?: string;
  type: "data" | "locales";
  /** for locales, the collection whose inline `translations` hold the English text. */
  source?: string;
};

const SOURCE_LANG = "en";
const PARAM = /\{(\w+)\}/g;

export class DataPackager {
  readonly root: string;
  readonly collectionsFile: string;
  #cache = new Map<string, Json>();

  constructor(root: string) {
    this.root = path.resolve(root);
    this.collectionsFile = path.join(this.root, "collections.toml");
  }

  invalidate(file: string) {
    this.#cache.delete(path.resolve(file));
  }

  collections(): Record<string, Collection> {
    return this.#read(this.collectionsFile) as Record<string, Collection>;
  }

  inputDirs(): string[] {
    const dirs = Object.values(this.collections()).map((collection) => {
      const fixed = collection.input.split(/\{/)[0]!;
      return path.join(this.root, fixed.slice(0, fixed.lastIndexOf("/") + 1));
    });
    return [...new Set(dirs)];
  }

  package(): Record<string, Json> {
    const collections = this.collections();
    const out: Record<string, Json> = {};

    for (const [name, collection] of Object.entries(collections)) {
      if (collection.type === "data") {
        this.#packageData(collection, out);
      } else {
        const source = collection.source && collections[collection.source];
        if (!source) {
          throw new Error(
            `Locale collection ${name} has no valid source: ${collection.source}`,
          );
        }
        this.#packageLocales(name, collection, source, out);
      }
    }

    return out;
  }

  #packageData(collection: Collection, out: Record<string, Json>) {
    const data = this.#fetchData(collection);
    if (!collection.sandbox_output) {
      out[collection.output] = data;
      return;
    }
    const [main, sandbox] = splitSandbox(data, sandboxIds(data));
    out[collection.output] = main;
    out[collection.sandbox_output] = sandbox;
  }

  #packageLocales(
    name: string,
    collection: Collection,
    source: Collection,
    out: Record<string, Json>,
  ) {
    const locales = this.#fetchLocales(collection);
    const sourceData = this.#fetchData(source);
    const english = mapValues(sourceData, (object, id) => {
      if (!isObject(object.translations)) {
        throw new Error(`${source.input}: ${id} has no [translations] table`);
      }
      return object.translations;
    });
    locales[SOURCE_LANG] = {};

    const sandbox = sandboxIds(sourceData);
    const param = boundParam(collection.input, collection.output);
    for (const [group, translations] of Object.entries(locales)) {
      const merged = mapValues(english, (en, id) =>
        withFallback(en, translations[id] ?? {}),
      );
      const [mainPart, sandboxPart] = splitSandbox(merged, sandbox);
      out[substitute(collection.output, param, group)] = mainPart;
      if (collection.sandbox_output) {
        out[substitute(collection.sandbox_output, param, group)] = sandboxPart;
      } else if (Object.keys(sandboxPart).length > 0) {
        throw new Error(`${name} has sandbox data but no sandbox_output`);
      }
    }
  }

  /** `{ [id]: file contents }` */
  #fetchData(collection: Collection): Record<string, Json> {
    const key = unboundParam(collection.input, collection.output);
    const data: Record<string, Json> = {};
    for (const { file, values } of this.#findFiles(collection.input)) {
      data[values[key]!] = this.#read(file);
    }
    return data;
  }

  /** `{ [langcode]: { [object id]: { [field]: value } } }` */
  #fetchLocales(collection: Collection): Record<string, Record<string, Json>> {
    const key = unboundParam(collection.input, collection.output);
    const data: Record<string, Record<string, Json>> = {};
    for (const { file, values } of this.#findFiles(collection.input)) {
      const { [key]: field, ...rest } = values;
      const group = Object.values(rest)[0]!;
      for (const [id, value] of Object.entries(this.#read(file))) {
        ((data[group] ??= {})[id] ??= {})[field!] = value;
      }
    }
    return data;
  }

  #read(file: string): Json {
    let data = this.#cache.get(file);
    if (!data) {
      try {
        data = parse(readFileSync(file, "utf-8"));
      } catch (e) {
        throw new Error(`Could not read ${path.relative(this.root, file)}`, {
          cause: e,
        });
      }
      this.#cache.set(file, data);
    }
    return data;
  }

  #findFiles(
    pattern: string,
  ): { file: string; values: Record<string, string> }[] {
    const segments = pattern.split("/").map(segmentRegex);
    const found: { file: string; values: Record<string, string> }[] = [];

    const walk = (
      dir: string,
      depth: number,
      values: Record<string, string>,
    ) => {
      if (!existsSync(dir)) return;
      const last = depth === segments.length - 1;
      for (const entry of readdirSync(dir, { withFileTypes: true })) {
        if (last ? !entry.isFile() : !entry.isDirectory()) continue;
        const match = segments[depth]!.exec(entry.name);
        if (!match) continue;
        const next = { ...values, ...match.groups };
        const file = path.join(dir, entry.name);
        if (last) found.push({ file, values: next });
        else walk(file, depth + 1, next);
      }
    };

    walk(this.root, 0, {});
    return found;
  }
}

export function sortKeys(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortKeys);
  if (!isObject(value)) return value;
  return Object.fromEntries(
    Object.keys(value)
      .sort()
      .map((key) => [key, sortKeys(value[key])]),
  );
}

function segmentRegex(segment: string): RegExp {
  const source = segment
    .split(/(\{\w+\})/)
    .map((part) =>
      /^\{\w+\}$/.test(part)
        ? `(?<${part.slice(1, -1)}>.+)`
        : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
    )
    .join("");
  return new RegExp(`^${source}$`);
}

const params = (pattern: string) =>
  new Set([...pattern.matchAll(PARAM)].map((m) => m[1]!));

/** param in `input` that `output` doesn't have becomes a key */
function unboundParam(input: string, output: string): string {
  const outParams = params(output);
  return onlyOne(
    [...params(input)].filter((p) => !outParams.has(p)),
    input,
    output,
  );
}

/** param in both `input` and `output` means it gets its own file */
function boundParam(input: string, output: string): string {
  const outParams = params(output);
  return onlyOne(
    [...params(input)].filter((p) => outParams.has(p)),
    input,
    output,
  );
}

function onlyOne(found: string[], input: string, output: string): string {
  if (found.length !== 1) {
    throw new Error(
      `Expected exactly one matching param in ${input} and ${output}, got [${found}]`,
    );
  }
  return found[0]!;
}

const substitute = (template: string, param: string, value: string) =>
  template.replaceAll(`{${param}}`, value);

const isObject = (value: unknown): value is Json =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const mapValues = <T, U>(
  o: Record<string, T>,
  f: (value: T, key: string) => U,
) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, f(v, k)]));

const sandboxIds = (data: Record<string, Json>) =>
  new Set(
    Object.keys(data).filter((id) => data[id]!.usage_category === "sandbox"),
  );

function splitSandbox(data: Record<string, Json>, ids: Set<string>) {
  const main: Record<string, Json> = {};
  const sandbox: Record<string, Json> = {};
  for (const [id, value] of Object.entries(data)) {
    (ids.has(id) ? sandbox : main)[id] = value;
  }
  return [main, sandbox] as const;
}

function withFallback(english: Json, translation: Json): Json {
  const merged = { ...english };
  for (const [field, value] of Object.entries(translation)) {
    merged[field] =
      isObject(value) && isObject(english[field])
        ? { ...english[field], ...value }
        : value;
  }
  return merged;
}
