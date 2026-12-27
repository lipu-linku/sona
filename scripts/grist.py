"""Shared Grist code for grist_push.py and grist_pull.py.

- each collection has one table with a row per object and language:
  object_id | language | usage_category | source_<field> | <field> | <field>_status | ...
- the Languages table has every language
- the Translators table says who can edit which languages
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterable, Iterator
from itertools import groupby
from typing import Any

from constants import SOURCE_LANG
from translations import (
    APPROVED,
    STALE,
    STATUSES,
    TRANSLATED,
    UNTRANSLATED,
    RepoCollection,
)
from utils import load_languages

# Grist rejects request bodies over 1 MB
MAX_BODY = 900_000
MAX_ROWS = 1000

USAGE_CATEGORIES = ["core", "common", "uncommon", "obscure", "sandbox"]

LANGUAGES = "Languages"
TRANSLATORS = "Translators"

NO_ACCESS = "Ask a maintainer on Discord for access to this language"

CHOICE_COLORS = {
    "core": {"fillColor": "#078360", "textColor": "#FFFFFF"},
    "common": {"fillColor": "#0679AC", "textColor": "#FFFFFF"},
    "uncommon": {"fillColor": "#A56808", "textColor": "#FFFFFF"},
    "obscure": {"fillColor": "#AE39BB", "textColor": "#FFFFFF"},
    "sandbox": {"fillColor": "#677388", "textColor": "#FFFFFF"},
    UNTRANSLATED: {"fillColor": "#68717D", "textColor": "#FFFFFF"},
    TRANSLATED: {"fillColor": "#336CC0", "textColor": "#FFFFFF"},
    STALE: {"fillColor": "#A35E14", "textColor": "#FFFFFF"},
    APPROVED: {"fillColor": "#318149", "textColor": "#FFFFFF"},
}

Key = tuple[str, str, str]  # (collection, object_id, language)


class Grist:
    def __init__(self, url: str, key: str, doc_id: str):
        self.url = url.rstrip("/")
        self.key = key
        self.doc_id = doc_id
        self._languages: dict[str, int] | None = None

    @classmethod
    def from_env(cls) -> "Grist":
        names = ("GRIST_URL", "GRIST_API_KEY", "GRIST_DOC_ID")
        missing = [name for name in names if not os.environ.get(name)]
        if missing:
            sys.exit(f"missing environment variables: {', '.join(missing)}")
        return cls(*(os.environ[name] for name in names))

    def request(self, method: str, path: str, body=None) -> Any:
        url = f"{self.url}/api/docs/{self.doc_id}/{path}"
        data = encode(body) if body is not None else None
        for attempt in range(6):
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("Authorization", f"Bearer {self.key}")
            req.add_header("Content-Type", "application/json")
            req.add_header("User-Agent", "sona-grist-sync")
            try:
                with urllib.request.urlopen(req) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503, 504) and attempt < 5:
                    time.sleep(2**attempt)
                    continue
                detail = e.read().decode(errors="replace")
                raise RuntimeError(f"{method} {url} failed: {e.code} {detail}") from e

    def apply(self, actions: list[list]) -> list:
        return self.request("POST", "apply", actions)["retValues"]

    def rows(self, table_id: str) -> list[dict]:
        return self.request("GET", f"tables/{table_id}/records")["records"]

    # schema

    def tables(self) -> dict[str, str]:
        """title -> id"""
        res = self.request("GET", "tables")
        return {t["id"].lower(): t["id"] for t in res["tables"]}

    def create_table(self, title: str, columns: list[dict]) -> str:
        res = self.request(
            "POST", "tables", {"tables": [{"id": title, "columns": columns}]}
        )
        table_id = res["tables"][0]["id"]
        self.show_language_codes(table_id)
        return table_id

    def show_language_codes(self, table_id: str, field: str = "language"):
        name = self.columns(LANGUAGES)["name"]
        column = self.columns(table_id)[field]
        self.apply(
            [
                ["UpdateRecord", "_grist_Tables_column", column, {"visibleCol": name}],
                ["SetDisplayFormula", table_id, None, column, f"${field}.name"],
            ]
        )

    def columns(self, table_id: str) -> dict[str, int]:
        """column id -> metadata row"""
        res = self.request("GET", f"tables/{table_id}/columns")
        return {c["id"]: c["fields"]["colRef"] for c in res["columns"]}

    def create_columns(self, table_id: str, columns: list[dict]):
        self.request("POST", f"tables/{table_id}/columns", {"columns": columns})

    # records, with language as its code instead of a row id

    def languages(self) -> dict[str, int]:
        """language code -> row id"""
        if self._languages is None:
            self._languages = {
                r["fields"]["code"]: r["id"] for r in self.rows(LANGUAGES)
            }
        return self._languages

    def records(self, table_id: str) -> list[dict]:
        codes = {row_id: code for code, row_id in self.languages().items()}
        out = self.rows(table_id)
        for record in out:
            fields = record["fields"]
            fields["language"] = codes.get(fields["language"])
            for column, value in fields.items():
                if value == "":  # Grist has no null for text
                    fields[column] = None
        return out

    def insert(self, table_id: str, rows: list[dict]):
        languages = self.languages()
        records = (
            {"fields": {**row, "language": languages[row["language"]]}} for row in rows
        )
        for batch in batches(records):
            self.request("POST", f"tables/{table_id}/records", {"records": batch})

    def update(self, table_id: str, rows: dict[int, dict]):
        def columns(record):
            return sorted(record["fields"])

        records = [{"id": row_id, "fields": fields} for row_id, fields in rows.items()]
        records.sort(key=columns)
        for _, group in groupby(records, key=columns):
            for batch in batches(group):
                self.request("PATCH", f"tables/{table_id}/records", {"records": batch})

    def delete(self, table_id: str, ids: list[int]):
        if ids:
            self.request("POST", f"tables/{table_id}/data/delete", ids)


def encode(body) -> bytes:
    return json.dumps(body, ensure_ascii=False).encode()


def batches(records: Iterable[dict]) -> Iterator[list[dict]]:
    batch, size = [], 0
    for record in records:
        length = len(encode(record)) + 2
        if batch and (size + length > MAX_BODY or len(batch) >= MAX_ROWS):
            yield batch
            batch, size = [], 0
        batch.append(record)
        size += length
    if batch:
        yield batch


def column(title: str, type: str = "Text", **options) -> dict:
    fields = {"label": title, "type": type}
    if options:
        fields["widgetOptions"] = json.dumps(options)
    return {"id": title, "fields": fields}


def choice(title: str, choices: list[str]) -> dict:
    colors = {c: CHOICE_COLORS[c] for c in choices}
    return column(title, "Choice", choices=choices, choiceOptions=colors)


# collections


def collection_columns(coll: RepoCollection) -> list[dict]:
    """The table's columns in display order."""
    columns = [column("object_id"), column("language", f"Ref:{LANGUAGES}")]
    if coll.has_usage_category:
        columns.append(choice("usage_category", USAGE_CATEGORIES))
    for name in coll.columns().values():
        columns += [
            column(f"source_{name}", wrap=True),
            column(name, wrap=True),
            choice(f"{name}_status", STATUSES),
        ]
    return columns


