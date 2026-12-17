#!/usr/bin/env python3
"""Turn the current release assets and local files into an idempotent upload plan."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

from mirror_windows import release_asset_actions


def plan_release_assets(assets_path: Path, directory: Path, temporary_name=None) -> list[dict]:
    existing_rows = json.loads(assets_path.read_text(encoding="utf-8"))
    existing = {str(row["name"]) for row in existing_rows}
    files = [path for path in directory.iterdir() if path.is_file()]
    desired = [path.name for path in sorted(files, key=lambda item: item.name.lower())]
    return release_asset_actions(
        desired,
        existing,
        temporary_name or (lambda filename: f"uploading-{uuid.uuid4().hex}-{filename}"),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, help="JSON list of {name, state} already on the release")
    parser.add_argument("--directory", required=True, help="Directory containing the files to publish")
    args = parser.parse_args(argv)
    directory = Path(args.directory)
    actions = plan_release_assets(Path(args.assets), directory)
    by_name = {path.name: path for path in directory.iterdir() if path.is_file()}
    for action in actions:
        if action["action"] == "upload":
            action["path"] = str(by_name[action["name"]])
    json.dump(actions, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
