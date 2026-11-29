"""Package the dashboard preview using the data from a local Audit Blanc export."""

import argparse
import json
import re
from pathlib import Path


def build(source: Path, variant: str) -> str:
    match = re.search(
        r'<script id="data" type="application/json">(.*?)</script>',
        source.read_text(encoding="utf-8"),
        re.DOTALL,
    )
    if not match:
        raise ValueError("The input must be a dashboard.html exported by Audit Blanc")

    data = json.loads(match.group(1))
    manifest = data["manifest"]
    manifest["target_root"] = re.split(r"[/\\]", manifest["target_root"])[-1]
    encoded = (
        json.dumps(data, ensure_ascii=True, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    directory = Path(__file__).resolve().parent
    template = (directory / "index.html").read_text(encoding="utf-8")
    for marker, part in (
        ("STYLES", (directory / "style.css").read_text(encoding="utf-8") + (directory / "variants.css").read_text(encoding="utf-8")),
        ("VARIANT", variant),
        ("DATA", encoded),
        ("SCRIPT", (directory / "app.js").read_text(encoding="utf-8")),
    ):
        template = template.replace(f"/* {marker} */", part, 1)
    return template


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="An exported Audit Blanc dashboard.html")
    parser.add_argument("output", type=Path, help="Where to write the self-contained preview")
    parser.add_argument("--variant", choices=("blend", "focus"), default="blend", help="Preview layout")
    options = parser.parse_args()
    options.output.write_text(build(options.source, options.variant), encoding="utf-8")


if __name__ == "__main__":
    main()
