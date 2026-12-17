import os
import sys
from pathlib import Path

import tomlkit

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.append(SCRIPT_DIR)

from constants import DATA, SOURCE_LANG
from utils import (
    cached_toml_read,
    deep_merge,
    load_languages,
    remove_orphaned_keys,
    source_strings,
    write_toml,
)


def main():
    langs = set(load_languages()) - {SOURCE_LANG}

    for config in DATA.values():
        if config["type"] != "locales":
            continue

        source = source_strings(config["source"])
        for field, source_data in source.items():
            for lang_id in sorted(langs):
                tr_file = Path(config["input"].format(id=field, langcode=lang_id))
                print(f"Syncing {config['source']}.{field} to {tr_file}")

                translation = cached_toml_read(tr_file) or tomlkit.document()
                deep_merge(translation, source_data, overwrite_empty=True)
                remove_orphaned_keys(translation, source_data)
                write_toml(tr_file, translation)


if __name__ == "__main__":
    main()
