#!/usr/bin/env python3
"""Turn the current release assets and local files into an idempotent upload plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path

from mirror_windows import prepare_github_asset_names, release_asset_actions



def uploaded_asset_matches(local_path: Path, created: dict) -> None:
    """Stop when GitHub did not store the bytes that were just uploaded.

    ``state`` and ``size`` can both look finished while the stored digest is
    another file. The workflow raises before it deletes the previous asset.
    A missing digest is left to the state and size check already in the workflow.
    """
    digest = str(created.get("digest") or "")
    prefix = "sha256:"
    if not digest.lower().startswith(prefix):
        return
    recorded = digest[len(prefix):].lower()
    if len(recorded) != 64 or any(character not in "0123456789abcdef" for character in recorded):
        raise RuntimeError(f"uploaded asset {local_path.name} digest is not SHA-256")
    local = hashlib.sha256(local_path.read_bytes()).hexdigest()
    if recorded != local:
        raise RuntimeError(
            f"uploaded asset {local_path.name} SHA-256 is {recorded}, not the local file {local}"
        )


def plan_release_assets(assets_path: Path, directory: Path, temporary_name=None) -> list[dict]:
    existing_rows = json.loads(assets_path.read_text(encoding="utf-8"))
    existing = {str(row["name"]) for row in existing_rows}
    prepared = prepare_github_asset_names(directory)
    desired = [name for name, _path in prepared]
    actions = release_asset_actions(
        desired,
        existing,
        temporary_name or (lambda filename: f"uploading-{uuid.uuid4().hex}-{filename}"),
    )
    by_name = {name: path for name, path in prepared}
    for action in actions:
        if action["action"] == "upload":
            action["path"] = by_name[action["name"]]
    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, help="JSON list of {name, state} already on the release")
    parser.add_argument("--directory", required=True, help="Directory containing the files to publish")
    args = parser.parse_args(argv)
    actions = plan_release_assets(Path(args.assets), Path(args.directory))
    json.dump(actions, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
