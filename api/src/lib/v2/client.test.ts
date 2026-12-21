import type { ClientResponse } from "hono/client";
import type { Equal, Expect } from "hono/utils/types";
import type { ZodSafeParseError } from "zod/v4";
import { client } from "./client";
import type {
  Fingerspelling,
  Fingerspellings,
  Font,
  Fonts,
  Glyph,
  Glyphs,
  Kemeka,
  KemekaEntry,
  Language,
  Languages,
  Sign,
  Signs,
  Word,
  Words,
} from "./index";

type ResponseType<F> = F extends {
  $get: (...args: any[]) => Promise<ClientResponse<infer O>>;
}
  ? O
  : never;
type ClientType = ReturnType<typeof client>;
type LangError = ZodSafeParseError<{ lang?: string }>;
type Result<T, Param extends string> =
  | { success: true; data: T }
  | { success: false; message: string }
  | ZodSafeParseError<Record<Param, string>>;

export type KemekaTest = Expect<Equal<ResponseType<ClientType["v2"]["kemeka"]>, Kemeka>>;
export type KemekaEntryTest = Expect<
  Equal<ResponseType<ClientType["v2"]["kemeka"][":keyword"]>, Result<KemekaEntry, "keyword">>
>;

export type WordsTest = Expect<Equal<ResponseType<ClientType["v2"]["words"]>, Words | LangError>>;
export type WordTest = Expect<
  Equal<ResponseType<ClientType["v2"]["words"][":word"]>, Result<Word, "word"> | LangError>
>;

export type GlyphsTest = Expect<
  Equal<ResponseType<ClientType["v2"]["glyphs"]>, Glyphs | LangError>
>;
export type GlyphTest = Expect<
  Equal<ResponseType<ClientType["v2"]["glyphs"][":glyph"]>, Result<Glyph, "glyph"> | LangError>
>;

export type SignsTest = Expect<
  Equal<ResponseType<ClientType["v2"]["luka_pona"]["signs"]>, Signs | LangError>
>;
export type SignTest = Expect<
  Equal<
    ResponseType<ClientType["v2"]["luka_pona"]["signs"][":sign"]>,
    Result<Sign, "sign"> | LangError
  >
>;

export type FingerspellingsTest = Expect<
  Equal<ResponseType<ClientType["v2"]["luka_pona"]["fingerspellings"]>, Fingerspellings | LangError>
>;
export type FingerspellingTest = Expect<
  Equal<
    ResponseType<ClientType["v2"]["luka_pona"]["fingerspellings"][":fingerspelling"]>,
    Result<Fingerspelling, "fingerspelling"> | LangError
  >
>;

export type SandboxWordsTest = Expect<
  Equal<ResponseType<ClientType["v2"]["sandbox"]["words"]>, Words | LangError>
>;
export type SandboxWordTest = Expect<
  Equal<
    ResponseType<ClientType["v2"]["sandbox"]["words"][":word"]>,
    Result<Word, "word"> | LangError
  >
>;
export type SandboxGlyphsTest = Expect<
  Equal<ResponseType<ClientType["v2"]["sandbox"]["glyphs"]>, Glyphs | LangError>
>;
export type SandboxGlyphTest = Expect<
  Equal<
    ResponseType<ClientType["v2"]["sandbox"]["glyphs"][":glyph"]>,
    Result<Glyph, "glyph"> | LangError
  >
>;

export type FontsTest = Expect<Equal<ResponseType<ClientType["v2"]["fonts"]>, Fonts>>;
export type FontTest = Expect<
  Equal<ResponseType<ClientType["v2"]["fonts"][":font"]>, Result<Font, "font">>
>;

export type LanguagesTest = Expect<Equal<ResponseType<ClientType["v2"]["languages"]>, Languages>>;
export type LanguageTest = Expect<
  Equal<ResponseType<ClientType["v2"]["languages"][":language"]>, Result<Language, "language">>
>;
