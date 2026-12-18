import tomllib
from pathlib import Path
from typing import Final, NotRequired, TypedDict

REPO_ROOT = Path(__file__).resolve().parents[2]

# English is stored inline under each object's [translations], so adding an object
# only takes a single file
SOURCE_LANG: Final[str] = "en"

LIST_FIELDS: Final[set[str]] = {"names"}


class Refs(TypedDict):
    key: str
    to: list[str]
    required: bool  # whether the key is required
    nonempty: bool  # whether the key must have a member


class DataToPackage(TypedDict):
    """See collections.toml."""

    input: str
    schema: NotRequired[str]
    refs: NotRequired[list[Refs]]

    translations: NotRequired[str]
    translation_fields: NotRequired[list[str]]
    nocodb_table: NotRequired[str]


DATA: dict[str, DataToPackage] = tomllib.loads(
    (REPO_ROOT / "collections.toml").read_text(encoding="utf-8")
)
