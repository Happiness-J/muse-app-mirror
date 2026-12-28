#!/usr/bin/env python3
"""Turn the current release assets and local files into an idempotent upload plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unicodedata
import uuid
from pathlib import Path

import mirror_windows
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




def github_asset_key(name: str) -> str:
    """Identity GitHub uses for one release asset name.

    ``~`` is stored as ``.``. The upload API stores the name as NFC and treats
    that stored name as case-insensitive, so two different local files can
    publish as one asset.
    """
    published = mirror_windows.github_asset_filename(name)
    return unicodedata.normalize("NFC", published).casefold()


def distinct_asset_names(names: list[str]) -> list[str]:
    """Return published names, stopping when two files share one asset.

    The same published spelling, or another spelling GitHub stores as that
    asset, is rejected before either file is renamed or uploaded.
    """
    seen: dict[str, str] = {}
    published: list[str] = []
    for name in names:
        asset_name = mirror_windows.github_asset_filename(name)
        key = github_asset_key(name)
        if key in seen:
            raise RuntimeError(f"GitHub asset name {asset_name} already exists")
        seen[key] = asset_name
        published.append(asset_name)
    return published


def expected_asset_names(directory: Path) -> list[str]:
    """Final asset names for the files in one publish directory.

    This only reads the directory. The upload plan is what renames ``~`` to
    ``.``; a readiness check must not rename files before that plan runs.
    Two files that GitHub would store as one asset stop this check.
    """
    directory = Path(directory)
    names = [path.name for path in directory.iterdir() if path.is_file()]
    return sorted(distinct_asset_names(names), key=str.lower)


# The checksum list, manifest, and notes are small text files. A larger file is
# not loaded into the matcher and is not a finished release. The asset list
# printed by `gh release view` is the same kind of small text.
RELEASE_TEXT_MAX_BYTES = 1024 * 1024


def release_asset_rows(path: Path) -> list:
    """Read the release asset list, and stop past one mebibyte.

    `gh release view` prints one small list of names and states. A longer
    file is not decoded or parsed, and it is not that list.
    """
    text = release_text(path)
    try:
        rows = json.loads(text)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"release asset list is not a list of objects: {error}") from error
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise RuntimeError("release asset list is not a list of objects")
    return rows


def release_text(path: Path) -> str:
    """Read one release text file, and stop past one mebibyte.

    A checksum list, manifest, or notes file is small. A longer file is not
    decoded or parsed, and it is not a finished release.
    """
    size = path.stat().st_size
    if size > RELEASE_TEXT_MAX_BYTES:
        raise RuntimeError(f"{path.name} is more than {RELEASE_TEXT_MAX_BYTES} bytes")
    return path.read_text(encoding="utf-8")


def release_is_ready(assets_path: Path, directory: Path) -> int:
    """Return 0 only when this directory is fully stored under final names.

    A prerelease stays unpublished as latest until every local file is an
    ``uploaded`` asset and no ``uploading-`` name remains. When the checksum
    list, manifest, and notes are all present, they must name the same files
    and those stored files must be the listed bytes. A checksum line that is
    not a SHA-256 digest and a file name is not that list. A checksum list,
    manifest, or notes file past one mebibyte is not that list either. This
    check only reads the directory. A mismatched package is not a finished
    release. Anything else keeps the previous complete release on
    ``/releases/latest``.
    """
    rows = release_asset_rows(assets_path)
    by_name = {}
    for row in rows:
        name = str(row.get("name") or "")
        state = str(row.get("state") or "")
        if not name:
            raise RuntimeError("release asset is missing a name")
        by_name[name] = state
    prepared = expected_asset_names(directory)
    missing = [name for name in prepared if by_name.get(name) != "uploaded"]
    leftovers = sorted(name for name in by_name if name.startswith("uploading-"))
    mismatched = []
    checksum_path = directory / "SHA256SUMS-windows.txt"
    manifest_path = directory / "release-manifest.json"
    notes_path = directory / "release-notes.md"
    if (
        not missing
        and not leftovers
        and checksum_path.is_file()
        and manifest_path.is_file()
        and notes_path.is_file()
    ):
        try:
            checksum_text = release_text(checksum_path)
            manifest_text = release_text(manifest_path)
            notes_text = release_text(notes_path)
        except (OSError, UnicodeError, RuntimeError):
            mismatched.append("size")
        else:
            if not checksum_lines_are_sha256(checksum_text):
                mismatched.append("checksum")
            else:
                try:
                    manifest = json.loads(manifest_text)
                    mirror_windows.release_notes_match_metadata(
                        manifest,
                        notes_text,
                        checksum_text,
                    )
                except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError, KeyError, TypeError):
                    mismatched.append("manifest")
                if "manifest" not in mismatched and not release_bytes_match_checksums(directory, checksum_text):
                    mismatched.append("checksum")
    if missing or leftovers or mismatched:
        detail = []
        if missing:
            detail.append("missing " + ", ".join(missing))
        if leftovers:
            detail.append("leftover " + ", ".join(leftovers))
        if "manifest" in mismatched:
            detail.append("manifest does not match the checksum list and release notes")
        if "checksum" in mismatched:
            detail.append("checksum does not match the release files")
        if "size" in mismatched:
            detail.append(f"release text is more than {RELEASE_TEXT_MAX_BYTES} bytes")
        raise RuntimeError("release is not ready to mark latest: " + "; ".join(detail))
    return 0




def checksum_lines_are_sha256(checksums: str) -> bool:
    """Return whether every checksum line is a SHA-256 digest and a file name.

    A line that is not 64 hex characters, two spaces, and a file name is not a
    checksum. Letters in a digest may be uppercase. A list with no package line
    is not one either. The caller stops instead of treating that list as ready.
    """
    seen = False
    for line in checksums.splitlines():
        if not line.strip():
            continue
        digest, separator, filename = line.partition("  ")
        listed = digest.lower()
        if (
            not separator
            or not filename
            or len(listed) != 64
            or any(character not in "0123456789abcdef" for character in listed)
        ):
            return False
        seen = True
    return seen


def release_bytes_match_checksums(directory: Path, checksums: str) -> bool:
    """Return whether files named by the checksum list are those bytes.

    Names and digests are read only. A missing listed file, a digest that is
    not SHA-256, or different bytes is not a match. Files the list does not
    name stay with the uploaded-name check.
    """
    directory = Path(directory)
    named = False
    for line in checksums.splitlines():
        if not line.strip():
            continue
        digest, separator, filename = line.partition("  ")
        if not separator or not filename or "/" in filename or "\\" in filename or ".." in filename:
            return False
        listed = digest.lower()
        if len(listed) != 64 or any(character not in "0123456789abcdef" for character in listed):
            return False
        package = directory / filename
        if not package.is_file():
            return False
        named = True
        if hashlib.sha256(package.read_bytes()).hexdigest() != listed:
            return False
    return named


def plan_release_assets(assets_path: Path, directory: Path, temporary_name=None) -> list[dict]:
    existing_rows = release_asset_rows(assets_path)
    existing = set()
    unfinished = set()
    for row in existing_rows:
        name = str(row.get("name") or "")
        if not name:
            raise RuntimeError("release asset is missing a name")
        existing.add(name)
        if str(row.get("state") or "") != "uploaded":
            unfinished.add(name)
    local_names = [path.name for path in Path(directory).iterdir() if path.is_file()]
    distinct_asset_names(local_names)
    prepared = prepare_github_asset_names(directory)
    desired = [name for name, _path in prepared]
    distinct_asset_names(desired)
    actions = release_asset_actions(
        desired,
        existing,
        temporary_name or (lambda filename: f"uploading-{uuid.uuid4().hex}-{filename}"),
        unfinished,
    )
    by_name = {name: path for name, path in prepared}
    for action in actions:
        if action["action"] == "upload":
            action["path"] = by_name[action["name"]]
    return actions


def plan_install_script_refresh(assets_path: Path, script_path: Path, temporary_name=None) -> list[dict]:
    """Plan a replacement when the published script is not this checkout.

    ``script_path`` is the asset already on the release, not a package. The
    actions only name ``Install-Muse.ps1``. No package, checksum, manifest, or
    notes file is uploaded or deleted.
    """
    existing_rows = release_asset_rows(assets_path)
    existing = {str(row.get("name") or "") for row in existing_rows}
    published = script_path.read_text(encoding="utf-8")
    return mirror_windows.install_script_refresh_plan(
        published,
        existing,
        temporary_name or (lambda filename: f"uploading-{uuid.uuid4().hex}-{filename}"),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, help="JSON list of {name, state} already on the release")
    parser.add_argument("--directory", help="Directory containing the files to publish")
    parser.add_argument(
        "--published-script",
        help="Install-Muse.ps1 already stored on the release, compared with scripts/install-windows.ps1",
    )
    parser.add_argument(
        "--require-complete",
        action="store_true",
        help="Exit 0 only when every file is an uploaded final asset and no uploading- name remains",
    )
    args = parser.parse_args(argv)
    assets_path = Path(args.assets)
    if args.require_complete:
        if not args.directory:
            raise RuntimeError("--require-complete needs --directory")
        return release_is_ready(assets_path, Path(args.directory))
    if args.published_script:
        if args.directory:
            raise RuntimeError("--published-script does not publish a package directory")
        actions = plan_install_script_refresh(assets_path, Path(args.published_script))
    else:
        if not args.directory:
            raise RuntimeError("publish planning needs --directory")
        actions = plan_release_assets(assets_path, Path(args.directory))
    json.dump(actions, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
