"""Pull and normalise the source CSV files for lipu Kemeka."""

import csv
import io
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.request import urlopen

SOURCE = "https://docs.google.com/spreadsheets/d/e/2PACX-1vT_fq8joAaG_cHXYtxcjqIwiAFEJ63Yc0BNNtu_X7ZlAy2WV4uA0HW9GEfIQctZXilC6ZItmXoTTQko/pub"
SHEETS = {"definitions.csv": "0", "notes.csv": "2095643961"}


def read_csv(name: str) -> list[dict[str, str]]:
    with urlopen(
        f"{SOURCE}?gid={SHEETS[name]}&single=true&output=csv", timeout=60
    ) as response:
        text = response.read().decode("utf-8-sig")
    source = io.StringIO(text, newline="")
    if name == "definitions.csv":
        next(csv.reader(source))  # The first row is the sheet's license notice.
    return [
        {key: value.strip() for key, value in row.items()}
        for row in csv.DictReader(source)
    ]


def prepare_definitions(
    rows: list[dict[str, str]],
) -> dict[str, list[dict[str, str]]]:
    """
    Some rows may not be fully filled out:
    * Missing definition enumeration -> acceptable, infer
    * Missing tok, eng, or examples  -> unacceptable, omit
    """
    groups = defaultdict(list)
    for row in rows:
        if all(row[field] for field in ("tok", "eng", "examples")):
            groups[row["keyword"]].append(row.copy())

    for definitions in groups.values():
        for index, row in enumerate(definitions):
            if row["enumeration"] not in ("", "1"):
                continue
            if index == 0:
                row["enumeration"] = "1" if len(definitions) > 1 else ""
            else:
                previous = re.sub(
                    r"[^0-9]", "", definitions[index - 1]["enumeration"]
                )
                if not previous:
                    raise ValueError(
                        f"Cannot infer enumeration for {row['keyword']!r}"
                    )
                row["enumeration"] = str(int(previous) + 1)
    return dict(groups)


def build_entries(
    definitions: list[dict[str, str]], notes: list[dict[str, str]]
) -> dict:
    notes_by_keyword = {}
    for row in notes:
        keyword = row["keyword"]
        if keyword in notes_by_keyword:
            raise ValueError(f"Duplicate note for {keyword!r}")
        notes_by_keyword[keyword] = row["notes"]

    entries = {}
    for keyword, rows in prepare_definitions(definitions).items():
        entry = {
            "keyword": keyword,
            "notes": notes_by_keyword.get(keyword, ""),
            "definitions": [],
        }
        for row in rows:
            examples = []
            for example in row["examples"].splitlines():
                parts = example.split(" | ")
                if len(parts) != 2 or not all(part.strip() for part in parts):
                    raise ValueError(
                        f"Invalid example for {keyword!r}: {example!r}"
                    )
                examples.append(
                    {"tok": parts[0].strip(), "eng": parts[1].strip()}
                )
            entry["definitions"].append(
                {
                    "enumeration": row["enumeration"],
                    "pos": row["pos"],
                    "tok": row["tok"],
                    "eng": row["eng"],
                    "examples": examples,
                }
            )
        entries[keyword] = entry
    return entries


def serialize(entry: dict) -> str:
    # JSON strings are valid TOML basic strings, including escapes for newlines.
    def string(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = [f"keyword = {string(entry['keyword'])}"]
    lines.append(f"notes = {string(entry['notes'])}")
    for definition in entry["definitions"]:
        lines.extend(["", "[[definitions]]"])
        for field in ("enumeration", "pos", "tok", "eng"):
            lines.append(f"{field} = {string(definition[field])}")
        for example in definition["examples"]:
            lines.extend(
                [
                    "",
                    "[[definitions.examples]]",
                    f"tok = {string(example['tok'])}",
                    f"eng = {string(example['eng'])}",
                ]
            )
    return "\n".join(lines) + "\n"


def filename(keyword: str) -> str:
    return "".join(
        char.lower()
        if char.isascii() and char.isalpha()
        else "-" if char.isspace() else ""
        for char in keyword
    )


def render_entries(entries: dict) -> dict[str, str]:
    keywords = {}
    for keyword in entries:
        name = filename(keyword)
        if not name:
            raise ValueError(f"Keyword has an empty filename: {keyword!r}")
        if name in keywords:
            raise ValueError(
                f"Filename collision: {keywords[name]!r} and {keyword!r} both map to {name!r}"
            )
        keywords[name] = keyword
    return {name: serialize(entries[keyword]) for name, keyword in keywords.items()}


def main() -> None:
    entries = build_entries(read_csv("definitions.csv"), read_csv("notes.csv"))
    if not entries:
        raise ValueError(
            "No complete kemeka entries found; refusing to replace the dataset"
        )
    rendered = render_entries(entries)
    output = Path(__file__).resolve().parents[1] / "data" / "kemeka"
    output.mkdir(parents=True, exist_ok=True)
    for name, content in rendered.items():
        (output / f"{name}.toml").write_text(content, encoding="utf-8")
    for path in output.glob("*.toml"):
        if path.stem not in rendered:
            path.unlink()
    print(f"Wrote {len(entries)} kemeka entries to {output}")


if __name__ == "__main__":
    main()
