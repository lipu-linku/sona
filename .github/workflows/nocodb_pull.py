"""Pull text from NocoDB into this repo.

- English goes inline under each object's [translations] in its metadata
- other languages are rewritten into the translation files
- in NocoDB, copies changed English into each translation's source_<field> column and
  marks the translation stale, and marks translations translated once they're filled in
  or edited after going stale or being approved
"""

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path

import tomlkit

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA, SOURCE_LANG
from nocodb import (
    STALE,
    NocoDB,
    RepoCollection,
    from_cell,
    remote_records,
    row_languages,
    status_for,
    to_cell,
    translated_collections,
)
from utils import find_files, write_toml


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
        changes = [set_inline(doc, f, fields[f]) for f in coll.translation_fields]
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Write the repo's files, but don't change sources or statuses in NocoDB",
    )
    args = parser.parse_args()

    langs = set(row_languages())
    collections = translated_collections()

    db = NocoDB.from_env()
    tables = db.tables()
    missing = [c.table for c in collections if c.table not in tables]
    if missing:
        sys.exit(f"NocoDB is missing tables {missing}! run nocodb_push.py first")
    remote = remote_records(db, collections, tables)

    by_collection = {c.key: c for c in collections}
    english: dict[str, dict] = defaultdict(dict)  # collection -> object id -> fields
    translations: dict[str, dict] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(dict))
    )
    updates: dict[str, dict[int, dict]] = {c.table: {} for c in collections}
    orphans = []
    marked_stale = 0

    rows = []
    for key, record in remote.items():
        collection, object_id, lang = key
        coll = by_collection[collection]
        if object_id not in coll.objects or lang not in langs:
            orphans.append(key)
            continue
        if lang == SOURCE_LANG:
            cells = record["fields"]
            english[collection][object_id] = {
                f: from_cell(f, cells.get(c)) for f, c in coll.columns().items()
            }
        else:
            rows.append((coll, object_id, lang, record))

    for coll, object_id, lang, record in rows:
        cells = record["fields"]
        source = english[coll.key].get(object_id)
        row: dict = {}
        for field, column in coll.columns().items():
            value = from_cell(field, cells.get(column))
            if value:
                file_field, _, sub = field.partition(".")
                entries = translations[coll.key][lang][file_field]
                if sub:
                    entries.setdefault(object_id, {})[sub] = value
                else:
                    entries[object_id] = value

            if source is None:  # no English row yet; push adds it
                continue
            source_changed = (
                from_cell(field, cells.get(f"source_{column}")) != source[field]
            )
            if source_changed:
                row[f"source_{column}"] = to_cell(field, source[field])
            previous = coll.objects[object_id].translations.get(lang, {}).get(field)
            translation_changed = value != from_cell(field, to_cell(field, previous))
            current = cells.get(f"{column}_status")
            status = status_for(
                to_cell(field, source[field]),
                value,
                current,
                source_changed,
                translation_changed,
            )
            if status != current:
                row[f"{column}_status"] = status
            marked_stale += status == STALE and current != STALE
        if row:
            updates[coll.table][record["id"]] = row

    not_pushed = sum(
        1
        for coll in collections
        for object_id in coll.objects
        for lang in langs
        if (coll.key, object_id, lang) not in remote
    )

    for coll in collections:
        changed = write_english(coll, english[coll.key])
        written = write_translations(coll, translations[coll.key])
        print(
            f"{coll.key}: English changed in {changed} files, {written} translation files"
        )

    updated = sum(len(u) for u in updates.values())
    print(
        f"{updated} rows to update in NocoDB, {marked_stale} translations marked stale"
    )
    if not args.dry_run:
        for coll in collections:
            db.update(tables[coll.table], updates[coll.table])

    if not_pushed:
        print(f"{not_pushed} row(s) are not in NocoDB yet! run nocodb_push.py")
    if orphans:
        print(f"Ignored {len(orphans)} rows for objects or languages not in the repo:")
        for key in orphans[:20]:
            print(f"  {'/'.join(key)}")
    print("Done!")


if __name__ == "__main__":
    main()
