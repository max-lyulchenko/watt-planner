"""Write translations/en.json from strings.json, resolving [%key:...%] references."""

import json
from pathlib import Path
import re

ROOT = Path(__file__).parent.parent / "custom_components" / "smart_charging"
REF = re.compile(r"\[%key:([^%]+)%\]")


def main() -> None:
    strings = json.loads((ROOT / "strings.json").read_text(encoding="utf-8"))

    def lookup(path: str) -> str:
        path = path.removeprefix(f"component::{ROOT.name}::")
        node = strings
        for part in path.split("::"):
            node = node[part]
        return resolve(node)

    def resolve(node):
        if isinstance(node, dict):
            return {key: resolve(value) for key, value in node.items()}
        return REF.sub(lambda m: lookup(m.group(1)), node)

    out = ROOT / "translations" / "en.json"
    out.write_text(
        json.dumps(resolve(strings), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
