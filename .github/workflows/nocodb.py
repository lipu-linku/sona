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
    is_sandbox,
    load_languages,
)

# table name -> object type
TABLES: dict[str, str] = {
    config[table_key]: key
    for key, config in DATA.items()
    for table_key in ("nocodb_table", "nocodb_sandbox_table")
    if table_key in config
}
KEY_COLUMNS = ("object_id", "field")

# NocoDB's v3 data API accepts at most 10 records per write
WRITE_BATCH = 10
PAGE_SIZE = 1000

Key = tuple[str, str, str]  # (collection, object_id, field)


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
        url = f"{self.url}/api/v3/{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(6):
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("xc-token", self.token)
            req.add_header("Content-Type", "application/json")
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
        res = self.request("GET", f"meta/bases/{self.base_id}/tables")
        return {t["title"]: t["id"] for t in res["list"]}

    def create_table(self, title: str, fields: list[dict]) -> str:
        res = self.request(
            "POST",
            f"meta/bases/{self.base_id}/tables",
            {"title": title, "fields": fields},
        )
        return res["id"]

    def fields(self, table_id: str) -> set[str]:
        res = self.request("GET", f"meta/bases/{self.base_id}/tables/{table_id}")
        return {f["title"] for f in res["fields"]}

    def create_field(self, table_id: str, title: str, type: str):
        self.request(
            "POST",
            f"meta/bases/{self.base_id}/tables/{table_id}/fields",
            {"title": title, "type": type},
        )

    # records

    def records(self, table_id: str) -> list[dict]:
        """All records of a table, as {"id": ..., "fields": {...}}."""
        out = []
        page = 1
        while True:
            res = self.request(
                "GET",
                f"data/{self.base_id}/{table_id}/records",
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
                f"data/{self.base_id}/{table_id}/records",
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
class RepoString:
    sandbox: bool
    english: object
    translations: dict[str, object] = field(default_factory=dict)


@dataclass
class RepoCollection:
    key: str
    translation_fields: list[str]
    objects: dict[str, dict]  # object id -> parsed metadata
    paths: dict[str, Path]  # object id -> metadata file


def translated_collections() -> list[RepoCollection]:
    out = []
    for key, config in DATA.items():
        if not config.get("translation_fields"):
            continue
        input = config["input"]
        param = get_unbound_param(input, config["output"])
        paths = {
            get_path_values(input, str(path))[param]: path for path in find_files(input)
        }
        objects = fetch_data(input, config["output"])
        out.append(RepoCollection(key, config["translation_fields"], objects, paths))
    return out


def translation_languages() -> list[str]:
    return sorted(set(load_languages()) - {SOURCE_LANG})


def repo_strings(collections: list[RepoCollection]) -> dict[Key, RepoString]:
    strings: dict[Key, RepoString] = {}
    for coll in collections:
        tr_config = DATA[DATA[coll.key]["translations"]]
        locales = fetch_locales(tr_config["input"], tr_config["output"])
        for object_id, obj in coll.objects.items():
            inline = obj.get("translations", {})
            for field in coll.translation_fields:
                english = get_field(inline, field)
                s = RepoString(is_sandbox(obj), english)
                for lang, objects in locales.items():
                    if lang == SOURCE_LANG:
                        continue
                    value = get_field(objects.get(object_id, {}), field)
                    if value and value != english:
                        s.translations[lang] = value
                strings[(coll.key, object_id, field)] = s
    return strings


def table_for(collection: str, s: RepoString) -> str:
    config = DATA[collection]
    if s.sandbox:
        assert "nocodb_sandbox_table" in config
        return config["nocodb_sandbox_table"]
    return config["nocodb_table"]


def record_key(collection: str, record: dict) -> Key:
    f = record["fields"]
    return (collection, f.get("object_id") or "", f.get("field") or "")


def remote_records(
    db: NocoDB, table_ids: dict[str, str]
) -> dict[Key, tuple[str, dict]]:
    """Key -> (table name, record)"""
    out: dict[Key, tuple[str, dict]] = {}
    for title, collection in TABLES.items():
        for record in db.records(table_ids[title]):
            key = record_key(collection, record)
            if key in out:
                other = out[key]
                sys.exit(
                    f"Duplicate rows for {'/'.join(key)}: "
                    f"{other[0]} #{other[1]['id']} and {title} #{record['id']}"
                )
            out[key] = (title, record)
    return out
