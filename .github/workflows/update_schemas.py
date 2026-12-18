import os
import re
import sys
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA
from utils import object_files

SCHEMA_LINE_RE = re.compile(r"^#:schema .+$", re.MULTILINE)


def insert_or_update_schema_line(file_path: Path, schema_line: str):
    content = file_path.read_text(encoding="utf-8").splitlines()
    if content and SCHEMA_LINE_RE.match(content[0]):
        content[0] = schema_line
    else:
        content.insert(0, schema_line)
    file_path.write_text("\n".join(content) + "\n", encoding="utf-8")


def main():
    for config in DATA.values():
        # from each file in input back up to the repo root
        prefix = "/".join([".."] * (config["input"].count("/") + 1))
        for path in object_files(config).values():
            insert_or_update_schema_line(
                path, f"#:schema {prefix}/api/generated/v2/{config['schema']}"
            )


if __name__ == "__main__":
    main()
