"""Pull from NocoDB to this repo.

- English goes inline under each object's [translations] in its metadata
- other languages are rewritten into the translation files
"""

import os
import sys
from collections import defaultdict
from pathlib import Path

import tomlkit

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA
from nocodb import (
    TABLES,
    NocoDB,
    RepoCollection,
    from_cell,
    remote_records,
    translated_collections,
    translation_languages,
)
from utils import find_files, write_toml

KNOWN_COLUMNS = {"en", "object_id", "field", "CreatedAt", "UpdatedAt", "Id"}


def set_inline(doc, field: str, value) -> bool:
    """Set text field under doc["translations"] and returns whether it changed."""
    table = doc.setdefault("translations", tomlkit.table())
    *parents, leaf = field.split(".")
    for parent in parents:
        if parent not in table:
            table[parent] = tomlkit.table()
        table = table[parent]
    current = table.get(leaf)
    if parents and not value:
        if leaf in table:
            del table[leaf]
            return True
        return False
    if (
        current is not None
        and (current.unwrap() if hasattr(current, "unwrap") else current) == value
    ):
        return False
    table[leaf] = value
    return True


def write_english(coll: RepoCollection, english: dict[str, dict[str, object]]) -> int:
    changed = 0
    for object_id, fields in english.items():
        path = coll.paths[object_id]
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        # keep the order of translation_fields, so new keys land in a stable order
        changes = [
            set_inline(doc, f, fields[f])
            for f in coll.translation_fields
            if f in fields
        ]
        if any(changes):
            path.write_text(tomlkit.dumps(doc), encoding="utf-8")
            changed += 1
    return changed


def write_translations(coll: RepoCollection, translations: dict) -> int:
    """translations: {lang: {file field: {object_id: value}}}."""
    input = DATA[DATA[coll.key]["translations"]]["input"]
    for old in find_files(input):
        old.unlink()
    written = 0
    for lang, files in translations.items():
        for file_field, entries in files.items():
            doc = tomlkit.document()
            for object_id, value in entries.items():
                if isinstance(value, dict):
                    table = tomlkit.table()
                    for k in sorted(value):
                        table[k] = value[k]
                    value = table
                doc[object_id] = value
            write_toml(Path(input.format(langcode=lang, id=file_field)), doc)
            written += 1
    # empty language folders
    for folder in Path(input.split("{langcode}")[0]).glob("*"):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    return written


def main():
    langs = translation_languages()
    collections = translated_collections()

    db = NocoDB.from_env()
    tables = db.tables()
    missing = [t for t in TABLES if t not in tables]
    if missing:
        sys.exit(f"NocoDB is missing tables {missing}! run nocodb_push.py first")
    remote = remote_records(db, tables)

    by_collection = {c.key: c for c in collections}
    english: dict[str, dict] = defaultdict(lambda: defaultdict(dict))
    translations: dict[str, dict] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(dict))
    )
    unknown_columns: set[str] = set()
    orphans = []

    for key, (_, record) in remote.items():
        collection, object_id, field = key
        coll = by_collection.get(collection)
        if (
            coll is None
            or object_id not in coll.objects
            or field not in coll.translation_fields
        ):
            orphans.append(key)
            continue

        cells = record["fields"]
        english[collection][object_id][field] = from_cell(field, cells.get("en"))

        unknown_columns |= {
            c
            for c, v in cells.items()
            if v and c not in langs and c not in KNOWN_COLUMNS
        }

        file_field, _, sub = field.partition(".")
        for lang in langs:
            value = from_cell(field, cells.get(lang))
            if not value:
                continue
            entries = translations[collection][lang][file_field]
            if sub:
                entries.setdefault(object_id, {})[sub] = value
            else:
                entries[object_id] = value

    not_pushed = sum(
        1
        for coll in collections
        for object_id in coll.objects
        for field in coll.translation_fields
        if (coll.key, object_id, field) not in remote
    )

    for coll in collections:
        changed = write_english(coll, english[coll.key])
        written = write_translations(coll, translations[coll.key])
        print(
            f"{coll.key}: English changed in {changed} files, {written} translation files"
        )

    if not_pushed:
        print(f"{not_pushed} string(s) are not in NocoDB yet! run nocodb_push.py")
    if orphans:
        print(f"Ignored {len(orphans)} rows for objects or fields not in the repo:")
        for key in orphans[:20]:
            print(f"  {'/'.join(key)}")
    if unknown_columns:
        print(
            f"Ignored columns that are not known languages: {sorted(unknown_columns)}"
        )
    print("Done!")


if __name__ == "__main__":
    main()
