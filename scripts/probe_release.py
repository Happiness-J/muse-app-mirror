#!/usr/bin/env python3
"""Probe the latest Muse package from Microsoft Store metadata and decide whether to publish."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PRODUCT_ID = "9PPFK9B2FP5M"
DEFAULT_PACKAGE_IDENTITY = "Facebook.Muse"


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def release_tag_for(version: str) -> str:
    return f"muse-app-{version}"


def parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def resolve_dotnet() -> str:
    dotnet = os.environ.get("DOTNET_EXE") or shutil.which("dotnet")
    if not dotnet:
        raise RuntimeError("dotnet executable not found; install .NET 10 SDK or set DOTNET_EXE")
    return dotnet


def store_link_command() -> list[str]:
    dotnet = resolve_dotnet()
    dll = ROOT / "scripts" / "store-link" / "bin" / "Release" / "net10.0" / "StoreLink.dll"
    if dll.exists():
        return [dotnet, str(dll)]
    project = ROOT / "scripts" / "store-link" / "StoreLink.csproj"
    return [dotnet, "run", "--project", str(project), "-c", "Release", "--"]


STORE_LINK_TIMEOUT_SECONDS = 180


def store_link_stderr(stderr: str) -> str:
    """Keep the resolver's own error and drop its stack.

    A non-zero StoreLink exit prints the whole exception. The first lines name
    the HTTP status or the reason. Later lines are ``at StoreLink...`` frames
    whose path is this runner's checkout, including the account folder. The
    probe log and the raised stop both keep only the reason.
    """
    kept: list[str] = []
    for line in stderr.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("at ") or stripped.startswith("--- End of stack trace"):
            break
        kept.append(stripped)
    message = " ".join(kept).strip()
    if len(message) > 300:
        message = message[:300]
    return message


def store_link_http_status(message: str) -> int | None:
    """HTTP status printed by StoreLink, or none when the text has no such status.

    The resolver writes ``HTTP 429`` or ``HTTP 502`` before the reason phrase.
    A revision number or another counter that merely contains those digits is
    not a status, so it does not change how the probe names the stop.
    """
    match = re.search(r"HTTP\s+(\d{3})\b", message)
    if match is None:
        return None
    return int(match.group(1))


def classify_store_link_failure(error: BaseException) -> str:
    """Name the failure without turning it into a package.

    A timeout, a missing resolver, a non-zero exit, or a body that is not a
    package object all stop the probe. None of them is a version to publish.
    A rate limit or a gateway error keeps that name after the retries stop.
    The attempt log used to say ``rate-limit`` and the final stop then said
    ``resolver-failed``.
    """
    if isinstance(error, subprocess.TimeoutExpired):
        return "network-timeout"
    if isinstance(error, FileNotFoundError):
        return "dependency-missing"
    if isinstance(error, json.JSONDecodeError):
        return "format-changed"
    if isinstance(error, RuntimeError):
        message = str(error)
        status = store_link_http_status(message)
        if status == 429:
            return "rate-limit"
        if status in {502, 503, 504}:
            return "gateway-error"
        if "invalid JSON" in message or message.startswith("StoreLink returned invalid JSON"):
            return "format-changed"
        if "missing 'main'" in message or "main package is not an object" in message or "not an object" in message:
            return "format-changed"
        if "not four dotted numbers" in message:
            return "version-invalid"
        if "not a bundle" in message:
            return "version-invalid"
    return "resolver-failed"


def resolve_store_packages(
    product_id: str,
    package_identity: str,
    architecture: str = "neutral",
    include_dependencies: bool = False,
    attempts: int = 3,
    timeout_seconds: int = STORE_LINK_TIMEOUT_SECONDS,
    sleep=time.sleep,
    run=subprocess.run,
) -> dict:
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts}")
    command = store_link_command() + [product_id, architecture, package_identity, "--json"]
    if include_dependencies:
        command.append("--include-dependencies")

    last_error = ""
    for attempt in range(1, attempts + 1):
        print(
            f"[store-link] resolving {product_id} / {package_identity} (attempt {attempt}/{attempts})",
            flush=True,
        )
        try:
            completed = run(
                command,
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            last_error = f"timed out after {timeout_seconds}s"
            print(f"[store-link] failed: network-timeout: {last_error}", file=sys.stderr, flush=True)
            if attempt < attempts:
                sleep(5 * attempt)
            continue
        except FileNotFoundError as exc:
            # FileNotFoundError includes the missing executable's absolute path.
            # A runner log must say the resolver is missing without that path
            # or the account name inside it.
            missing = Path(exc.filename).name if exc.filename else "dotnet"
            if not missing or missing in {".", ".."} or "/" in missing or "\\" in missing:
                missing = "dotnet"
            last_error = f"resolver missing: {missing}"
            print(f"[store-link] failed: dependency-missing: {last_error}", file=sys.stderr, flush=True)
            raise RuntimeError(
                f"StoreLink failed after {attempt} attempts: {last_error}"
            ) from exc
        if completed.returncode == 0:
            try:
                data = store_link_object(completed.stdout)
            except (json.JSONDecodeError, RuntimeError) as exc:
                last_error = f"invalid JSON: {exc}"
                print(
                    f"[store-link] failed: {classify_store_link_failure(exc)}: {last_error}",
                    file=sys.stderr,
                    flush=True,
                )
                if attempt < attempts:
                    sleep(5 * attempt)
                continue
            if not isinstance(data, dict) or "main" not in data:
                last_error = "response is missing 'main'"
                print(
                    f"[store-link] failed: format-changed: {last_error}",
                    file=sys.stderr,
                    flush=True,
                )
                if attempt < attempts:
                    sleep(5 * attempt)
                continue
            return data

        last_error = f"exit={completed.returncode}: {store_link_stderr(completed.stderr)}"
        kind = classify_store_link_failure(RuntimeError(last_error))
        print(f"[store-link] failed: {kind}: {last_error}", file=sys.stderr, flush=True)
        if attempt < attempts:
            sleep(5 * attempt)

    raise RuntimeError(f"StoreLink failed after {attempts} attempts: {last_error}")


# StoreLink prints one package object. A larger stdout is not that object.
STORE_LINK_JSON_MAX_BYTES = 1024 * 1024


def store_link_object(stdout: str) -> dict:
    """Read one StoreLink JSON object, and stop past one mebibyte.

    The resolver prints a small package object. A longer stdout is not loaded
    into the JSON parser and is not a package to publish.
    """
    encoded = stdout.encode("utf-8")
    if len(encoded) > STORE_LINK_JSON_MAX_BYTES:
        raise RuntimeError(
            f"StoreLink returned invalid JSON: more than {STORE_LINK_JSON_MAX_BYTES} bytes"
        )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"StoreLink returned invalid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("StoreLink returned invalid JSON: response is not an object")
    return payload


GITHUB_REQUEST_ATTEMPTS = 3
GITHUB_GATEWAY_STATUSES = frozenset({502, 503, 504})

# A release lookup is one JSON object. A larger body is not a release.
GITHUB_JSON_MAX_BYTES = 1024 * 1024


def github_retry_delay(attempt: int, headers) -> int:
    """Seconds to wait before the next GitHub read.

    A gateway status is the only response that waits. The delay follows the
    same 5, 10, 15 pattern as the store resolver. A ``Retry-After`` number is
    used only when it is a whole number of seconds and it is longer than that
    pattern. An HTTP-date, a blank value, or a negative value stays on the
    pattern. A 429 does not reach this function.
    """
    delay = 5 * attempt
    if headers is None:
        return delay
    raw = headers.get("Retry-After") if hasattr(headers, "get") else None
    if raw is None:
        return delay
    text = str(raw).strip()
    if text.isdigit():
        return max(delay, int(text))
    return delay


def github_request(
    method: str,
    url: str,
    token: str | None,
    attempts: int = GITHUB_REQUEST_ATTEMPTS,
    sleep=time.sleep,
    open_url=None,
) -> tuple[int, dict]:
    """Read one GitHub JSON object, retrying only a gateway response.

    502, 503, and 504 are tried up to three times. A 200, a JSON 404, a 429,
    and any other status return on the first response. A 404 whose body is
    empty or not a JSON object is not a missing release. A timeout or a
    dropped connection is not a status, so it is not retried and not turned
    into a missing release. Each try uses the same GET. Nothing is published
    here.
    """
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts}")
    if method != "GET":
        raise ValueError(f"github_request only reads, got {method}")
    headers = {
        "User-Agent": "muse-app-mirror/1.0",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    opener = open_url or urllib.request.urlopen
    last_payload: dict = {"message": ""}
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(url, headers=headers, method=method)
        try:
            with opener(request, timeout=30) as response:
                raw = read_bounded(response, GITHUB_JSON_MAX_BYTES).decode("utf-8")
                return response.status, json_object(raw)
        except urllib.error.HTTPError as exc:
            try:
                body = read_bounded(exc, GITHUB_JSON_MAX_BYTES).decode("utf-8", errors="replace")
            finally:
                exc.close()
            if not body.strip():
                payload = {"message": ""}
                readable = False
            else:
                try:
                    parsed = json.loads(body)
                except json.JSONDecodeError:
                    parsed = {"message": body[:500]}
                    readable = False
                else:
                    readable = isinstance(parsed, dict)
                    if not readable:
                        parsed = {"message": body[:500]}
                payload = parsed
            last_payload = payload
            if exc.code == 404 and not readable:
                raise RuntimeError(
                    f"GitHub API returned HTTP 404 without a JSON object: {payload.get('message', '')}"
                )
            if exc.code in GITHUB_GATEWAY_STATUSES and attempt < attempts:
                print(
                    f"[github] HTTP {exc.code} (attempt {attempt}/{attempts}); retrying the same read",
                    file=sys.stderr,
                    flush=True,
                )
                sleep(github_retry_delay(attempt, exc.headers))
                continue
            return exc.code, payload
    return 504, last_payload


def json_object(raw: str) -> dict:
    """Read one JSON object. An empty body is not an object."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"GitHub API returned invalid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("GitHub API response is not a JSON object")
    return payload


