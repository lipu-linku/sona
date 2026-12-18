"""Shared NocoDB code for nocodb_push.py and nocodb_pull.py.

Each collection has one table with a row per object and language:
    object_id | language | usage_category | source_<field> | <field> | <field>_status | ...
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA, LIST_FIELDS, SOURCE_LANG
from utils import (
    fetch_data,
    fetch_locales,
    find_files,
    get_field,
    get_path_values,
    get_unbound_param,
    load_languages,
)

WRITE_BATCH = 100
PAGE_SIZE = 1000

UNTRANSLATED = "untranslated"
TRANSLATED = "translated"
STALE = "stale"
APPROVED = "approved"
STATUSES = [UNTRANSLATED, TRANSLATED, STALE, APPROVED]
USAGE_CATEGORIES = ["core", "common", "uncommon", "obscure", "sandbox"]

Key = tuple[str, str, str]  # (collection, object_id, language)


class NocoDB:
    def __init__(self, url: str, token: str, base_id: str):
        self.url = url.rstrip("/")
        self.token = token
        self.base_id = base_id

    @classmethod
    def from_env(cls) -> "NocoDB":
        missing = [
            name
            for name in ("NOCODB_URL", "NOCODB_TOKEN", "NOCODB_BASE_ID")
            if not os.environ.get(name)
        ]
        if missing:
            sys.exit(f"missing environment variables: {', '.join(missing)}")
        return cls(
            os.environ["NOCODB_URL"],
            os.environ["NOCODB_TOKEN"],
            os.environ["NOCODB_BASE_ID"],
        )

    def request(
        self, method: str, path: str, body=None, query: dict | None = None
    ) -> Any:
        """path starts with the API version, e.g. v3/meta/..."""
        url = f"{self.url}/api/{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(6):
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("xc-token", self.token)
            req.add_header("Content-Type", "application/json")
            # Cloudflare blocks Python's default User-Agent (error code 1010)
            req.add_header("User-Agent", "sona-nocodb-sync")
            try:
                with urllib.request.urlopen(req) as resp:
                    raw = resp.read()
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503, 504) and attempt < 5:
                    time.sleep(2**attempt)
                    continue
                detail = e.read().decode(errors="replace")
                raise RuntimeError(f"{method} {url} failed: {e.code} {detail}") from e

    # schema

    def tables(self) -> dict[str, str]:
        res = self.request("GET", f"v3/meta/bases/{self.base_id}/tables")
        return {t["title"]: t["id"] for t in res["list"]}

    def create_table(self, title: str, fields: list[dict]) -> str:
        res = self.request(
            "POST",
            f"v3/meta/bases/{self.base_id}/tables",
            {"title": title, "fields": fields},
        )
        return res["id"]

    def fields(self, table_id: str) -> dict[str, str]:
        """Field title -> field id."""
        res = self.request("GET", f"v3/meta/bases/{self.base_id}/tables/{table_id}")
        return {f["title"]: f["id"] for f in res["fields"]}

    def create_field(self, table_id: str, field: dict):
        self.request(
            "POST", f"v3/meta/bases/{self.base_id}/tables/{table_id}/fields", field
        )

    # views: the v3 views API needs an enterprise license, so these use v2

    def views(self, table_id: str) -> set[str]:
        res = self.request("GET", f"v2/meta/tables/{table_id}/views")
        return {v["title"] for v in res["list"]}

    def create_grid(
        self,
        table_id: str,
        title: str,
        filters: list[tuple[str, str, str]],
        sorts: list[str],
        hidden: list[str],
    ):
        """filters: (field id, comparison, value), e.g. "eq" or "neq"; sorts: field ids, ascending;
        hidden: field ids."""
        view = self.request(
            "POST", f"v2/meta/tables/{table_id}/grids", {"title": title}
        )
        path = f"v2/meta/views/{view['id']}"
        for field_id, comparison, value in filters:
            self.request(
                "POST",
                f"{path}/filters",
                {"fk_column_id": field_id, "comparison_op": comparison, "value": value},
            )
        for field_id in sorts:
            self.request(
                "POST",
                f"{path}/sorts",
                {"fk_column_id": field_id, "direction": "asc"},
            )
        if hidden:
            columns = self.request("GET", f"{path}/columns")["list"]
            for column in columns:
                if column["fk_column_id"] in hidden:
                    self.request(
                        "PATCH", f"{path}/columns/{column['id']}", {"show": False}
                    )

    # records

    def records(self, table_id: str) -> list[dict]:
        """All records of a table, as {"id": ..., "fields": {...}}."""
        out = []
        page = 1
        while True:
            res = self.request(
                "GET",
                f"v3/data/{self.base_id}/{table_id}/records",
                query={"page": page, "pageSize": PAGE_SIZE},
            )
            out.extend(res["records"])
            if not res.get("next"):
                return out
            page += 1

    def _write(self, method: str, table_id: str, records: list[dict]):
        for i in range(0, len(records), WRITE_BATCH):
            self.request(
                method,
                f"v3/data/{self.base_id}/{table_id}/records",
                records[i : i + WRITE_BATCH],
            )

    def insert(self, table_id: str, rows: list[dict]):
        self._write("POST", table_id, [{"fields": row} for row in rows])

    def update(self, table_id: str, rows: dict[int, dict]):
        self._write(
            "PATCH", table_id, [{"id": id, "fields": f} for id, f in rows.items()]
        )

    def delete(self, table_id: str, ids: list[int]):
        self._write("DELETE", table_id, [{"id": id} for id in ids])


# converting between repo values and NocoDB cells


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
        """Translation field -> its column name in NocoDB."""
        columns = {f: f.rsplit(".", 1)[-1] for f in self.translation_fields}
        assert len(set(columns.values())) == len(columns), columns
        return columns

    def schema(self) -> list[dict]:
        """The table's fields in display order, for the v3 meta API."""
        fields: list[dict] = [
            {"title": "object_id", "type": "SingleLineText"},
            {"title": "language", "type": "SingleLineText"},
        ]
        if self.has_usage_category:
            fields.append(select("usage_category", USAGE_CATEGORIES))
        for column in self.columns().values():
            fields += [
                {"title": f"source_{column}", "type": "LongText"},
                {"title": column, "type": "LongText"},
                select(f"{column}_status", STATUSES),
            ]
        return fields


