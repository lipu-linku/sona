import type {
  Fingerspelling,
  Font,
  Fonts,
  Language,
  Languages,
  LocalizedFingerspellingSign,
  LocalizedSign,
  LocalizedWord,
  Signs,
  Words,
} from "./index";
import { client } from "./client";
import type { ClientResponse } from "hono/client";
import type { Equal, Expect } from "hono/utils/types";
import type { ZodSafeParseError } from "zod/v4";

type ResponseType<F> = F extends { $get: (...args: any[]) => Promise<ClientResponse<infer O>> }
  ? O
  : never;
type ClientType = ReturnType<typeof client>;
type LangError = ZodSafeParseError<{ lang?: string }>;
type Result<T, Param extends string> =
  | { ok: true; data: T }
  | { ok: false; message: string }
  | ZodSafeParseError<Record<Param, string>>;

export type WordsTest = Expect<Equal<ResponseType<ClientType["v1"]["words"]>, Words | LangError>>;
export type WordTest = Expect<
  Equal<ResponseType<ClientType["v1"]["words"][":word"]>, Result<LocalizedWord, "word"> | LangError>
>;

export type SignsTest = Expect<
  Equal<ResponseType<ClientType["v1"]["luka_pona"]["signs"]>, Signs | LangError>
>;
export type SignTest = Expect<
  Equal<
    ResponseType<ClientType["v1"]["luka_pona"]["signs"][":sign"]>,
    Result<LocalizedSign, "sign"> | LangError
  >
>;

export type FingerspellingsTest = Expect<
  Equal<ResponseType<ClientType["v1"]["luka_pona"]["fingerspelling"]>, Fingerspelling | LangError>
>;
export type FingerspellingTest = Expect<
  Equal<
    ResponseType<ClientType["v1"]["luka_pona"]["fingerspelling"][":sign"]>,
    Result<LocalizedFingerspellingSign, "sign"> | LangError
  >
>;

export type SandboxTest = Expect<
  Equal<ResponseType<ClientType["v1"]["sandbox"]>, Words | LangError>
>;

export type FontsTest = Expect<Equal<ResponseType<ClientType["v1"]["fonts"]>, Fonts>>;
export type FontTest = Expect<
  Equal<ResponseType<ClientType["v1"]["fonts"][":font"]>, Result<Font, "font">>
>;

export type LanguagesTest = Expect<Equal<ResponseType<ClientType["v1"]["languages"]>, Languages>>;
export type LanguageTest = Expect<
  Equal<ResponseType<ClientType["v1"]["languages"][":language"]>, Result<Language, "language">>
>;