def release_exists(repo: str, tag: str, token: str | None) -> bool:
    """Return whether this tag is a finished public release.

    A draft has no public assets. Treating it as present skips the download
    and never reaches the publish step that refuses a draft. Stop instead.

    A prerelease is the tag this mirror creates before every asset is stored.
    It is not ``/releases/latest``. Treating it as finished leaves that upload
    incomplete. The caller publishes again, and the existing publish step
    resumes the same tag instead of creating another one.

    A public release with no asset list, or with an empty list, has nothing
    to download. Treating it as finished skips the mirror. Stop instead.

    An ``uploading-`` name is the temporary asset used while bytes are still
    being stored. It is not a package a visitor can install. Treating that
    name as a finished asset skips the download. Stop instead.

    One exception is a public release that already stores ``uploaded`` bytes
    under every final name, including ``Install-Muse.ps1``, and whose only
    ``uploading-`` rows are also ``uploaded``. That temporary row is a leftover
    from a script refresh, not the only copy of a package. The final name is
    what a visitor installs. Stopping here never reaches the refresh step that
    deletes the leftover, so every later probe stops too. Count that release
    as present. A missing final name, a starter, or an open upload still stops.

    ``starter`` is the asset GitHub creates before those bytes are stored.
    The final name can already be present. Treating that row as uploaded
    skips the download and never reaches the publish step that refuses a
    starter. Stop instead.

    GitHub's release-asset schema names two public states: ``uploaded`` and
    ``open``. ``open`` is the asset before the upload has finished. A missing
    state is not uploaded either. Only every asset at ``uploaded`` is a
    package a visitor can install. Anything else stops.
    """
    if not repo:
        return False
    encoded_tag = urllib.parse.quote(tag, safe="")
    url = f"https://api.github.com/repos/{repo}/releases/tags/{encoded_tag}"
    status, payload = github_request("GET", url, token)
    if status == 200:
        if not isinstance(payload, dict):
            raise RuntimeError(f"GitHub release {tag} is not a JSON object")
        if payload.get("draft") is True:
            raise RuntimeError(
                f"GitHub release {tag} is a draft, so its assets are not on the public tag"
            )
        if payload.get("prerelease") is True:
            return False
        assets = payload.get("assets")
        if not isinstance(assets, list) or not assets:
            raise RuntimeError(
                f"GitHub release {tag} has no assets, so the public tag is not a finished package"
            )
        named = []
        for asset in assets:
            if not isinstance(asset, dict):
                raise RuntimeError(
                    f"GitHub release {tag} is still uploading, so the public tag is not a finished package"
                )
            named.append((str(asset.get("name") or ""), str(asset.get("state") or "")))
        final_names = {name for name, _state in named if not name.startswith("uploading-")}
        leftovers = [(name, state) for name, state in named if name.startswith("uploading-")]
        leftover_only = (
            "Install-Muse.ps1" in final_names
            and leftovers
            and all(state == "uploaded" for _name, state in leftovers)
        )
        if leftovers and not leftover_only:
            raise RuntimeError(
                f"GitHub release {tag} is still uploading, so the public tag is not a finished package"
            )
        if any(
            isinstance(asset, dict) and str(asset.get("state") or "") == "starter"
            for asset in assets
        ):
            raise RuntimeError(
                f"GitHub release {tag} still has a starter asset, so the public tag is not a finished package"
            )
        if any(
            isinstance(asset, dict) and str(asset.get("state") or "") != "uploaded"
            for asset in assets
        ):
            raise RuntimeError(
                f"GitHub release {tag} has an asset that is not uploaded, so the public tag is not a finished package"
            )
        return True
    if status == 404:
        return False
    message = payload.get("message", "") if isinstance(payload, dict) else ""
    raise RuntimeError(f"GitHub API failed while checking release {tag}: HTTP {status} {message}")


