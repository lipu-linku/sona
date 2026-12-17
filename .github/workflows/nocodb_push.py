"""Bring NocoDB's rows in line with the objects in this repo.

Pushing does NOT edit text that already exists in NocoDB. This
- creates the tables and a column for each language if missing
- adds a row for each new string and any translations the repo has, which seeds NocoDB the first time
- moves a row between a type's main and sandbox tables when an object's usage_category changes
- deletes rows of objects or fields that no longer exist

Should run after changes to main.
"""

import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from nocodb import (
    KEY_COLUMNS,
    TABLES,
    NocoDB,
    remote_records,
    repo_strings,
    table_for,
    to_cell,
    translated_collections,
    translation_languages,
)


def ensure_schema(db: NocoDB, langs: list[str]) -> dict[str, str]:
    tables = db.tables()
    for title in TABLES:
        if title not in tables:
            print(f"Creating table {title}")
            tables[title] = db.create_table(
                title,
                [{"title": c, "type": "SingleLineText"} for c in KEY_COLUMNS]
                + [{"title": "en", "type": "LongText"}],
            )
        existing = db.fields(tables[title])
        for column in [*KEY_COLUMNS, "en", *langs]:
            if column not in existing:
                print(f"Adding column {column} to {title}")
                type = "SingleLineText" if column in KEY_COLUMNS else "LongText"
                db.create_field(tables[title], column, type)
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only print the plan")
    parser.add_argument(
        "--max-deletes",
        type=int,
        default=100,
        help="Refuse to delete more rows than this.",
    )
    args = parser.parse_args()

    langs = translation_languages()
    strings = repo_strings(translated_collections())

    db = NocoDB.from_env()
    if args.dry_run:
        tables = db.tables()
        missing = [t for t in TABLES if t not in tables]
        if missing:
            print(f"Would create tables {missing} and add all {len(strings)} strings")
            return
    else:
        tables = ensure_schema(db, langs)
    remote = remote_records(db, tables)

    inserts: dict[str, list[dict]] = {t: [] for t in TABLES}
    deletes: dict[str, list[int]] = {t: [] for t in TABLES}
    moved = 0

    for key, s in strings.items():
        target = table_for(key[0], s)
        if key not in remote:
            row = dict(zip(KEY_COLUMNS, key[1:]))
            row["en"] = to_cell(key[2], s.english)
            for lang, value in s.translations.items():
                if lang in langs:
                    row[lang] = to_cell(key[2], value)
            inserts[target].append(row)
            continue

        table, record = remote[key]
        if table != target:
            # keep everything that was edited in NocoDB
            row = {
                k: v
                for k, v in record["fields"].items()
                if k in (*KEY_COLUMNS, "en", *langs) and v is not None
            }
            inserts[target].append(row)
            deletes[table].append(record["id"])
            moved += 1

    stale = [(t, r) for k, (t, r) in remote.items() if k not in strings]
    for table, record in stale:
        deletes[table].append(record["id"])

    added = sum(len(v) for v in inserts.values()) - moved
    print(f"{added} new strings, {moved} moved between tables, {len(stale)} removed")
    for table, record in stale[:20]:
        key = "/".join(str(record["fields"].get(c)) for c in KEY_COLUMNS)
        print(f"  remove {table} #{record['id']}: {key}")
    if len(stale) > 20:
        print(f"  ... and {len(stale) - 20} more")

    if args.dry_run:
        return
    if len(stale) > args.max_deletes:
        sys.exit(f"Refusing to delete {len(stale)} rows (more than --max-deletes).")

    for table, rows in inserts.items():
        db.insert(tables[table], rows)
    for table, ids in deletes.items():
        db.delete(tables[table], ids)
    print("Done!")


if __name__ == "__main__":
    main()