def select(title: str, choices: list[str]) -> dict:
    return {
        "title": title,
        "type": "SingleSelect",
        "options": {"choices": [{"title": c} for c in choices]},
    }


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
        assert "nocodb_table" in config, f"{key} has no nocodb_table"
        input = config["input"]
        param = get_unbound_param(input, config["output"])
        paths = {
            get_path_values(input, str(path))[param]: path for path in find_files(input)
        }
        tr_config = DATA[config["translations"]]
        locales = fetch_locales(tr_config["input"], tr_config["output"])

        objects = {}
        for object_id, obj in fetch_data(input, config["output"]).items():
            inline = obj.get("translations", {})
            english = {f: get_field(inline, f) for f in fields}
            repo_obj = RepoObject(obj.get("usage_category"), english)
            for lang, lang_objects in locales.items():
                if lang == SOURCE_LANG:
                    continue
                for f in fields:
                    value = get_field(lang_objects.get(object_id, {}), f)
                    if value and value != english[f]:
                        repo_obj.translations.setdefault(lang, {})[f] = value
            objects[object_id] = repo_obj

        out.append(
            RepoCollection(
                key,
                config["nocodb_table"],
                fields,
                "sandbox_output" in config,
                objects,
                paths,
            )
        )
    return out


def remote_records(
    db: NocoDB, collections: list[RepoCollection], table_ids: dict[str, str]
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
