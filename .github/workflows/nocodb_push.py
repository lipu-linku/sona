"""Bring NocoDB's rows in line with the objects in this repo.

Pushing does NOT edit text or statuses of rows that already exist in NocoDB.
- creates the tables and a view for each language if missing
- adds a row for each new object and language if any are added
- keeps usage_category in line with the repo
- deletes rows of objects or languages that no longer exist

Should run after changes to main.
"""

import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import SOURCE_LANG
from nocodb import (
    NocoDB,
    RepoCollection,
    from_cell,
    remote_records,
    row_languages,
    status_for,
    to_cell,
    translated_collections,
)
from utils import load_languages


def ensure_schema(db: NocoDB, collections: list[RepoCollection]) -> dict[str, str]:
    tables = db.tables()
    for coll in collections:
        if coll.table not in tables:
            print(f"Creating table {coll.table}")
            tables[coll.table] = db.create_table(coll.table, coll.schema())
            continue
        existing = db.fields(tables[coll.table])
        for field in coll.schema():
            if field["title"] not in existing:
                print(f"Adding column {field['title']} to {coll.table}")
                db.create_field(tables[coll.table], field)
    return tables


def ensure_views(db: NocoDB, collections: list[RepoCollection], tables: dict[str, str]):
    names = {id: data["name"]["en"] for id, data in load_languages().items()}
    for coll in collections:
        table_id = tables[coll.table]
        fields = db.fields(table_id)
        existing = db.views(table_id)
        not_sandbox = []
        if coll.has_usage_category:
            not_sandbox.append((fields["usage_category"], "neq", "sandbox"))
        # the English row has no source or status of its own
        translation_only = [
            fields[title]
            for column in coll.columns().values()
            for title in (f"source_{column}", f"{column}_status")
        ]
        created = 0
        for lang in row_languages():
            title = f"{names[lang]} ({lang})"
            if title in existing:
                continue
            english = lang == SOURCE_LANG
            db.create_grid(
                table_id,
                title,
                filters=[
                    (fields["language"], "eq", lang),
                    *([] if english else not_sandbox),
                ],
                sorts=[fields["object_id"]],
                hidden=[fields["language"], *(translation_only if english else [])],
            )
            created += 1
        if created:
            print(f"Created {created} language views for {coll.table}")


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

    db = NocoDB.from_env()
    if args.dry_run:
        tables = db.tables()
        missing = [c.table for c in collections if c.table not in tables]
        if missing:
            rows = sum(len(c.objects) for c in collections) * len(langs)
            print(f"Would create tables {missing} and add up to {rows} rows")
            return
    else:
        tables = ensure_schema(db, collections)
    remote = remote_records(db, collections, tables)

    inserts: dict[str, list[dict]] = {c.table: [] for c in collections}
    updates: dict[str, dict[int, dict]] = {c.table: {} for c in collections}
    deletes: dict[str, list[int]] = {c.table: [] for c in collections}
    wanted: set = set()

    for coll in collections:
        columns = coll.columns()
        for object_id, obj in coll.objects.items():
            # once NocoDB has an object's English, new rows copy it from there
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
    ensure_views(db, collections, tables)
    print("Done!")


if __name__ == "__main__":
    main()