def release_manifest_asset(repo: str, tag: str, token: str | None) -> dict | None:
    """Read release-manifest.json from an existing release. Missing is not a change."""
    if not repo:
        return None
    encoded_tag = urllib.parse.quote(tag, safe="")
    url = f"https://api.github.com/repos/{repo}/releases/tags/{encoded_tag}"
    status, payload = github_request("GET", url, token)
    if status == 404:
        return None
    if status != 200:
        message = payload.get("message", "") if isinstance(payload, dict) else ""
        raise RuntimeError(f"GitHub API failed while reading release {tag}: HTTP {status} {message}")
    assets = payload.get("assets") if isinstance(payload, dict) else None
    if not isinstance(assets, list):
        raise RuntimeError(f"GitHub release {tag} did not list its assets")
    manifest_asset = next((asset for asset in assets if asset.get("name") == "release-manifest.json"), None)
    if not isinstance(manifest_asset, dict):
        return None
    download_url = manifest_asset.get("browser_download_url")
    if not isinstance(download_url, str) or not download_url.startswith("https://"):
        raise RuntimeError(f"GitHub release {tag} has no HTTPS manifest download")
    try:
        status, body = github_bytes("GET", download_url, token)
    except RuntimeError:
        return None
    if status != 200:
        return None
    try:
        manifest = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(manifest, dict):
        return None
    return manifest


