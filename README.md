# sona Linku: Toki Pona dataset

**sona Linku** is a collaborative, open dataset for Toki Pona words, Sitelen Pona glyphs and fonts, and Luka Pona signs. It's used by the dictionaries [linku.la](https://linku.la/) and [nimi.li](https://nimi.li/), the [wiki about Toki Pona](https://sona.pona.la/), the [Linku Discord bot](https://github.com/lipu-linku/ilo/), and more. Data is served by the [sona API](api/README.md) at https://api.linku.la/.

sona is the successor of [jasima](https://github.com/lipu-linku/jasima). The old jasima data is still [available here](https://linku.la/jasima/data.json), but it is no longer updated.

## Contributing

This is a collaborative project brought to you by the Toki Pona community.

<div align="center">
  <a href="https://github.com/lipu-linku/sona/graphs/contributors">
    <img src="https://contrib.rocks/image?columns=9&max=27&repo=lipu-linku/sona" />
  </a>
</div>

Your help is welcome! Feel free to submit pull requests if you find anything that needs improvement. You can also join the Discord and talk to the maintainers!

<div align="center">
  <a href="https://discord.gg/A3ZPqnHHsy">
    <img src="https://raw.githubusercontent.com/pona-la/.github/refs/heads/main/assets/pali-pona-badge.svg">
  </a>
</div>

### Translating and editing text

All text, including definitions, etymologies, commentary, and glyph names, is edited in NocoDB. We are always open to translations in new languages, or anyone willing to help us review and edit existing translations! Ask a maintainer in the [Discord server](https://discord.gg/A3ZPqnHHsy) for access.

More information on translating is in [TRANSLATING.md](TRANSLATING.md).

### Editing data

Everything other than text is edited on GitHub. Fork the repo, edit or add a file in the right [directory](#directories), and [submit a pull request](https://github.com/lipu-linku/sona/compare). For example:

- To add a font, add a file to [`fonts/metadata/`](fonts/metadata/). Existing fonts there show the format.
- To edit a word's metadata, edit its file in [`words/metadata/`](words/metadata/).

New to GitHub? [We can help!](https://github.com/pona-la/.github/blob/main/help/README.md)

## Directories

### Editable

Each object (words, glyphs, fonts, etc.) has a single metadata file. It holds data that doesn't need translation, like creation date, author, and ku data, **as well as** the English text under the `[translations]` key. The English text should only be edited in Git when a new object is added.

- `collections.toml`: where each type of object lives and how the API packages it into JSON
- `words/metadata/[id].toml`: words
- `glyphs/metadata/[id].toml`: sitelen pona glyphs
- `luka_pona/signs/metadata/[id].toml` and `luka_pona/fingerspelling/metadata/[id].toml`: Luka Pona signs
- `fonts/metadata/[id].toml` and `languages/metadata/[id].toml`: fonts and languages (not translated)
- `api/src/lib/v2`: Zod schemas for each type of data in this repo

### Automated

- `*/translations/[langcode]/[field].toml`: translations from NocoDB for every language **except** English, written by `nocodb_pull.py`. Only translated strings are listed; the rest fall back to English.
- `api/generated/v2`: Generated JSON schemas for each TOML file in the repo.

## Development

### Validation

These are the checks CI runs. Each one will only produce changes if its inputs are changed.

1. In `./api`, `pnpm run generate` makes JSON schemas from the Zod schemas.
2. In `./`, `pnpm dlx @taplo/cli check` type checks all TOML files using aforementioned JSON schemas.
3. In `./`, `python ./.github/workflows/validate_refs.py` checks that references between types are valid.
4. In `./api`, `pnpm run package-data ../.packaged` packages all TOML data to JSON, as the API does when it builds.
5. In `./api`, `bash ../.github/workflows/validate_generated_json.sh ../.packaged` checks the types of all JSON files.

You can run them all at once like so:

```sh
cd api && pnpm run generate && cd .. && pnpm dlx @taplo/cli check && python ./.github/workflows/validate_refs.py && cd api && pnpm run package-data ../.packaged && bash ../.github/workflows/validate_generated_json.sh ../.packaged
```

### NocoDB sync

These scripts need `NOCODB_URL`, `NOCODB_TOKEN` and `NOCODB_BASE_ID` environment variables and should be run in `./`.

- `python ./.github/workflows/nocodb_push.py` adds rows to NocoDB for new objects, seeded with their English and translations. It also keeps `usage_category` in line and removes rows of deleted objects. It never changes text in NocoDB.
- `python ./.github/workflows/nocodb_pull.py` writes English and translations from NocoDB into the repo. If any English text changed, it also marks translations as stale in NocoDB.
- `python ./.github/workflows/validate_english.py <base commit>` fails if the English of existing objects changed since the base commit.

### Helpers

- `python ./.github/workflows/update_schemas.py` corrects the schema line of any type checked TOML file.

## Changes

See [CHANGELOG.md](CHANGELOG.md).

## License

sona Linku is licensed under [CC-BY-SA-4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.en).
