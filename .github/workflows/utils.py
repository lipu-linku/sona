import csv
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA, DataToPackage

CSV_HEADER = ["language", "id", "field", "text"]


def read_toml(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        e.add_note(f"in {path}")
        raise


def object_files(config: DataToPackage) -> dict[str, Path]:
    """id -> metadata file"""
    return {path.stem: path for path in sorted(Path(config["input"]).glob("*.toml"))}


def fetch_data(config: DataToPackage) -> dict[str, dict]:
    return {id: read_toml(path) for id, path in object_files(config).items()}


def load_data() -> dict[str, dict[str, dict]]:
    return {key: fetch_data(config) for key, config in DATA.items()}


def load_languages() -> dict[str, Any]:
    langs = fetch_data(DATA["languages"])
    for id, lang in langs.items():
        assert lang["id"] == id, f"Language {id} has the wrong id {lang['id']}"
    return langs


def read_translations(config: DataToPackage) -> list[list[str]]:
    path = config["translations"]
    with open(path, newline="", encoding="utf-8") as f:
        header, *rows = csv.reader(f)
    if header != CSV_HEADER:
        raise ValueError(f"{path} should start with {','.join(CSV_HEADER)}")
    return rows


def is_sandbox(obj) -> bool:
    return obj.get("usage_category") == "sandbox"


def get_field(translations: dict, field: str):
    *parents, leaf = field.split(".")
    for parent in parents:
        translations = translations.get(parent) or {}
    return translations.get(leaf)
