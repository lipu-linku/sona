"""All text should be edited in NocoDB! A pull request may add English
for new objects but not change the English of existing ones.

Usage: python validate_english.py <base commit>
"""

import os
import subprocess
import sys
import tomllib

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA
from utils import get_field


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout


def english(text: str, fields: list[str]) -> dict:
    inline = tomllib.loads(text).get("translations", {})
    return {f: get_field(inline, f) for f in fields}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = sys.argv[1]

    errors = []
    for config in DATA.values():
        fields = config.get("translation_fields")
        if not fields:
            continue
        pathspec = ":(glob)" + config["input"].format(id="*")
        diff = git(
            "diff", "--name-status", "--find-renames", base, "HEAD", "--", pathspec
        )
        for line in diff.splitlines():
            status, *paths = line.split("\t")
            if status[0] not in "MR":  # added or deleted objects are fine
                continue
            old_path, new_path = paths[0], paths[-1]
            old = english(git("show", f"{base}:{old_path}"), fields)
            with open(new_path, encoding="utf-8") as f:
                new = english(f.read(), fields)
            changed = [f for f in fields if old[f] != new[f]]
            if changed:
                errors.append((new_path, changed))

    for path, changed in errors:
        print(
            f"::error file={path}::English is edited in NocoDB, not here. "
            f"Revert the change to: {', '.join(changed)}"
        )
    if errors:
        sys.exit(f"{len(errors)} file(s) change English that NocoDB owns")
    print("No English changed in existing objects")


if __name__ == "__main__":
    main()
