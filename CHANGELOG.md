# Changelog

## December 2026

### API

- The packaged JSON files in `api/src/raw/v2/` were removed from the repo. The API now reads the TOML and CSV data when it builds. If you fetched them from GitHub directly, use the API at https://api.linku.la/ instead.

### Repo

#### Data

- Sandbox data was merged back into the main directories (`words/metadata/`, `glyphs/metadata/`).
- Translation files no longer contain copies of the English text. Untranslated strings are left out, and the API falls back to English for them.
- `collections.toml` now describes where each type of object lives.
- Fonts and languages were moved out of their `metadata/` folders.
- Translations of each type are in a single `translations.csv` (`language,id,field,text`) instead of a TOML file per language and field.

#### Translations

- Translations moved from Crowdin to NocoDB. See [TRANSLATING.md](TRANSLATING.md).
- Text is pulled from NocoDB daily and merged automatically.

#### Supporting Scripts

- Added `nocodb_push.py` and `nocodb_pull.py` to sync text between the repo and NocoDB.
- Added `validate_english.py`, which fails if the English of existing objects changed.
- Removed `upsync_translations.py`, `fetch_langs.py`, `package_data.py`, and `crowdin.yml`.
- Replaced `validate_generated_json.sh` with `pnpm run check-data`.
- Removed `update_schemas.py`. `taplo.toml` can do the schema assignment per folder so we don't need it per file.

## Changes from v1 to v2

### API

#### General

- New endpoint `/v2/glyphs` which serves sitelen pona glyph metadata
- New endpoint `/v2/sandbox/glyphs` which serves sitelen pona sandbox glyph
  metadata
- New endpoint `/v2/sandbox/words` which serves toki pona word metadata, previously `/v1/sandbox`
- Languages may only be served one at a time via a single `lang` URL parameter

#### /v1/words -> /v2/words and /v1/sandbox -> /v2/sandbox/words

- Translation strings are now under `translations` -> `[field]` rather than
  `translations` -> `[langcode]` -> `[field]`
  - Key `translations` contains `definition`, `etymology`, `commentary`
  - Key `sp_etymology` moved to corresponding sitelen pona glyph
  - Root key `etymology` and translation key `etymology` merged into single
    translatable field `etymlogy` under `translations`
- Key `author_verbatim_source` renamed `author_source`
- Key `coined_year` renamed `creation_date`, and can be accurate to the day if
  known

- New keys `image` and `svg` which link to an image of the word's primary sitelen pona
- New key `glyph_ids` which refers to all glyphs above Sandbox that may represent
  this word
- New key `primary_glyph_id` which refers to the glyph in Linku most used to write
  this word, such as `akesi-2` for `akesi`
- New key `parent_id` which is the ID of a synonymous word, generally from the
  lesser to the more popular word; may optionally be used to merge or hide
  entries

- Referential fields such as `see_also` can no longer refer to sandbox data

#### /v2/glyphs and /v2/sandbox/glyphs

- Key `word` refers to the latin script word this glyph writes
- Key `word_id` refers to a corresponding word in Linku by its id, which is
  often (but not always) the same as `word`
- Key `usage_category` functions as in `/v1/words` and `/v2/words`
  - Though there are a handful of overrides, from sandbox to obscure or vice
    versa, depending on the parent word
- Key `primary` indicates whether a glyph is primarily used to write its word;
  must match that word's `primary_glyph_id` field
- Key `deprecated` indicates whether a glyph is considered deprecated by its creator
- Key `usage` functions as in `/v1/words` and `/v2/words`
- Key `translations` contains `etymology`, `commentary`, and an array `names`

### Repo

#### Metadata

- `api/raw` is now split into `v1` and `v2`, which have the respective packaged
  data from Linku taken from `words/`, `luka_pona/`, `fonts/`, `languages/`, and `glyphs/` for `v2`.
- `sandbox` is now nested as `sandbox/words` and `sandbox/glyphs`
- `languages` is now split among all languages rather than having a single file,
  for parity with other types

#### Types

- `src/lib` is now split into `v1` and `v2`, which have the respective type
  definitions for each API.
- `api/generated` is now split into `v1` and `v2`, which have the respective
  JSON schema type definitions for each API created from the type definitions in
  `src/lib`.

#### Supporting Scripts

- New and updated scripts all in `./.github/workflows/`
- `update_schemas.py`: Update the schemas of every outstanding toml data file so
  they can be properly checked by taplo
- `upsync_translations.py`: Sync keys from a source file to all translation
  files, overwriting empty keys and removing spare keys in the destination
- `validate_refs.py`: Check referential data in all data files to confirm
  correctness (e.g. main data sources do not refer to sandbox)
- `fetch_langs.py`: Now fetches individual language files

#### Other

- We are no longer updating data for `v1` of the Linku API, because the TOML files
  that make up our "database" have changed in an incompatible way.
- We are also no longer updating our type definitions for `v1` of the Linku API.
  These are still possible to update, though there is no longer any reason to.
  This means `src/lib/v1` and `api/generated/v1` will be static from now on.