# A published manifest is a small JSON object. Anything larger is not read.
MANIFEST_JSON_MAX_BYTES = 1024 * 1024


def response_content_length(response) -> int | None:
    """Return a decimal Content-Length, or None when the header is absent.

    A blank or non-decimal length is not a size. The body is not used in its
    place.
    """
    headers = getattr(response, "headers", None)
    if headers is None or not hasattr(headers, "get"):
        return None
    raw = headers.get("Content-Length")
    if raw is None:
        return None
    text = str(raw).strip()
    if not text.isdigit():
        raise RuntimeError(f"Content-Length is not a decimal byte count: {text}")
    return int(text)


def _read_chunk(response, size: int, chunks: list[bytes]) -> bytes:
    try:
        return response.read(size)
    except TypeError:
        return response.read() if not chunks else b""


def read_bounded(response, limit: int) -> bytes:
    """Read at most ``limit`` bytes. One extra byte means the body is too large.

    A chunked body stops before the next read once the cap is crossed. A body
    that only accepts ``read()`` is still capped after that one read. When
    Content-Length is present, the kept bytes must be that count. A longer
    read is not a published manifest, even if those extra bytes are JSON.
    """
    expected = response_content_length(response)
    if expected is not None and expected > limit:
        raise RuntimeError(f"response is larger than {limit} bytes")
    chunks: list[bytes] = []
    if expected is None:
        remaining = limit + 1
        while remaining > 0:
            chunk = _read_chunk(response, min(65536, remaining), chunks)
            if not chunk:
                break
            if len(chunk) > remaining:
                chunk = chunk[:remaining]
            chunks.append(chunk)
            remaining -= len(chunk)
        body = b"".join(chunks)
        if len(body) > limit:
            raise RuntimeError(f"response is larger than {limit} bytes")
        return body

    # A read that returns more than requested is already past Content-Length.
    # A short body ends when the next read is empty. Zero still checks that
    # the first read is empty, so a body is not accepted as no bytes.
    if expected == 0:
        chunk = _read_chunk(response, 1, chunks)
        if chunk:
            raise RuntimeError("size mismatch: expected 0 bytes, got at least 1")
        return b""
    remaining = expected
    while remaining > 0:
        ask = min(65536, remaining)
        chunk = _read_chunk(response, ask, chunks)
        if not chunk:
            break
        if len(chunk) > ask:
            raise RuntimeError(
                f"size mismatch: expected {expected} bytes, got at least {len(b''.join(chunks)) + len(chunk)}"
            )
        chunks.append(chunk)
        remaining -= len(chunk)
    body = b"".join(chunks)
    if len(body) != expected:
        raise RuntimeError(f"size mismatch: expected {expected} bytes, got {len(body)}")
    return body


