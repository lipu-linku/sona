import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA, SOURCE_LANG
from utils import (
    cached_toml_read,
    find_files,
    get_bound_param,
    get_path_values,
    get_unbound_param,
    is_sandbox,
    load_data,
)


def main():
    """
    - Confirm each object has exactly its type's text fields inline (English)
    - Confirm translation files only hold known languages, fields and objects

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
        tr_key = config.get("translations")
        if tr_key:
            translation_fields = config["translation_fields"]
            top_fields = {f.split(".")[0] for f in translation_fields}

            # English lives inline; every object must have every text field
            for obj_id, obj_data in data[key].items():
                inline = obj_data.get("translations", {})
                for field in sorted(top_fields - set(inline)):
                    error(f"{key} ({obj_id}): missing translations.{field}")
                for field in sorted(set(inline) - top_fields):
                    error(f"{key} ({obj_id}): unknown field translations.{field}")

            # translation files are written by nocodb_pull.py; a language may
            # translate any subset of strings, and the rest fall back to English
            tr_config = DATA[tr_key]
            input = tr_config["input"]
            output = tr_config["output"]

            filename_param = get_unbound_param(input, output)
            langcode_param = get_bound_param(input, output)
            for tr_file in find_files(input):
                values = get_path_values(input, str(tr_file))
                langcode = values[langcode_param]
                field = values[filename_param]
                where = f"{key} -> {langcode} -> {field}"

                if langcode not in langs:
                    error(f"{where}: {langcode} is not a known non-English language")
                if field not in top_fields:
                    error(f"{where}: {field} is not a text field of {key}")
                    continue

                translation = cached_toml_read(tr_file)
                if translation is None:
                    error(f"{where} could not read translation file {tr_file}")
                    continue

                for object_id, value in translation.items():
                    if object_id not in data[key]:
                        error(f"{where}: unknown object {object_id}")
                    elif not value:
                        error(f"{where}: empty translation for {object_id}")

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
