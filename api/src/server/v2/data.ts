import type { z } from "zod/v4";
import { Fingerspellings, Fonts, Glyphs, Kemeka, Languages, Signs, Words } from "../../lib/v2/";

type Json = Record<string, any>;

/** data/collections.toml */
export type Packaged = Record<
  string,
  {
    objects: Record<string, Json>;
    /** { [langcode]: { [object id]: [field, text][] } } */
    translations: Record<string, Record<string, [string, string][]>>;
  }
>;

export const endpoints = {
  words: { collection: "words", schema: Words },
  glyphs: { collection: "glyphs", schema: Glyphs },
  sandbox_words: { collection: "words", sandbox: true, schema: Words },
  sandbox_glyphs: { collection: "glyphs", sandbox: true, schema: Glyphs },
  signs: { collection: "lp_signs", schema: Signs },
  fingerspellings: { collection: "lp_fingerspelling", schema: Fingerspellings },
  fonts: { collection: "fonts", schema: Fonts },
  languages: { collection: "languages", schema: Languages },
  kemeka: { collection: "kemeka", schema: Kemeka },
} as const;

export type Endpoint = keyof typeof endpoints;
export type EndpointData<K extends Endpoint> = z.output<(typeof endpoints)[K]["schema"]>;

export function localize(data: Packaged, endpoint: Endpoint, langcode: string): Json {
  const config = endpoints[endpoint];
  const sandbox = "sandbox" in config;
  const { objects, translations } = data[config.collection]!;
  const rows = translations[langcode] ?? {};

  const out: Json = {};
  for (const [id, object] of Object.entries(objects)) {
    if ((object.usage_category === "sandbox") !== sandbox) continue;
    const translated = rows[id];
    if (!translated) {
      out[id] = object;
      continue;
    }
    const text = structuredClone(object.translations);
    for (const [field, value] of translated) setField(text, field, value);
    out[id] = { ...object, translations: text };
  }
  return out;
}

/** nested field handling, like "parameters.handshape" */
function setField(object: Json, field: string, text: string) {
  const keys = field.split(".");
  const leaf = keys.pop()!;
  for (const key of keys) object = object[key] ??= {};
  object[leaf] = Array.isArray(object[leaf]) ? text.split("\n") : text;
}
