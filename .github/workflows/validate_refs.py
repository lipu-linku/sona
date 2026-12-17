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
    source_strings,
)


def report_set_diff(name: str, expected: set, actual: set) -> list[str]:
    missing = expected - actual
    extra = actual - expected

    results = list()

    if missing:
        results.append(f"{name} missing keys {missing}")

    if extra:
        results.append(f"{name} has extra keys {extra}")

    return results


def main():
    """
    - Fetch langs
    - Confirm all langs exist in all types with translations
    - Fetch each type
    - Confirm each id of each type exists in all translations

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
            translations = data.get(tr_key)
            if not translations:
                error(f"{key} missing translation data")
                continue

            # confirm all listed langs are in translation data
            for err in report_set_diff(tr_key, langs, set(translations)):
                error(err)

            source = source_strings(key)

            # confirm all data have corresponding keys in translations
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

                translation = cached_toml_read(tr_file)
                if translation is None:
                    error(f"{where} could not read translation file {tr_file}")
                    continue

                field_source = source.get(field)
                if field_source is None:
                    error(f"{where}: no object in {key} has translations.{field}")
                    continue

                for err in report_set_diff(where, set(field_source), set(translation)):
                    error(err)

                for object_id, english in field_source.items():
                    if english and not translation.get(object_id, english):
                        error(f"{where} has empty key {object_id}")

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
