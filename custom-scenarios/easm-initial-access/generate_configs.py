"""Regenerate Scenario Wizard configuration files from ``profiles.json``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from profile_tools import ROOT, build_config, load_profiles


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "configs")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for profile_id, profile in load_profiles().items():
        target = args.output / f"{profile_id}.json"
        target.write_text(
            json.dumps(build_config(profile), indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
