"""Export the public-site demo data (public sources only) to a JSON file.

Usage: python scripts/export_site_data.py <output.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pensionfisc import site_export

SCHEMA = 2                 # 2: `compounding` (bool) replaced by `increase_method` in the option and financing grids


def build() -> dict:
    return {
        "schema": SCHEMA,
        "status": "Illustrative scenario tool built from public sources; not an official estimate of the Government of Pakistan.",
        "indexation": site_export.indexation_panel(),
        "transition": site_export.transition_panel(),
        "options": site_export.options_panel(),
        "financing": site_export.financing_panel(),
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.write_text(json.dumps(build(), separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
