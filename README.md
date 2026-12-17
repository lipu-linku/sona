# sona Linku: Toki Pona dataset

This dataset provides information on Toki Pona words, Sitelen Pona glyphs and fonts, and LPSL signs. In use by dictionaries [linku.la](https://linku.la/), [nimi.li](https://nimi.li/), the [wiki about Toki Pona](https://sona.pona.la/), the [Linku discord bot](https://github.com/lipu-linku/ilo/), and more.

## Contributing

This is a collaborative project brought to you by the Toki Pona community.

<div align="center">
  <a href="https://github.com/lipu-linku/sona/graphs/contributors">
    <img src="https://contrib.rocks/image?columns=9&max=27&repo=lipu-linku/sona" />
  </a>
</div>

Your help is welcome! Feel free to submit pull requests if you find anything that needs improvement.

Want to help but you're [new to Github? We can help!](https://github.com/pona-la/.github/blob/main/help/README.md)

You can also join the Discord and talk to the maintainers!

<div align="center">
  <a href="https://discord.gg/A3ZPqnHHsy">
    <img src="https://raw.githubusercontent.com/pona-la/.github/refs/heads/main/assets/pali-pona-badge.svg">
  </a>
</div>

## Details

but steps for everyone, including pre-reqs of validation which will only produce changes if the inputs are changed, and will have static outputs otherwise

1. in `./api`, `pnpm run generate` (makes json schemas from zod schemas)
2. in `./`, `pnpm dlx @taplo/cli check` (type checks all toml files using aforementioned json schemas)
3. in `./`, `python ./.github/workflows/validate_refs.py` (checks that references between types are valid)
4. in `./api`, `pnpm run package-data ../.packaged` (packages all toml data to json, as the api does when it builds)
5. in `./api`, `bash ../.github/workflows/validate_generated_json.sh ../.packaged` (checks typing of all json files)

```
cd api && pnpm run generate && cd .. && pnpm dlx @taplo/cli check && python ./.github/workflows/validate_refs.py && cd api && pnpm run package-data ../.packaged && bash ../.github/workflows/validate_generated_json.sh ../.packaged
```

and separately there is

- in `./`, `python ./.github/workflows/nocodb_push.py` (add rows to NocoDB for new objects, seeded with their English and translations, keep `usage_category` in line, remove rows of deleted objects; never changes text in NocoDB)
- in `./`, `python ./.github/workflows/nocodb_pull.py` (write English and translations from NocoDB into the repo, and mark translations of changed English stale in NocoDB)
- in `./`, `python ./.github/workflows/validate_english.py <base commit>` (fail if English of existing objects changed since the base commit)

All text should be edited in NocoDB, including English text! A PR will fail if it tries to edit English text and isn't from a NocoDB pull.

The NocoDB scripts need `NOCODB_URL`, `NOCODB_TOKEN` and `NOCODB_BASE_ID`.

and then helpers:

- in `./`, `python ./.github/workflows/update_schemas.py` (correct the schema line of any type-checked tomls)

## Changes in API from v1 to v2

### General

- New endpoint `/v2/glyphs` which serves sitelen pona glyph metadata
- New endpoint `/v2/sandbox/glyphs` which serves sitelen pona sandbox glyph
  metadata
- New endpoint `/v2/sandbox/words` which serves toki pona word metadata, previously `/v1/sandbox`
- Languages may only be served one at a time via a single `lang` URL parameter

### /v1/words -> /v2/words and /v1/sandbox -> /v2/sandbox/words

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

### /v2/glyphs and /v2/sandbox/glyphs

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

## Changes in repo from v1 to v2

### Metadata

- `api/raw` is now split into `v1` and `v2`, which have the respective packaged
  data from Linku taken from `words/`, `luka_pona/`, `fonts/`, `languages/`, and `glyphs/` for `v2`.
- `sandbox` is now nested as `sandbox/words` and `sandbox/glyphs`
- `languages` is now split among all languages rather than having a single file,
  for parity with other types

### Types

- `src/lib` is now split into `v1` and `v2`, which have the respective type
  definitions for each API.
- `api/generated` is now split into `v1` and `v2`, which have the respective
  JSON schema type definitions for each API created from the type definitions in
  `src/lib`.

### Supporting Scripts

- New and updated scripts all in `./.github/workflows/`
- `update_schemas.py`: Update the schemas of every outstanding toml data file so
  they can be properly checked by taplo
- `upsync_translations.py`: Sync keys from a source file to all translation
  files, overwriting empty keys and removing spare keys in the destination
- `validate_refs.py`: Check referential data in all data files to confirm
  correctness (e.g. main data sources do not refer to sandbox)
- `fetch_langs.py`: Now fetches individual language files

### Other

- We are no longer updating data for `v1` of the Linku API, because the TOML files
  that make up our "database" have changed in an incompatible way.
- We are also no longer updating our type definitions for `v1` of the Linku API.
  These are still possible to update, though there is no longer any reason to.
  This means `src/lib/v1` and `api/generated/v1` will be static from now on.

## Overview

sona is a collaborative, open dataset for and by the toki pona community.
It is the successor of [jasima](https://github.com/lipu-linku/jasima), and aims to replace it.
If you are looking for the data from jasima, [see here](https://linku.la/jasima/data.json). Note it is no longer being updated.

## Directories

### Editable

Each object corresponds to a single metadata file. The metadata file contains data that does not require translation, like creation time, author, ku data, etc., **as well as** the English under the `[translations]` key.

All text, English included, should be edited in NocoDB. English should only be written in git when an object is added. Otherwise, the text should be edited in NocoDB.

- `words/metadata/[id].toml`: Words
- `glyphs/metadata/[id].toml`: sitelen pona glyphs
- `luka_pona/signs/metadata/[id].toml` and `luka_pona/fingerspelling/metadata/[id].toml`: Luka Pona signs
- `fonts/metadata/[id].toml`, `languages/metadata/[id].toml`: fonts and languages (not translated)
- `api/src/lib/v2`: Zod schemas for each type of data in this repo
- `collections.toml`: Describes where each type of object lives and how the API packages it into a JSON blob

### Automated

- `*/translations/[langcode]/[field].toml`: Translations from NocoDB for every language **except** English, written by `nocodb_pull.py`. Only translated strings are listed; the rest fall back to English.
- `api/generated/v2`: Generated descriptions of the expected format of each TOML file in the repo.

## Contributing

## Translating

We use NocoDB to edit translations. Ask a maintainer in the [Discord server](https://discord.gg/A3ZPqnHHsy) for access.

## Dictionary Data and Fonts

Contributing other kinds of metadata is simple:

To add new fonts to sona, please fork the repo, edit the [fonts.toml](/fonts.toml) file, and submit
a pull request. Examples of various existing fonts can be found in the file.

To edit information about Toki Pona words or Luka Pona signs, please fork the repo, edit the [words.toml](/words.toml) file, and [submit a pull request](https://github.com/lipu-linku/pull/new/)

## License

sona Linku is licensed under [CC-BY-SA-4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.en).
