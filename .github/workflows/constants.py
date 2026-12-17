from pathlib import Path
from typing import Final, Literal, NotRequired, TypedDict

import tomlkit

DATA_FOLDER: Final[str] = "metadata"
TRANSLATIONS_FOLDER: Final[str] = "translations"
LANG_DIR = Path("languages/metadata")
REPO_ROOT = Path(__file__).resolve().parents[2]

# English doesn't have a folder under translations and the
# values are stored alongside their metadata
# this makes it easier to add new words since only a single file
# needs to be added
SOURCE_LANG: Final[str] = "en"

LIST_FIELDS: Final[set[str]] = {"names"}


class Refs(TypedDict):
    key: str
    to: list[str]
    required: bool  # whether the key is required
    nonempty: bool  # whether the key must have a member


class DataToPackage(TypedDict):
    input: str
    output: str
    sandbox_output: NotRequired[str]
    type: Literal["data", "locales"]
    schema: NotRequired[str]
    translations: NotRequired[str]
    # the data key whose inline [translations] hold the English source in a locale
    source: NotRequired[str]
    refs: NotRequired[list[Refs]]

    translation_fields: NotRequired[list[str]]
    nocodb_table: NotRequired[str]


DATA: dict[str, DataToPackage] = tomlkit.parse(
    (REPO_ROOT / "collections.toml").read_text(encoding="utf-8")
).unwrap()
