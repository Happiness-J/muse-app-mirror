#!/usr/bin/env python3
"""Turn the current release assets and local files into an idempotent upload plan."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

from mirror_windows import release_asset_actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, help="JSON list of {name, state} already on the release")
    parser.add_argument("--directory", required=True, help="Directory containing the files to publish")
    args = parser.parse_args(argv)
    existing_rows = json.loads(Path(args.assets).read_text(encoding="utf-8"))
    existing = {str(row["name"]) for row in existing_rows}
    directory = Path(args.directory)
    files = [path for path in directory.iterdir() if path.is_file()]
    desired = [path.name for path in sorted(files, key=lambda item: item.name.lower())]
    actions = release_asset_actions(
        desired,
        existing,
        lambda filename: f".uploading-{uuid.uuid4().hex}-{filename}",
    )
    by_name = {path.name: path for path in files}
    for action in actions:
        if action["action"] == "upload":
            action["path"] = str(by_name[action["name"]])
    json.dump(actions, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
