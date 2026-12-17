from pathlib import Path
from typing import Callable, Final, Literal, NotRequired, TypedDict

DATA_FOLDER: Final[str] = "metadata"
TRANSLATIONS_FOLDER: Final[str] = "translations"
CURRENT_API_VERSION = "v2"
LANG_DIR = Path("languages/metadata")

# English doesn't have a folder under translations and the
# values are stored alongside their metadata
# this makes it easier to add new words since only a single file
# needs to be added
SOURCE_LANG: Final[str] = "en"

LIST_FIELDS: Final[set[str]] = {"names"}

Packager = Callable[[str, str, str], None]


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
    nocodb_sandbox_table: NotRequired[str]


DATA: dict[str, DataToPackage] = {
    "words": {
        "input": "words/metadata/{id}.toml",
        "output": "words.json",
        "sandbox_output": "sandbox/words.json",
        "type": "data",
        "schema": "word.json",
        "translations": "words_locale",
        "translation_fields": ["definition", "etymology", "commentary"],
        "nocodb_table": "words",
        "nocodb_sandbox_table": "sandbox_words",
        "refs": [
            {"key": "parent_id", "to": ["words"], "required": False, "nonempty": True},
            {"key": "see_also", "to": ["words"], "required": True, "nonempty": False},
            # note: non-sandbox words must also have at least one glyph
            {"key": "glyph_ids", "to": ["glyphs"], "required": True, "nonempty": False},
            {
                "key": "primary_glyph_id",
                "to": ["glyphs"],
                "required": False,
                "nonempty": True,
            },
        ],
    },
    "glyphs": {
        "input": "glyphs/metadata/{id}.toml",
        "output": "glyphs.json",
        "sandbox_output": "sandbox/glyphs.json",
        "type": "data",
        "schema": "glyph.json",
        "translations": "glyphs_locale",
        "translation_fields": ["names", "etymology", "commentary"],
        "nocodb_table": "glyphs",
        "nocodb_sandbox_table": "sandbox_glyphs",
        "refs": [
            {"key": "word_id", "to": ["words"], "required": True, "nonempty": True},
            {"key": "parent_id", "to": ["glyphs"], "required": False, "nonempty": True},
            {"key": "see_also", "to": ["glyphs"], "required": True, "nonempty": False},
        ],
    },
    "lp_signs": {
        "input": "luka_pona/signs/metadata/{id}.toml",
        "output": "luka_pona/signs.json",
        "type": "data",
        "schema": "sign.json",
        "translations": "lp_signs_locale",
        "translation_fields": [
            "icons",
            "parameters.handshape",
            "parameters.movement",
            "parameters.placement",
            "parameters.orientation",
        ],
        "nocodb_table": "signs",
        "refs": [],
    },
    "lp_fingerspelling": {
        "input": "luka_pona/fingerspelling/metadata/{id}.toml",
        "output": "luka_pona/fingerspellings.json",
        "type": "data",
        "schema": "fingerspelling.json",
        "translations": "lp_fingerspelling_locale",
        "translation_fields": [
            "parameters.handshape",
            "parameters.movement",
            "parameters.placement",
            "parameters.orientation",
        ],
        "nocodb_table": "fingerspellings",
        "refs": [],
    },
    "fonts": {
        "input": "fonts/metadata/{id}.toml",
        "output": "fonts.json",
        "type": "data",
        "schema": "font.json",
        # no translations so no data distinction or change between toml/json/api
    },
    "languages": {
        "input": "languages/metadata/{id}.toml",
        "output": "languages.json",
        "type": "data",
        "schema": "language.json",
    },
    ###
    ###
    ###
    "words_locale": {
        "input": "words/translations/{langcode}/{id}.toml",
        "output": "translations/{langcode}/words.json",
        "sandbox_output": "sandbox/translations/{langcode}/words.json",
        "type": "locales",
        "source": "words",
    },
    "glyphs_locale": {
        "input": "glyphs/translations/{langcode}/{id}.toml",
        "output": "translations/{langcode}/glyphs.json",
        "sandbox_output": "sandbox/translations/{langcode}/glyphs.json",
        "type": "locales",
        "source": "glyphs",
    },
    "lp_signs_locale": {
        "input": "luka_pona/signs/translations/{langcode}/{id}.toml",
        "output": "luka_pona/translations/{langcode}/signs.json",
        "type": "locales",
        "source": "lp_signs",
    },
    "lp_fingerspelling_locale": {
        "input": "luka_pona/fingerspelling/translations/{langcode}/{id}.toml",
        "output": "luka_pona/translations/{langcode}/fingerspellings.json",
        "type": "locales",
        "source": "lp_fingerspelling",
    },
}
