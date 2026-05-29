import json
import yaml
from pathlib import Path
import requests
import io

# Note that this points to a specific commit. To update the mappings point to a newer commit.
lean_mappings_url = "https://raw.githubusercontent.com/leanprover/vscode-lean4/25e8fc32e34f046695978af7514b43f5b3a88a04/lean4-unicode-input/src/abbreviations.json"

custom_non_overriding_mapping = Path("custom_non_overriding_map.yml")
output_file = Path("unicode-math-symbols.yml")


def make_espanso_mappings(mappings: dict):
    espanso_mapping = {"matches": []}
    for key in sorted(mappings.keys(), key=lambda k: (k.lower(), k)):
        value = mappings[key]
        espanso_mapping["matches"].append(
            {
                "triggers": [f"\\{key}\t"],
                "replace": value,
            }
        )
    return espanso_mapping


def main():
    # Fetch the Lean mappings
    response = requests.get(lean_mappings_url)
    with io.StringIO(response.text) as tmp_lean_mapping_file:
        lean_mappings = json.load(tmp_lean_mapping_file)

    # Add the custom mapppings
    custom_mappings = yaml.load(custom_non_overriding_mapping.open('r'), yaml.SafeLoader)
    for k, v in custom_mappings.items():
        if k in lean_mappings:
            raise Exception(f"The mappingping `{k}: {v}` would overwrite the default lean mapping of `{k}: {lean_mappings[k]}`. Aborting!")
        lean_mappings[k] = v

    # Create the espanso mappings
    espanso_mappings = make_espanso_mappings(lean_mappings)
    with output_file.open('w', encoding='utf-8') as out_file:
        yaml.dump(espanso_mappings, out_file, sort_keys=False, allow_unicode=True)


if __name__ == "__main__":
    main()
