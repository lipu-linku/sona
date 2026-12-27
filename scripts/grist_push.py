"""Bring Grist's rows in line with the objects in this repo.

Pushing does NOT edit text or statuses of rows that already exist in Grist.
- creates the tables, pages, and access rules if missing
- keeps the Languages table in line with the repo
- adds a row for each new object and language if any are added
- keeps usage_category in line with the repo
- deletes rows of objects or languages that no longer exist

Should run after changes to main.
"""

import argparse
import sys

from constants import SOURCE_LANG
from grist import (
    Grist,
    ensure_access,
    ensure_collection_tables,
    ensure_pages,
    ensure_people_tables,
    remote_records,
)
from translations import (
    from_cell,
    row_languages,
    status_for,
    to_cell,
    translated_collections,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only print the plan")
    parser.add_argument(
        "--max-deletes",
        type=int,
        default=1000,
        help="Refuse to delete more rows than this (one object is a row per language).",
    )
    args = parser.parse_args()

    langs = row_languages()
    collections = translated_collections()

    db = Grist.from_env()
    if args.dry_run:
        tables = db.tables()
        missing = [c.table for c in collections if c.table not in tables]
        if missing:
            rows = sum(len(c.objects) for c in collections) * len(langs)
            print(f"Would create tables {missing} and add up to {rows} rows")
            return
    else:
        ensure_people_tables(db)
        tables = ensure_collection_tables(db, collections)
        ensure_access(db, collections, tables)
    remote = remote_records(db, collections, tables)

    inserts: dict[str, list[dict]] = {c.table: [] for c in collections}
    updates: dict[str, dict[int, dict]] = {c.table: {} for c in collections}
    deletes: dict[str, list[int]] = {c.table: [] for c in collections}
    wanted: set = set()

    for coll in collections:
        columns = coll.columns()
        for object_id, obj in coll.objects.items():
            # once Grist has an object's English, new rows copy it from there
            en_record = remote.get((coll.key, object_id, SOURCE_LANG))
            if en_record:
                cells = en_record["fields"]
                english = {f: from_cell(f, cells.get(c)) for f, c in columns.items()}
            else:
                english = obj.english

            for lang in langs:
                key = (coll.key, object_id, lang)
                wanted.add(key)
                record = remote.get(key)
                row: dict = {}

                if coll.has_usage_category and (
                    not record
                    or record["fields"].get("usage_category") != obj.usage_category
                ):
                    row["usage_category"] = obj.usage_category

                if record:
                    if row:
                        updates[coll.table][record["id"]] = row
                    continue

                for field, column in columns.items():
                    source = to_cell(field, english[field])
                    if lang == SOURCE_LANG:
                        row[column] = source
                        continue
                    translation = obj.translations.get(lang, {}).get(field)
                    if translation:
                        row[column] = to_cell(field, translation)
                    row[f"source_{column}"] = source
                    status = status_for(source, translation, None, False, False)
                    if status:
                        row[f"{column}_status"] = status
                inserts[coll.table].append(
                    {"object_id": object_id, "language": lang, **row}
                )

    removed = [(k, r) for k, r in remote.items() if k not in wanted]
    by_key = {c.key: c.table for c in collections}
    for key, record in removed:
        deletes[by_key[key[0]]].append(record["id"])

    added = sum(len(v) for v in inserts.values())
    updated = sum(len(v) for v in updates.values())
    print(f"{added} new rows, {updated} rows updated, {len(removed)} rows removed")
    for key, record in removed[:20]:
        print(f"  remove #{record['id']}: {'/'.join(key)}")
    if len(removed) > 20:
        print(f"  ... and {len(removed) - 20} more")

    if args.dry_run:
        return
    if len(removed) > args.max_deletes:
        sys.exit(f"Refusing to delete {len(removed)} rows (more than --max-deletes).")

    for coll in collections:
        table_id = tables[coll.table]
        db.insert(table_id, inserts[coll.table])
        db.update(table_id, updates[coll.table])
        db.delete(table_id, deletes[coll.table])
    ensure_pages(db, collections, tables)
    print("Done!")


if __name__ == "__main__":
    main()
