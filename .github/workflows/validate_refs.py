import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA, SOURCE_LANG
from utils import is_sandbox, load_data, read_translations


def main():
    """
    - Confirm each object has exactly its type's text fields inline (English)
    - Confirm translations are of known languages, fields and objects, once each

    - Make sure no non-sandbox entry points to a sandbox entry
    """
    data = load_data()
    langs = set(data["languages"]) - {SOURCE_LANG}
    found_errs = False

    def error(msg: str):
        nonlocal found_errs
        print(msg)
        found_errs = True

    for key, config in DATA.items():
        if "translations" in config:
            translation_fields = config["translation_fields"]
            top_fields = {f.split(".")[0] for f in translation_fields}

            # English lives inline; every object must have every text field
            for obj_id, obj_data in data[key].items():
                inline = obj_data.get("translations", {})
                for field in sorted(top_fields - set(inline)):
                    error(f"{key} ({obj_id}): missing translations.{field}")
                for field in sorted(set(inline) - top_fields):
                    error(f"{key} ({obj_id}): unknown field translations.{field}")

            # written by nocodb_pull.py
            seen = set()
            for row in read_translations(config):
                where = f"{config['translations']} ({','.join(row[:3])})"
                if len(row) != 4:
                    error(f"{where}: expected 4 columns, got {len(row)}")
                    continue
                lang, obj_id, field, text = row
                if lang not in langs:
                    error(f"{where}: {lang} is not a known non-English language")
                if obj_id not in data[key]:
                    error(f"{where}: unknown object")
                if field not in translation_fields:
                    error(f"{where}: {field} is not a text field of {key}")
                if not text.strip():
                    error(f"{where}: empty translation")
                if (lang, obj_id, field) in seen:
                    error(f"{where}: duplicate translation")
                seen.add((lang, obj_id, field))

        if config.get("schema") == "word.json":
            for obj_id, obj_data in data[key].items():
                if is_sandbox(obj_data):
                    continue
                primary_glyph_id = obj_data.get("primary_glyph_id") or ""
                if len(primary_glyph_id) < 3 or not obj_data.get("glyph_ids"):
                    error(
                        f"{key} ({obj_id}): non-sandbox words need "
                        "'primary_glyph_id' and 'glyph_ids'"
                    )

        # confirm all refs have valid keys in target data
        for ref in config.get("refs", []):
            ref_key = ref["key"]
            required = ref["required"]
            nonempty = ref.get("nonempty", False)

            targets = {}
            for target in ref["to"]:
                targets.update(data.get(target, {}))

            for obj_id, obj_data in data[key].items():
                raw_refs = obj_data.get(ref_key)
                if raw_refs is None:
                    if required:
                        error(f"{key} ({obj_id}): missing required key {ref_key}")
                    continue

                if isinstance(raw_refs, str):
                    raw_refs = [raw_refs]
                    # if it isn't a str or list[str],
                    # that's a toml validation error

                if nonempty and not len(raw_refs):
                    error(f"{key} ({obj_id}): empty list {ref_key}")
                    continue

                for ref_id in raw_refs:
                    if ref_id not in targets:
                        error(
                            f"{key} ({obj_id}): unknown reference in '{ref_key}': '{ref_id}'"
                        )
                    elif not is_sandbox(obj_data) and is_sandbox(targets[ref_id]):
                        error(
                            f"{key} ({obj_id}): non-sandbox object refers to sandbox "
                            f"object in '{ref_key}': '{ref_id}'"
                        )

    if found_errs:
        sys.exit("Error(s) found while checking references in toml data")

    print("Done!")


if __name__ == "__main__":
    main()