def github_bytes(method: str, url: str, token: str | None, limit: int = MANIFEST_JSON_MAX_BYTES) -> tuple[int, bytes]:
    headers = {
        "User-Agent": "muse-app-mirror/1.0",
        "Accept": "application/octet-stream",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, read_bounded(response, limit)
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, read_bounded(exc, limit)
        finally:
            exc.close()


def package_sha256(value) -> str:
    """Return a SHA-256 hex digest, or empty when the value is not one."""
    text = str(value or "").strip().lower()
    if len(text) == 64 and all(character in "0123456789abcdef" for character in text):
        return text
    return ""


def manifest_package_sha256(manifest: dict | None) -> str:
    if not isinstance(manifest, dict):
        return ""
    windows = manifest.get("windows")
    if not isinstance(windows, dict):
        return ""
    return package_sha256(windows.get("sha256"))


def runtime_identity(package: dict) -> tuple[str, str] | None:
    """Name plus architecture for one resolved runtime package.

    A package that is not four dotted numbers, or has no name and architecture,
    is not a runtime this probe can compare.
    """
    version = str(package.get("version") or "").strip()
    parts = version.split(".")
    if len(parts) != 4 or any(not part.isdigit() or (len(part) > 1 and part.startswith("0")) for part in parts):
        return None
    name = str(package.get("name") or "").strip()
    architecture = str(package.get("architecture") or "").strip().lower()
    if not name or not architecture:
        moniker = str(package.get("packageMoniker") or "")
        pieces = moniker.split("_")
        if len(pieces) < 3:
            return None
        name = name or pieces[0]
        architecture = architecture or pieces[2].lower()
    if not name or architecture not in {"x64", "arm64"}:
        return None
    return name, architecture


def runtime_versions(packages) -> dict[str, str]:
    """Highest version for each runtime name and architecture.

    The key is ``Name/architecture``. A package this probe cannot compare is
    left out, so a missing field is not recorded as a version. No dependency
    list means there were none. A dependency value that is not a list is not
    an empty list, so the caller stops instead of calling every runtime unchanged.
    """
    if packages is None:
        packages = []
    elif not isinstance(packages, list):
        raise RuntimeError("StoreLink response dependencies are not a list.")
    versions: dict[str, tuple[tuple[int, ...], str]] = {}
    for package in packages:
        if not isinstance(package, dict):
            continue
        identity = runtime_identity(package)
        if identity is None:
            continue
        version = str(package["version"]).strip()
        key = f"{identity[0]}/{identity[1]}"
        current = versions.get(key)
        parsed = tuple(int(part) for part in version.split("."))
        if current is None or parsed > current[0]:
            versions[key] = (parsed, version)
    return {key: value[1] for key, value in sorted(versions.items())}


def published_runtime_versions(manifest: dict | None) -> dict[str, str]:
    """Runtime versions already written into a release manifest.

    An unreadable manifest has no versions. Callers then record the store
    versions without calling them a change. A dependency value that is not a
    list is not that empty case. The store probe already stops on that shape,
    and a published manifest with the same shape must stop too. Treating it as
    no published runtimes hides the difference and leaves shouldRelease false.
    """
    if not isinstance(manifest, dict):
        return {}
    windows = manifest.get("windows")
    if not isinstance(windows, dict):
        return {}
    dependencies = windows.get("dependencies")
    if dependencies is None:
        return {}
    if not isinstance(dependencies, list):
        raise RuntimeError("published manifest dependencies are not a list.")
    return runtime_versions(dependencies)


def runtime_version_changes(current: dict[str, str], published: dict[str, str]) -> list[str]:
    """Names whose store version differs from the published release.

    A runtime the published manifest does not list is not a change. A runtime
    the store no longer lists is not a change either. Only a version that moved
    is named, as ``Name/architecture published -> store``.
    """
    changes = []
    for key in sorted(set(current) & set(published)):
        if current[key] != published[key]:
            changes.append(f"{key} {published[key]} -> {current[key]}")
    return changes


def same_version_package_changed(main: dict, published_manifest: dict | None) -> bool:
    """The same version is republished only when the package bytes changed.

    Store update ids can rotate while the bundle bytes stay the same. Compare
    SHA-256 of the main package, not the update id. A missing digest on either
    side is not treated as a change, so the existing release tag still skips.
    """
    current = package_sha256(main.get("sha256"))
    published = manifest_package_sha256(published_manifest)
    if not current or not published:
        return False
    return current != published


def write_github_outputs(outputs: dict[str, str]) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        for key, value in outputs.items():
            text = str(value).replace("\r", " ").replace("\n", " ")
            handle.write(f"{key}={text}\n")



def version_tuple(value: str) -> tuple[int, ...]:
    """Four dotted numbers, compared as integers.

    The caller already rejected any other shape. A missing part is zero, so
    the comparison matches the installer. The string itself still has to be
    four parts before a probe will publish it.
    """
    parts = [int(part) for part in str(value).split(".")]
    if len(parts) > 4:
        raise ValueError(f"version {value!r} has more than four parts")
    parts.extend([0] * (4 - len(parts)))
    return tuple(parts)


def release_version_from_tag(tag: str) -> str:
    """Version inside a muse-app tag, or empty when the tag is not one."""
    prefix = "muse-app-"
    text = str(tag or "").strip()
    if not text.startswith(prefix):
        return ""
    version = text[len(prefix):]
    try:
        require_package_version(version)
    except RuntimeError:
        return ""
    return version


def latest_published_version(repo: str, token: str | None) -> str:
    """Version of the current GitHub latest release.

    An empty repo has no latest release, so there is nothing to regress
    against. Any other response, including a tag that is not muse-app plus
    four dotted numbers, stops the probe instead of being treated as no release.
    """
    if not repo:
        return ""
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    status, payload = github_request("GET", url, token)
    if status == 404:
        return ""
    if status != 200:
        message = payload.get("message", "") if isinstance(payload, dict) else ""
        raise RuntimeError(f"GitHub API failed while reading the latest release: HTTP {status} {message}")
    version = release_version_from_tag(str(payload.get("tag_name") or ""))
    if not version:
        raise RuntimeError(
            f"GitHub latest release tag is not a muse-app version: {payload.get('tag_name')!r}"
        )
    return version


def assert_not_older_than_published(version: str, published_version: str) -> None:
    """A store version older than GitHub latest is not a new package.

    The older tag may be absent because it was never published, or because it
    was removed. Publishing it would move latest backward. The same version and
    a newer version continue through the existing tag check.
    """
    if not published_version:
        return
    if version_tuple(version) < version_tuple(published_version):
        raise RuntimeError(
            f"store version {version} is older than published latest {published_version}; refusing to publish a regression"
        )


def require_package_version(version: str) -> str:
    """A publishable Muse version is four dotted numbers, like 6.36.100.0.

    A suffix, a short version, a fifth part, or a leading zero is not a
    version this mirror can tag. Callers stop instead of publishing it.
    """
    text = str(version).strip()
    parts = text.split(".")
    if len(parts) != 4 or any(not part.isdigit() or (len(part) > 1 and part.startswith("0")) for part in parts):
        raise RuntimeError(f"package version is not four dotted numbers: {version}")
    return text


def build_probe_result(
    product_id: str,
    package_identity: str,
    main: dict,
    release_tag_override: str = "",
    force: bool = False,
    release_already_exists: bool = False,
    package_changed: bool = False,
    runtime_versions_found: dict | None = None,
    runtime_changes: list[str] | None = None,
) -> dict:
    version = require_package_version(str(main["version"]))
    if not bool(main.get("bundle")):
        raise RuntimeError(
            f"package {main.get('packageMoniker', '')} is not a bundle; refusing to publish a non-bundle package"
        )
    release_tag = release_tag_override.strip() or release_tag_for(version)
    should_release = bool(force or not release_already_exists or package_changed)
    skip_reason = "" if should_release else f"release {release_tag} already exists"
    found = dict(runtime_versions_found or {})
    changes = list(runtime_changes or [])
    return {
        "generatedAt": utc_now(),
        "productId": product_id,
        "packageIdentity": package_identity,
        "version": version,
        "releaseTag": release_tag,
        "packageMoniker": main["packageMoniker"],
        "architecture": main.get("architecture", "neutral"),
        "bundle": bool(main.get("bundle")),
        "force": bool(force),
        "releaseExists": bool(release_already_exists),
        "shouldRelease": should_release,
        "skipReason": skip_reason,
        "runtimeVersions": found,
        "runtimeChanged": bool(changes),
        "runtimeChanges": changes,
    }


def catalog_package_sha256(product_id: str, main: dict, catalog=None) -> str:
    """SHA-256 from Display Catalog when it names this exact main package.

    A catalog that names a different package, or has no SHA-256, is not a
    digest for this package. Callers then keep the existing release.
    """
    if catalog is None:
        from mirror_windows import base64_sha256_to_hex, fetch_display_catalog

        catalog = fetch_display_catalog
        decode = base64_sha256_to_hex
    else:
        from mirror_windows import base64_sha256_to_hex

        decode = base64_sha256_to_hex
    try:
        info = catalog(product_id)
    except Exception as error:
        print(f"[probe] could not read Display Catalog hash: {error}", file=sys.stderr, flush=True)
        return ""
    if not isinstance(info, dict):
        return ""
    if info.get("catalogPackageMoniker") != main.get("packageMoniker"):
        return ""
    if str(info.get("hashAlgorithm") or "").upper() != "SHA256" or not info.get("hash"):
        return ""
    try:
        return package_sha256(decode(str(info["hash"])))
    except (ValueError, TypeError):
        return ""


def probe_release(
    *,
    product_id: str,
    package_identity: str,
    repo: str = "",
    token: str = "",
    release_tag: str = "",
    force: bool = False,
    resolve=resolve_store_packages,
    release_lookup=release_exists,
    manifest_lookup=release_manifest_asset,
    latest_lookup=None,
    catalog=None,
) -> dict:
    try:
        resolved = resolve(
            product_id,
            package_identity,
            architecture="neutral",
            include_dependencies=True,
        )
    except Exception as error:
        kind = classify_store_link_failure(error)
        print(f"[probe] stopped: {kind}: {error}", file=sys.stderr, flush=True)
        raise
    if not isinstance(resolved, dict):
        raise RuntimeError("StoreLink response is not an object.")
    main_package = resolved.get("main")
    if not isinstance(main_package, dict):
        raise RuntimeError("StoreLink response main package is not an object.")
    for field_name in ("version", "packageMoniker"):
        if field_name not in main_package or str(main_package.get(field_name) or "").strip() == "":
            raise RuntimeError(f"StoreLink response is missing main.{field_name}.")
    version = require_package_version(str(main_package["version"]))
    if not bool(main_package.get("bundle")):
        raise RuntimeError(
            f"package {main_package.get('packageMoniker', '')} is not a bundle; refusing to publish a non-bundle package"
        )
    try:
        found_runtimes = runtime_versions(resolved.get("dependencies"))
    except RuntimeError as error:
        print(f"[probe] stopped: format-changed: {error}", file=sys.stderr, flush=True)
        raise
    derived_tag = release_tag.strip() or release_tag_for(version)
    exists = False
    published = None
    if repo and not release_tag.strip():
        published_latest = ""
        if latest_lookup is not None:
            published_latest = latest_lookup(repo, token or None)
        assert_not_older_than_published(version, published_latest)
    if repo:
        exists = release_lookup(repo, derived_tag, token or None)
        if exists and not force:
            published = manifest_lookup(repo, derived_tag, token or None)
    if published is not None:
        main_package = dict(main_package)
        main_package["sha256"] = catalog_package_sha256(product_id, main_package, catalog=catalog)
    changed = same_version_package_changed(main_package, published)
    published_runtimes = published_runtime_versions(published)
    changes = runtime_version_changes(found_runtimes, published_runtimes) if published_runtimes else []
    if changes:
        print(
            "[probe] runtime version changed; keeping the existing release: " + "; ".join(changes),
            file=sys.stderr,
            flush=True,
        )
    return build_probe_result(
        product_id=product_id,
        package_identity=package_identity,
        main=main_package,
        release_tag_override=release_tag,
        force=force,
        release_already_exists=exists,
        package_changed=changed,
        runtime_versions_found=found_runtimes,
        runtime_changes=changes,
    )


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-id", default=os.environ.get("PRODUCT_ID", DEFAULT_PRODUCT_ID))
    parser.add_argument(
        "--package-identity",
        default=os.environ.get("PACKAGE_IDENTITY", DEFAULT_PACKAGE_IDENTITY),
    )
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument("--release-tag", default=os.environ.get("RELEASE_TAG_OVERRIDE", ""))
    parser.add_argument(
        "--force",
        action="store_true",
        default=parse_bool(os.environ.get("FORCE_RELEASE", "false")),
    )
    parser.add_argument("--output", default="probe.json")
    args = parser.parse_args(argv)

    result = probe_release(
        product_id=args.product_id,
        package_identity=args.package_identity,
        repo=args.repo,
        token=args.token,
        release_tag=args.release_tag,
        force=args.force,
        latest_lookup=latest_published_version,
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    write_github_outputs(
        {
            "should_release": "true" if result["shouldRelease"] else "false",
            "version": result["version"],
            "release_tag": result["releaseTag"],
            "package_moniker": result["packageMoniker"],
            "skip_reason": result["skipReason"],
            "runtime_changed": "true" if result["runtimeChanged"] else "false",
            "runtime_changes": "; ".join(result["runtimeChanges"]),
        }
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"probe_release.py failed: {error}", file=sys.stderr)
        raise SystemExit(1)