def ensure_collection_tables(
    db: Grist, collections: list[RepoCollection]
) -> dict[str, str]:
    tables = db.tables()
    for coll in collections:
        columns = collection_columns(coll)
        if coll.table not in tables:
            print(f"Creating table {coll.table}")
            tables[coll.table] = db.create_table(coll.table, columns)
            continue
        existing = db.columns(tables[coll.table])
        missing = [c for c in columns if c["id"] not in existing]
        if missing:
            print(f"Adding columns {[c['id'] for c in missing]} to {coll.table}")
            db.create_columns(tables[coll.table], missing)
    return tables


def remote_records(
    db: Grist, collections: list[RepoCollection], table_ids: dict[str, str]
) -> dict[Key, dict]:
    out: dict[Key, dict] = {}
    for coll in collections:
        for record in db.records(table_ids[coll.table]):
            f = record["fields"]
            key = (coll.key, f.get("object_id") or "", f.get("language") or "")
            if key in out:
                sys.exit(
                    f"Duplicate rows for {'/'.join(key)} in {coll.table}: "
                    f"#{out[key]['id']} and #{record['id']}"
                )
            out[key] = record
    return out


# languages and translators


def ensure_people_tables(db: Grist):
    tables = db.tables()
    if LANGUAGES.lower() not in tables:
        text = {"type": "Text"}
        people = [
            {"id": "name", "fields": text},
            {"id": "email", "fields": text},
            {"id": "languages", "fields": {"type": f"RefList:{LANGUAGES}"}},
        ]
        db.apply(
            [
                ["AddRawTable", LANGUAGES],
                ["RenameColumn", LANGUAGES, "A", "code"],
                ["RenameColumn", LANGUAGES, "B", "name"],
                ["RemoveColumn", LANGUAGES, "C"],
                [
                    "ModifyColumn",
                    LANGUAGES,
                    "code",
                    {**text, "label": "code", "isFormula": False},
                ],
                [
                    "ModifyColumn",
                    LANGUAGES,
                    "name",
                    {**text, "label": "name", "isFormula": False},
                ],
                [
                    "AddColumn",
                    LANGUAGES,
                    "is_source",
                    {
                        "type": "Bool",
                        "isFormula": True,
                        "formula": f'$code == "{SOURCE_LANG}"',
                    },
                ],
            ]
        )
        db.request(
            "POST", "tables", {"tables": [{"id": TRANSLATORS, "columns": people}]}
        )
        db.show_language_codes(TRANSLATORS, "languages")

    names = {id: data["name"]["en"] for id, data in load_languages().items()}
    names[SOURCE_LANG] += " (source)"
    existing = {r["fields"]["code"]: r for r in db.rows(LANGUAGES)}
    actions: list[list] = [
        ["AddRecord", LANGUAGES, None, {"code": code, "name": name}]
        for code, name in names.items()
        if code not in existing
    ]
    actions += [
        ["UpdateRecord", LANGUAGES, record["id"], {"name": names[code]}]
        for code, record in existing.items()
        if code in names and record["fields"]["name"] != names[code]
    ]
    if actions:
        db.apply(actions)
        db._languages = None


