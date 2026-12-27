"""The translated text in this repo and its statuses, shared by grist_push.py and grist_pull.py."""

from dataclasses import dataclass, field
from pathlib import Path

from constants import DATA, LIST_FIELDS, SOURCE_LANG
from utils import (
    fetch_data,
    get_field,
    load_languages,
    object_files,
    read_translations,
)

UNTRANSLATED = "untranslated"
TRANSLATED = "translated"
STALE = "stale"
APPROVED = "approved"
STATUSES = [UNTRANSLATED, TRANSLATED, STALE, APPROVED]


# converting between repo values and Grist cells


def to_cell(field: str, value) -> str:
    if value is None:
        return ""
    if field in LIST_FIELDS:
        return "\n".join(value)
    return str(value)


def from_cell(field: str, cell: str | None):
    cell = (cell or "").replace("\r\n", "\n").strip()
    if field in LIST_FIELDS:
        return [line.strip() for line in cell.split("\n") if line.strip()]
    return cell


# what the repo holds


@dataclass
class RepoObject:
    usage_category: str | None
    english: dict[str, object]  # field -> value
    translations: dict[str, dict[str, object]] = field(
        default_factory=dict
    )  # lang -> field -> value


@dataclass
class RepoCollection:
    key: str
    table: str
    translation_fields: list[str]
    has_usage_category: bool
    objects: dict[str, RepoObject]
    paths: dict[str, Path]  # object id -> metadata file

    def columns(self) -> dict[str, str]:
        """Translation field -> its column name in Grist."""
        columns = {f: f.rsplit(".", 1)[-1] for f in self.translation_fields}
        assert len(set(columns.values())) == len(columns), columns
        return columns


def translation_languages() -> list[str]:
    return sorted(set(load_languages()) - {SOURCE_LANG})


def row_languages() -> list[str]:
    """The languages that have a row for each object: English, then the translations."""
    return [SOURCE_LANG, *translation_languages()]


def status_for(
    source: str,
    translation,
    current: str | None,
    source_changed: bool,
    translation_changed: bool,
):
    if not source:
        return None
    if not translation:
        return UNTRANSLATED
    if source_changed:
        return STALE
    if current in (None, UNTRANSLATED):
        return TRANSLATED
    if current in (STALE, APPROVED) and translation_changed:
        return TRANSLATED
    return current


def translated_collections() -> list[RepoCollection]:
    out = []
    for key, config in DATA.items():
        fields = config.get("translation_fields")
        if not fields:
            continue
        assert "grist_table" in config, f"{key} has no grist_table"
        data = fetch_data(config)

        objects = {}
        for object_id, obj in data.items():
            inline = obj.get("translations", {})
            english = {f: get_field(inline, f) for f in fields}
            objects[object_id] = RepoObject(obj.get("usage_category"), english)
        for lang, object_id, f, text in read_translations(config):
            value = from_cell(f, text)
            if value and value != objects[object_id].english[f]:
                objects[object_id].translations.setdefault(lang, {})[f] = value

        out.append(
            RepoCollection(
                key,
                config["grist_table"],
                fields,
                any("usage_category" in obj for obj in data.values()),
                objects,
                object_files(config),
            )
        )
    return out
