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

More information on translating is in [TRANSLATING.md](docs/TRANSLATING.md).

### Editing data

Everything other than text is edited on GitHub. Fork the repo, edit or add a file in the right [directory](#directories), and [submit a pull request](https://github.com/lipu-linku/sona/compare). For example:

- To add a font, add a file to [`data/fonts/`](data/fonts/). Existing fonts there show the format.
- To edit a word's metadata, edit its file in [`data/words/`](data/words/).

New to GitHub? [We can help!](https://github.com/pona-la/.github/blob/main/help/README.md)

## Directories

### Editable

Each object (words, glyphs, fonts, etc.) has a single metadata file. It holds data that doesn't need translation, like creation date, author, and ku data, **as well as** the English text under the `[translations]` key. The English text should only be edited in Git when a new object is added.

- `data/`: the data itself
  - `collections.toml`: where each type of object and its translations live
  - `taplo.toml`: schema rules for validating the data
  - `words/[id].toml`: words
  - `glyphs/[id].toml`: sitelen pona glyphs
  - `luka_pona/signs/[id].toml` and `luka_pona/fingerspelling/[id].toml`: Luka Pona signs
  - `fonts/[id].toml` and `data/languages/[id].toml`: fonts and languages (not translated)
  - `kemeka/[keyword].toml`: lipu Kemeka entries, imported from its source CSV files
- `api/src/lib/v2`: Zod schemas for each type of data in this repo

### Automated

- `data/translations/*.csv`: Translations from NocoDB for every language **except** English.
- `api/generated/v2`: Generated JSON schemas for each TOML file in the repo.

## Development

### Validation

Install package managers:
* [uv](https://docs.astral.sh/uv/) for Python;
* [pnpm](https://pnpm.io/) for TypeScript;

Install dependencies:
* `pnpm --dir api install --frozen-lockfile`
* `uv --directory scripts sync`

Validate all schemas and data with `./scripts/validate.sh`.

### NocoDB sync

Run scripts from the repository root using `uv run --locked scripts/<script>.py`. The NocoDB scripts require `NOCODB_URL`, `NOCODB_TOKEN`, and `NOCODB_BASE_ID`.

- `uv run --locked scripts/nocodb_push.py` adds and removes NocoDB rows and keeps usage categories in line without changing existing text.
- `uv run --locked scripts/nocodb_pull.py` writes English and translations from NocoDB into the repo and marks translations of changed English as stale.
- `uv run --locked scripts/validate_english.py <base commit>` checks that existing English text has not changed.

## Changes

See [CHANGELOG.md](docs/CHANGELOG.md).

## License

sona Linku is licensed under [CC-BY-SA-4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.en).