# pages


def ensure_pages(db: Grist, collections: list[RepoCollection], tables: dict[str, str]):
    table_refs = {
        r["fields"]["tableId"]: (r["id"], r["fields"]["primaryViewId"])
        for r in db.rows("_grist_Tables")
    }
    sections = db.rows("_grist_Views_section")
    pages = {r["fields"]["viewRef"]: r["id"] for r in db.rows("_grist_Pages")}
    translators_page = pages.get(table_refs[TRANSLATORS][1])
    languages_ref = table_refs[LANGUAGES][0]
    language_columns = db.columns(LANGUAGES)
    name = language_columns["name"]
    picker_sort = json.dumps([-language_columns["is_source"], name])

    for coll in collections:
        table_id = tables[coll.table]
        _, view = table_refs[table_id]
        on_page = [s for s in sections if s["fields"]["parentId"] == view]
        if len(on_page) != 1:  # already set up, or rearranged by hand
            continue
        grid = on_page[0]["id"]
        columns = db.columns(table_id)
        [created] = db.apply(
            [["CreateViewSection", languages_ref, view, "record", None, None]]
        )
        picker = created["sectionRef"]
        fields = db.rows("_grist_Views_section_field")

        actions: list[list] = [
            [
                "UpdateRecord",
                "_grist_Views_section",
                picker,
                {"title": "Language", "sortColRefs": picker_sort},
            ],
            [
                "UpdateRecord",
                "_grist_Views_section",
                grid,
                {
                    "title": coll.table,
                    "linkSrcSectionRef": picker,
                    "linkTargetColRef": columns["language"],
                    "sortColRefs": json.dumps([columns["object_id"]]),
                    "options": json.dumps({"numFrozen": 1}),
                },
            ],
            [
                "UpdateRecord",
                "_grist_Views",
                view,
                {
                    "layoutSpec": json.dumps(
                        {
                            "children": [
                                {
                                    "children": [
                                        {"leaf": picker, "size": 16},
                                        {"leaf": grid, "size": 84},
                                    ]
                                }
                            ]
                        }
                    )
                },
            ],
        ]
        wide = {
            columns[key]
            for field in coll.columns().values()
            for key in (field, f"source_{field}")
        }
        for field in fields:
            section = field["fields"]["parentId"]
            column = field["fields"]["colRef"]
            if section == grid:
                hidden = column == columns["language"]
                width = 260 if column in wide else 120
            elif section == picker:
                hidden = column != name
                width = 130
            else:
                continue

            target = "_grist_Views_section_field"
            if hidden:
                actions.append(["RemoveRecord", target, field["id"]])
            else:
                actions.append(["UpdateRecord", target, field["id"], {"width": width}])
        if coll.has_usage_category:
            actions.append(
                [
                    "AddRecord",
                    "_grist_Filters",
                    None,
                    {
                        "viewSectionRef": grid,
                        "colRef": columns["usage_category"],
                        "filter": json.dumps({"excluded": ["sandbox"]}),
                        "pinned": True,
                    },
                ]
            )
        if translators_page:  # keep it below the collections
            actions.append(
                ["UpdateRecord", "_grist_Pages", translators_page, {"pagePos": None}]
            )
        db.apply(actions)
        print(f"Created page for {coll.table}")


# access


def ensure_access(db: Grist, collections: list[RepoCollection], tables: dict[str, str]):
    """Owners can do anything. Everyone else can read, and people in Translators can edit
    the text and status of their languages.
    """
    if any(r["fields"]["aclFormula"] for r in db.rows("_grist_ACLRules")):
        return
    actions: list[list] = []
    position = 1

    def resource(ref: int, table: str, columns: str = "*"):
        fields = {"tableId": table, "colIds": columns}
        actions.append(["AddRecord", "_grist_ACLResources", ref, fields])

    def rule(ref: int, **fields):
        nonlocal position
        fields.update(resource=ref, rulePos=position)
        actions.append(["AddRecord", "_grist_ACLRules", None, fields])
        position += 1

    attribute = {
        "name": "Translator",
        "tableId": TRANSLATORS,
        "lookupColId": "email",
        "charId": "Email",
    }
    not_owner = "user.Access != OWNER"
    resource(-1, "*")
    rule(-1, userAttributes=json.dumps(attribute))
    rule(-1, aclFormula=not_owner, permissionsText="-CUDS", memo="")
    resource(-2, TRANSLATORS)
    rule(-2, aclFormula=not_owner, permissionsText="-CRUD", memo="")

    can_edit = "user.Access == OWNER or rec.language in user.Translator.languages"
    for i, coll in enumerate(collections, 3):
        editable = [c for f in coll.columns().values() for c in (f, f"{f}_status")]
        resource(-i, tables[coll.table], ",".join(editable))
        rule(-i, aclFormula=can_edit, permissionsText="+U", memo="")
        rule(-i, aclFormula="", permissionsText="-U", memo=NO_ACCESS)

    db.apply(actions)
    print("Created access rules")
