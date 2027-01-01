import base64
import contextlib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import tempfile
import threading
import unittest
import urllib.parse
from unittest import mock
import urllib.error
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "scripts"))

import mirror_windows  # noqa: E402
import probe_release  # noqa: E402
import publish_release_assets  # noqa: E402
import report_workflow  # noqa: E402


def script_before_unreadable_tag_status_path(script: str | bytes) -> str | bytes:
    """Restore the installer from before exit 20 hid a non-numeric status path."""
    if isinstance(script, bytes):
        return script_before_unreadable_tag_status_path(script.decode("utf-8")).encode("utf-8")
    current = (
        "    if ($status -notmatch '^[0-9]{3}$') {\n"
        "        # curl can print a local temp path when the status is not three digits.\n"
        "        # The red text is pasted into issues, so hide that path before exit 20.\n"
        "        $status = Hide-LocalPath -Text $status\n"
        "        Stop-Install -Code 20 -Message \"Could not read the GitHub response for -ReleaseTag."
    )
    previous = (
        "    if ($status -notmatch '^[0-9]{3}$') {\n"
        "        Stop-Install -Code 20 -Message \"Could not read the GitHub response for -ReleaseTag."
    )
    if current not in script:
        return script
    return script.replace(current, previous, 1)


def script_before_other_tag_status_certificate(script: str | bytes) -> str | bytes:
    """Restore the installer text from before exit 24 named certificate checking."""
    if isinstance(script, bytes):
        return script_before_other_tag_status_certificate(script.decode("utf-8")).encode("utf-8")
    script = script_before_unreadable_tag_status_path(script)
    current = "Check the network and run the same command again. Do not turn certificate checking off. Nothing was downloaded and nothing was installed."
    previous = "Check the network and run the same command again. Nothing was downloaded and nothing was installed."
    if current not in script:
        return script
    return script.replace(current, previous, 1)


def script_before_checksum_mismatch_removal(script: str | bytes) -> str | bytes:
    """Restore the installer text from before a checksum mismatch removed that file."""
    if isinstance(script, bytes):
        return script_before_checksum_mismatch_removal(script.decode("utf-8")).encode("utf-8")
    script = script_before_other_tag_status_certificate(script)
    script = script_before_download_target_guard(script)
    old = """        if ($actualHash -ne $expectedHash) {
            # A failed copy left in this folder fails the next run the same way.
            # Remove only this file. The checksum list and the other packages stay.
            Remove-Item -LiteralPath $filePath -Force -ErrorAction SilentlyContinue
            if (Test-Path -LiteralPath $filePath) {
                Stop-Install -Code 43 -Message "SHA-256 mismatch for $fileName. Expected $expectedHash, got $actualHash. That file is still in this folder because it could not be removed. Close Muse, File Explorer preview, and any antivirus scan of this folder, then delete $fileName and run this script again. No package was installed."
            }
            Stop-Install -Code 43 -Message "SHA-256 mismatch for $fileName. Expected $expectedHash, got $actualHash. That file was removed. Download it again into this same folder, then run this script again. Files that already match are kept. No package was installed."
        }
"""
    previous = """        if ($actualHash -ne $expectedHash) {
            Stop-Install -Code 43 -Message "SHA-256 mismatch for $fileName. Expected $expectedHash, got $actualHash. Delete that file, download it again, and run this script again. No package was installed."
        }
"""
    if old not in script:
        raise AssertionError("current checksum mismatch removal is missing")
    return script.replace(old, previous, 1)


def script_before_tls_and_disk_retry_wording(script: str | bytes) -> str | bytes:
    """Restore the installer text from before exit 60 and 23 stopped saying six attempts."""
    if isinstance(script, bytes):
        return script_before_tls_and_disk_retry_wording(script.decode("utf-8")).encode("utf-8")
    script = script_before_dns_retry_wording(script)
    return script.replace(
        "Could not download $FileName (curl.exe exit 60). Windows 10 curl 7.55.1 does not retry a TLS certificate check, so this was one try. ",
        "Could not download $FileName after 6 attempts (curl.exe exit 60). ",
        1,
    ).replace(
        "Could not download $FileName (curl.exe exit 23). Windows 10 curl 7.55.1 does not retry a write that the disk could not finish, so this was one try. ",
        "Could not download $FileName after 6 attempts (curl.exe exit 23). ",
        1,
    )


class ProbeReleaseTests(unittest.TestCase):
    def test_release_tag_for_version(self):
        self.assertEqual(probe_release.release_tag_for("6.22.0.0"), "muse-app-6.22.0.0")

    def test_parse_bool(self):
        for value in ("true", "TRUE", "1", "yes", "on"):
            self.assertTrue(probe_release.parse_bool(value))
        for value in ("false", "0", "no", "off", ""):
            self.assertFalse(probe_release.parse_bool(value))

    def test_build_probe_result_first_release(self):
        main = {"version": "6.22.0.0", "packageMoniker": "Facebook.Muse_6.22.0.0_neutral_~_8xx8rvfyw5nnt", "architecture": "neutral", "bundle": True}
        result = probe_release.build_probe_result("9PPFK9B2FP5M", "Facebook.Muse", main)
        self.assertTrue(result["shouldRelease"])
        self.assertEqual(result["releaseTag"], "muse-app-6.22.0.0")
        self.assertEqual(result["skipReason"], "")

    def test_build_probe_result_existing_release(self):
        main = {"version": "6.22.0.0", "packageMoniker": "Facebook.Muse_6.22.0.0_neutral_~_8xx8rvfyw5nnt", "bundle": True}
        result = probe_release.build_probe_result(
            "9PPFK9B2FP5M", "Facebook.Muse", main, release_already_exists=True
        )
        self.assertFalse(result["shouldRelease"])
        self.assertIn("already exists", result["skipReason"])
        self.assertEqual(result["runtimeVersions"], {})
        self.assertFalse(result["runtimeChanged"])
        self.assertEqual(result["runtimeChanges"], [])

    def test_build_probe_result_force(self):
        main = {"version": "6.22.0.0", "packageMoniker": "Facebook.Muse_6.22.0.0_neutral_~_8xx8rvfyw5nnt", "bundle": True}
        result = probe_release.build_probe_result(
            "9PPFK9B2FP5M", "Facebook.Muse", main, force=True, release_already_exists=True
        )
        self.assertTrue(result["shouldRelease"])
        self.assertEqual(result["skipReason"], "")

    def test_build_probe_result_tag_override(self):
        main = {"version": "6.22.0.0", "packageMoniker": "Facebook.Muse_6.22.0.0_neutral_~_8xx8rvfyw5nnt", "bundle": True}
        result = probe_release.build_probe_result(
            "9PPFK9B2FP5M", "Facebook.Muse", main, release_tag_override="muse-app-custom"
        )
        self.assertEqual(result["releaseTag"], "muse-app-custom")
        self.assertEqual(result["version"], "6.22.0.0")


    def test_runtime_version_change_is_recorded_and_does_not_republish(self):
        current = {
            "Microsoft.WindowsAppRuntime.2/x64": "2.8.0.0",
            "Microsoft.WindowsAppRuntime.2/arm64": "2.7.2.0",
        }
        published = {
            "Microsoft.WindowsAppRuntime.2/x64": "2.7.2.0",
            "Microsoft.WindowsAppRuntime.2/arm64": "2.7.2.0",
            "Microsoft.WindowsAppRuntime.2/neutral": "2.7.2.0",
        }
        self.assertEqual(
            probe_release.runtime_version_changes(current, published),
            ["Microsoft.WindowsAppRuntime.2/x64 2.7.2.0 -> 2.8.0.0"],
        )
        self.assertEqual(probe_release.runtime_version_changes(current, {}), [])
        packages = [
            {"version": "2.7.2.0", "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe"},
            {"version": "2.8.0.0", "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.8.0.0_x64__8wekyb3d8bbwe"},
            {"version": "2.7.2.0", "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe"},
            {"version": "not-a-version", "packageMoniker": "Other_1_x64__publisher"},
            "not-a-package",
        ]
        self.assertEqual(
            probe_release.runtime_versions(packages),
            {
                "Microsoft.WindowsAppRuntime.2/arm64": "2.7.2.0",
                "Microsoft.WindowsAppRuntime.2/x64": "2.8.0.0",
            },
        )

        def resolve(*_args, **kwargs):
            self.assertTrue(kwargs.get("include_dependencies"))
            return {
                "main": {
                    "version": "6.36.100.0",
                    "packageMoniker": "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt",
                    "architecture": "neutral",
                    "bundle": True,
                },
                "dependencies": [
                    {
                        "version": "2.8.0.0",
                        "architecture": "x64",
                        "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.8.0.0_x64__8wekyb3d8bbwe",
                    },
                    {
                        "version": "2.7.2.0",
                        "architecture": "arm64",
                        "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe",
                    },
                ],
            }

        published_manifest = {
            "windows": {
                "sha256": "ab" * 32,
                "dependencies": [
                    {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "x64"},
                    {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "arm64"},
                ],
            }
        }
        probe = probe_release.probe_release(
            product_id="9PPFK9B2FP5M",
            package_identity="Facebook.Muse",
            repo="example/mirror",
            resolve=resolve,
            release_lookup=lambda *_args: True,
            manifest_lookup=lambda *_args: published_manifest,
            catalog=lambda _product: {},
        )
        self.assertFalse(probe["shouldRelease"])
        self.assertEqual(probe["skipReason"], "release muse-app-6.36.100.0 already exists")
        self.assertTrue(probe["runtimeChanged"])
        self.assertEqual(probe["runtimeChanges"], ["Microsoft.WindowsAppRuntime.2/x64 2.7.2.0 -> 2.8.0.0"])
        self.assertEqual(probe["runtimeVersions"]["Microsoft.WindowsAppRuntime.2/arm64"], "2.7.2.0")

    def test_dependency_response_that_is_not_a_list_stops(self):
        """A dependency value that is not a list is not an empty dependency list.

        An empty list still means the store named no runtime, so a published
        runtime is not called a change. A string, object, or other value stops
        before the tag check. It must not be recorded as unchanged.
        """
        main = {
            "version": "6.36.100.0",
            "packageMoniker": "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt",
            "architecture": "neutral",
            "bundle": True,
        }
        published_manifest = {
            "windows": {
                "dependencies": [
                    {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "x64"},
                ],
            }
        }

        def release_lookup(*_args):
            raise AssertionError("a dependency value that is not a list must not check the release")

        for dependencies in ("", "not-a-list", {"name": "Microsoft.WindowsAppRuntime.2"}, 1):
            def resolve(*_args, dependencies=dependencies, **_kwargs):
                return {"main": dict(main), "dependencies": dependencies}

            with self.assertRaisesRegex(RuntimeError, "dependencies are not a list"):
                probe_release.probe_release(
                    product_id="9PPFK9B2FP5M",
                    package_identity="Facebook.Muse",
                    repo="example/mirror",
                    resolve=resolve,
                    release_lookup=release_lookup,
                    manifest_lookup=lambda *_args: published_manifest,
                )

        def resolve_empty(*_args, **_kwargs):
            return {"main": dict(main), "dependencies": []}

        empty = probe_release.probe_release(
            product_id="9PPFK9B2FP5M",
            package_identity="Facebook.Muse",
            repo="example/mirror",
            resolve=resolve_empty,
            release_lookup=lambda *_args: True,
            manifest_lookup=lambda *_args: published_manifest,
            catalog=lambda _product: {},
        )
        self.assertFalse(empty["shouldRelease"])
        self.assertEqual(empty["runtimeVersions"], {})
        self.assertFalse(empty["runtimeChanged"])
        self.assertEqual(empty["runtimeChanges"], [])
        self.assertEqual(probe_release.runtime_versions(None), {})

        def published_not_a_list(*_args):
            return {
                "windows": {
                    "dependencies": {"name": "Microsoft.WindowsAppRuntime.2"},
                }
            }

        with self.assertRaisesRegex(RuntimeError, "published manifest dependencies are not a list"):
            probe_release.probe_release(
                product_id="9PPFK9B2FP5M",
                package_identity="Facebook.Muse",
                repo="example/mirror",
                resolve=resolve_empty,
                release_lookup=lambda *_args: True,
                manifest_lookup=published_not_a_list,
                catalog=lambda _product: {},
            )

    def test_older_store_version_does_not_publish(self):
        """A store version below GitHub latest is not a missing release.

        The older tag can be absent. Publishing it would move latest backward.
        The latest lookup failing is also a stop, not a new version. A newer
        store version still reaches the tag check. A manual tag override does
        not ask for latest, so a forced older tag stays a separate decision.
        """

        def resolve(version):
            def run(*_args, **_kwargs):
                return {
                    "main": {
                        "version": version,
                        "packageMoniker": f"Facebook.Muse_{version}_neutral_~_8xx8rvfyw5nnt",
                        "architecture": "neutral",
                        "bundle": True,
                    }
                }

            return run

        lookups = {"release": 0, "latest": []}

        def release_lookup(*_args):
            lookups["release"] += 1
            return False

        def latest_lookup(repo, token):
            lookups["latest"].append((repo, token))
            return "6.36.100.0"

        with self.assertRaisesRegex(RuntimeError, "older than published latest 6.36.100.0"):
            probe_release.probe_release(
                product_id="9PPFK9B2FP5M",
                package_identity="Facebook.Muse",
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve("6.31.0.0"),
                release_lookup=release_lookup,
                latest_lookup=latest_lookup,
            )
        self.assertEqual(lookups["release"], 0)
        self.assertEqual(lookups["latest"], [("Happiness-J/muse-app-mirror", None)])

        lookups["latest"].clear()
        probe = probe_release.probe_release(
            product_id="9PPFK9B2FP5M",
            package_identity="Facebook.Muse",
            repo="Happiness-J/muse-app-mirror",
            resolve=resolve("6.37.0.0"),
            release_lookup=release_lookup,
            latest_lookup=latest_lookup,
        )
        self.assertTrue(probe["shouldRelease"])
        self.assertFalse(probe["releaseExists"])
        self.assertEqual(probe["version"], "6.37.0.0")
        self.assertEqual(lookups["release"], 1)

        def latest_down(*_args):
            raise RuntimeError("GitHub API failed while reading the latest release: HTTP 403")

        lookups["release"] = 0
        with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
            probe_release.probe_release(
                product_id="9PPFK9B2FP5M",
                package_identity="Facebook.Muse",
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve("6.37.0.0"),
                release_lookup=release_lookup,
                latest_lookup=latest_down,
            )
        self.assertEqual(lookups["release"], 0)

        def refuse_latest(*_args):
            raise AssertionError("a tag override must not read GitHub latest")

        probe = probe_release.probe_release(
            product_id="9PPFK9B2FP5M",
            package_identity="Facebook.Muse",
            repo="Happiness-J/muse-app-mirror",
            release_tag="muse-app-6.31.0.0",
            resolve=resolve("6.31.0.0"),
            release_lookup=release_lookup,
            latest_lookup=refuse_latest,
        )
        self.assertEqual(probe["releaseTag"], "muse-app-6.31.0.0")
        self.assertFalse(probe["releaseExists"])
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("商店版本低于 GitHub latest", architecture)
        self.assertIn("不把这个更旧、且标签可能不存在的版本当成新包发布", architecture)

    def test_latest_release_reader_rejects_bad_bodies(self):
        class Response:
            def __init__(self, status, body):
                self.status = status
                self._body = body.encode("utf-8")

            def read(self):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_url(request, timeout=30):
            self.assertEqual(timeout, 30)
            self.assertTrue(request.full_url.endswith("/releases/latest"))
            code, body = open_url.response
            if code != 200:
                error = urllib.error.HTTPError(request.full_url, code, "error", hdrs=None, fp=io.BytesIO(body.encode("utf-8")))
                original_read = error.read

                def read_and_close():
                    try:
                        return original_read()
                    finally:
                        error.close()

                error.read = read_and_close
                raise error
            return Response(code, body)

        with mock.patch.object(probe_release.urllib.request, "urlopen", open_url):
            open_url.response = (200, json.dumps({"tag_name": "muse-app-6.36.100.0"}))
            self.assertEqual(probe_release.latest_published_version("example/mirror", None), "6.36.100.0")
            open_url.response = (404, json.dumps({"message": "Not Found"}))
            self.assertEqual(probe_release.latest_published_version("example/mirror", None), "")
            open_url.response = (200, json.dumps({"tag_name": "draft-note"}))
            with self.assertRaisesRegex(RuntimeError, "not a muse-app version"):
                probe_release.latest_published_version("example/mirror", None)
            open_url.response = (403, json.dumps({"message": "API rate limit exceeded"}))
            with self.assertRaisesRegex(RuntimeError, "HTTP 403 API rate limit exceeded"):
                probe_release.latest_published_version("example/mirror", None)
        self.assertEqual(probe_release.latest_published_version("", None), "")

    def test_draft_release_stops_and_prerelease_is_not_finished(self):
        """A draft or unfinished prerelease is not a published Muse package.

        ``release_exists`` used to return true for any HTTP 200. A draft then
        set ``shouldRelease`` false, so the download never ran and the publish
        step never saw the draft. A prerelease is the tag created before the
        assets are stored. Counting it as finished left ``/releases/latest``
        on the previous package. A draft stops. A prerelease is not present,
        so the same tag is published again. A ``starter`` asset keeps the
        final name before its bytes are stored. Counting that name as
        uploaded skips the download. A starter stops. GitHub's public asset
        states are ``uploaded`` and ``open``. An ``open`` asset, or an asset
        with no state, is not uploaded. Counting either as finished skips the
        download. Only ``uploaded`` is a finished package.
        """

        def release_body(tag, **flags):
            body = {
                "tag_name": tag,
                "draft": False,
                "prerelease": False,
                "assets": [{"name": "release-manifest.json", "state": "uploaded"}],
            }
            body.update(flags)
            return body

        class Response:
            def __init__(self, status, body):
                self.status = status
                self._body = body.encode("utf-8")
                self.headers = {}

            def read(self, _size=-1):
                data = self._body
                self._body = b""
                return data

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_url(request, timeout=30):
            self.assertEqual(timeout, 30)
            self.assertIn("/releases/tags/muse-app-7.19.0.0", request.full_url)
            code, body = open_url.response
            if code != 200:
                raise urllib.error.HTTPError(
                    request.full_url,
                    code,
                    "error",
                    hdrs=None,
                    fp=io.BytesIO(body.encode("utf-8")),
                )
            return Response(code, body)

        with mock.patch.object(probe_release.urllib.request, "urlopen", open_url):
            open_url.response = (
                200,
                json.dumps(release_body("muse-app-7.19.0.0")),
            )
            self.assertTrue(
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            )
            open_url.response = (
                200,
                json.dumps(release_body("muse-app-7.19.0.0", draft=True)),
            )
            with self.assertRaisesRegex(RuntimeError, "is a draft"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body("muse-app-7.19.0.0", prerelease=True)),
            )
            self.assertFalse(
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            )
            open_url.response = (
                200,
                json.dumps(release_body("muse-app-7.19.0.0", assets=[])),
            )
            with self.assertRaisesRegex(RuntimeError, "has no assets"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[{"name": "uploading-deadbeef-Install-Muse.ps1"}],
                )),
            )
            with self.assertRaisesRegex(RuntimeError, "still uploading"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[
                        {"name": "Install-Muse.ps1", "state": "uploaded"},
                        {"name": "release-manifest.json", "state": "uploaded"},
                        {
                            "name": "uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1",
                            "state": "uploaded",
                        },
                    ],
                )),
            )
            self.assertTrue(
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            )
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[
                        {"name": "release-manifest.json", "state": "uploaded"},
                        {
                            "name": "uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1",
                            "state": "uploaded",
                        },
                    ],
                )),
            )
            with self.assertRaisesRegex(RuntimeError, "still uploading"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[
                        {"name": "Install-Muse.ps1", "state": "uploaded"},
                        {
                            "name": "uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1",
                            "state": "starter",
                        },
                    ],
                )),
            )
            with self.assertRaisesRegex(RuntimeError, "still uploading"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[{"name": "release-manifest.json", "state": "starter"}],
                )),
            )
            with self.assertRaisesRegex(RuntimeError, "starter asset"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[{"name": "release-manifest.json", "state": "open"}],
                )),
            )
            with self.assertRaisesRegex(RuntimeError, "not uploaded"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps(release_body(
                    "muse-app-7.19.0.0",
                    assets=[{"name": "release-manifest.json"}],
                )),
            )
            with self.assertRaisesRegex(RuntimeError, "not uploaded"):
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            open_url.response = (
                200,
                json.dumps({
                    "tag_name": "muse-app-7.19.0.0",
                    "draft": False,
                    "prerelease": False,
                    "assets": [{
                        "name": "release-manifest.json",
                        "state": "uploaded",
                    }],
                }),
            )
            self.assertTrue(
                probe_release.release_exists("example/mirror", "muse-app-7.19.0.0", None)
            )

        def resolve(*_args, **_kwargs):
            return {
                "main": {
                    "version": "7.19.0.0",
                    "packageMoniker": "Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt",
                    "architecture": "neutral",
                    "bundle": True,
                }
            }

        seen = {}

        def lookup(repo, tag, token):
            seen["tag"] = tag
            return False

        probe = probe_release.probe_release(
            product_id="9PPFK9B2FP5M",
            package_identity="Facebook.Muse",
            repo="example/mirror",
            resolve=resolve,
            release_lookup=lookup,
            latest_lookup=lambda *_args: "7.19.0.0",
        )
        self.assertEqual(seen["tag"], "muse-app-7.19.0.0")
        self.assertTrue(probe["shouldRelease"])
        self.assertFalse(probe["releaseExists"])
        self.assertEqual(probe["skipReason"], "")

    def test_probe_stops_when_release_lookup_fails(self):
        def resolve(*_args, **_kwargs):
            return {
                "main": {
                    "version": "6.31.0.0",
                    "packageMoniker": "Facebook.Muse_6.31.0.0_neutral_~_8xx8rvfyw5nnt",
                    "architecture": "neutral",
                    "bundle": True,
                }
            }

        def lookup(*_args):
            raise urllib.error.URLError("429 rate limit")

        def current_latest(*_args):
            return "6.31.0.0"

        with self.assertRaises(urllib.error.URLError):
            probe_release.probe_release(
                product_id="9PPFK9B2FP5M",
                package_identity="Facebook.Muse",
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve,
                release_lookup=lookup,
                latest_lookup=current_latest,
            )

    def test_github_request_rejects_empty_or_non_object_json(self):
        class Response:
            def __init__(self, body):
                self.status = 200
                self._body = body.encode("utf-8")

            def read(self):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        url = "https://api.github.com/repos/example/mirror/releases/tags/muse-app-1"
        for body in ("", "null", "[]", '"release"'):
            with mock.patch.object(probe_release.urllib.request, "urlopen", lambda *_args, **_kwargs: Response(body)):
                with self.assertRaises(RuntimeError):
                    probe_release.github_request("GET", url, None)
                with self.assertRaises(RuntimeError):
                    probe_release.release_exists("example/mirror", "muse-app-1", None)

    def test_probe_result_keeps_a_long_package_moniker(self):
        moniker = "Facebook.Muse_" + ("6" * 4000)
        main = {"version": "6.33.100.0", "packageMoniker": moniker, "architecture": "neutral", "bundle": True}
        result = probe_release.build_probe_result("9PPFK9B2FP5M", "Facebook.Muse", main)
        self.assertEqual(result["packageMoniker"], moniker)
        self.assertEqual(result["version"], "6.33.100.0")

    def test_probe_stops_on_bad_version_non_bundle_and_missing_fields(self):
        base = {
            "version": "6.36.100.0",
            "packageMoniker": "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt",
            "architecture": "neutral",
            "bundle": True,
        }

        def resolve_with(main):
            def resolve(*_args, **_kwargs):
                return {"main": main}

            return resolve

        def lookup(*_args):
            raise AssertionError("a rejected store package must not check GitHub")

        for version in ("6.36.100.0-preview", "6.36", "6.36.100.0.1", "06.36.100.0", ""):
            with self.assertRaises(RuntimeError) as caught:
                probe_release.probe_release(
                    product_id="9PPFK9B2FP5M",
                    package_identity="Facebook.Muse",
                    repo="Happiness-J/muse-app-mirror",
                    resolve=resolve_with({**base, "version": version}),
                    release_lookup=lookup,
                )
            self.assertTrue(
                "not four dotted numbers" in str(caught.exception) or "missing main.version" in str(caught.exception),
                str(caught.exception),
            )
        with self.assertRaisesRegex(RuntimeError, "not a bundle"):
            probe_release.probe_release(
                product_id="9PPFK9B2FP5M",
                package_identity="Facebook.Muse",
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve_with({**base, "bundle": False}),
                release_lookup=lookup,
            )
        for field_name in ("version", "packageMoniker"):
            incomplete = dict(base)
            del incomplete[field_name]
            with self.assertRaisesRegex(RuntimeError, f"missing main.{field_name}"):
                probe_release.probe_release(
                    product_id="9PPFK9B2FP5M",
                    package_identity="Facebook.Muse",
                    repo="Happiness-J/muse-app-mirror",
                    resolve=resolve_with(incomplete),
                    release_lookup=lookup,
                )

    def test_github_request_retries_gateway_then_returns_the_release(self):
        """A 502 is tried again. The later 200 is the release, not a new tag."""
        calls = {"n": 0, "sleep": [], "methods": []}

        class Response:
            status = 200

            def read(self):
                return b'{"tag_name":"muse-app-7.19.0.0"}'

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_url(request, timeout=30):
            calls["n"] += 1
            calls["methods"].append(request.get_method())
            self.assertEqual(timeout, 30)
            self.assertTrue(request.full_url.endswith("/releases/latest"))
            if calls["n"] == 1:
                error = urllib.error.HTTPError(
                    request.full_url,
                    502,
                    "Bad Gateway",
                    hdrs={"Retry-After": "8"},
                    fp=io.BytesIO(b'{"message":"gateway"}'),
                )
                raise error
            return Response()

        status, payload = probe_release.github_request(
            "GET",
            "https://api.github.com/repos/example/mirror/releases/latest",
            None,
            attempts=3,
            sleep=calls["sleep"].append,
            open_url=open_url,
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["tag_name"], "muse-app-7.19.0.0")
        self.assertEqual(calls["n"], 2)
        self.assertEqual(calls["methods"], ["GET", "GET"])
        self.assertEqual(calls["sleep"], [8])

    def test_github_request_does_not_retry_rate_limit_or_missing_tag(self):
        """429 and 404 stop on the first response. Neither becomes a release."""
        for code, body in ((429, b'{"message":"rate limit"}'), (404, b'{"message":"Not Found"}')):
            calls = {"n": 0, "sleep": []}

            def open_url(request, timeout=30, code=code, body=body):
                calls["n"] += 1
                self.assertEqual(request.get_method(), "GET")
                self.assertEqual(timeout, 30)
                raise urllib.error.HTTPError(
                    request.full_url,
                    code,
                    "stop",
                    hdrs={"Retry-After": "1"},
                    fp=io.BytesIO(body),
                )

            status, payload = probe_release.github_request(
                "GET",
                "https://api.github.com/repos/example/mirror/releases/tags/muse-app-7.19.0.0",
                None,
                attempts=3,
                sleep=calls["sleep"].append,
                open_url=open_url,
            )
            self.assertEqual(status, code)
            self.assertIn("message", payload)
            self.assertEqual(calls["n"], 1)
            self.assertEqual(calls["sleep"], [])

    def test_github_request_stops_after_three_gateway_reads(self):
        """Three 503 responses stop. The waits are 5s then 10s, and no tag is written."""
        calls = {"n": 0, "sleep": []}

        def open_url(request, timeout=30):
            calls["n"] += 1
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(timeout, 30)
            raise urllib.error.HTTPError(
                request.full_url,
                503,
                "unavailable",
                hdrs={"Retry-After": "soon"},
                fp=io.BytesIO(b"not-json"),
            )

        status, payload = probe_release.github_request(
            "GET",
            "https://api.github.com/repos/example/mirror/releases/latest",
            None,
            sleep=calls["sleep"].append,
            open_url=open_url,
        )
        self.assertEqual(status, 503)
        self.assertEqual(payload, {"message": "not-json"})
        self.assertEqual(calls["n"], 3)
        self.assertEqual(calls["sleep"], [5, 10])
        with self.assertRaises(ValueError):
            probe_release.github_request("POST", "https://example.test/releases", None, attempts=1)

    def test_github_retry_delay_uses_a_longer_retry_after(self):
        self.assertEqual(probe_release.github_retry_delay(1, {"Retry-After": "12"}), 12)
        self.assertEqual(probe_release.github_retry_delay(2, {"Retry-After": "3"}), 10)
        self.assertEqual(probe_release.github_retry_delay(1, {"Retry-After": "-4"}), 5)
        self.assertEqual(probe_release.github_retry_delay(1, None), 5)

    def test_malformed_not_found_does_not_publish_a_newer_store_version(self):
        """An empty or unreadable 404 is not proof the repository has no release.

        A newer store package used to pass the latest-version check and then
        publish, because any HTTP 404 was treated as a missing tag.
        """

        def resolve(*_args, **_kwargs):
            return {
                "main": {
                    "version": "7.20.0.0",
                    "packageMoniker": "Facebook.Muse_7.20.0.0_neutral_~_8xx8rvfyw5nnt",
                    "architecture": "neutral",
                    "bundle": True,
                }
            }

        def open_url(request, timeout=30):
            self.assertEqual(timeout, 30)
            self.assertEqual(request.get_method(), "GET")
            raise urllib.error.HTTPError(
                request.full_url,
                404,
                "missing",
                hdrs=None,
                fp=io.BytesIO(b""),
            )

        with mock.patch.object(probe_release.urllib.request, "urlopen", open_url):
            with self.assertRaises(RuntimeError):
                probe_release.probe_release(
                    product_id="9PPFK9B2FP5M",
                    package_identity="Facebook.Muse",
                    repo="example/mirror",
                    resolve=resolve,
                    latest_lookup=probe_release.latest_published_version,
                    release_lookup=probe_release.release_exists,
                )

    def test_github_request_stops_when_the_body_is_over_one_mebibyte(self):
        """A release lookup is one JSON object. A larger body is not a release.

        The stand-in offers one extra byte past the cap. That byte is not read,
        and the lookup stops instead of treating the prefix as a missing tag.
        """

        class Huge:
            status = 200
            sent = 0

            def read(self, size=-1):
                if size is None or size < 0:
                    size = probe_release.GITHUB_JSON_MAX_BYTES + 2
                if self.sent > probe_release.GITHUB_JSON_MAX_BYTES:
                    raise AssertionError("oversized GitHub JSON was read past the cap")
                if self.sent == probe_release.GITHUB_JSON_MAX_BYTES + 1:
                    return b""
                take = min(size, probe_release.GITHUB_JSON_MAX_BYTES + 1 - self.sent)
                self.sent += take
                return b"{" * take

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with mock.patch.object(probe_release.urllib.request, "urlopen", lambda *_args, **_kwargs: Huge()):
            with self.assertRaisesRegex(RuntimeError, "larger than"):
                probe_release.release_exists("example/mirror", "muse-app-1", None)

    def test_github_request_rejects_malformed_json(self):
        class Response:
            status = 200

            def read(self):
                return b"{not-json"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with mock.patch.object(probe_release.urllib.request, "urlopen", lambda *_args, **_kwargs: Response()):
            with self.assertRaises(RuntimeError):
                probe_release.release_exists("example/mirror", "muse-app-1", None)

    def test_store_selection_rejects_bad_versions_offline(self):
        dotnet = os.environ.get("DOTNET_EXE") or shutil.which("dotnet")
        if not dotnet:
            self.skipTest("dotnet is not installed")
        store_project = ROOT / "scripts" / "store-link" / "StoreLink.csproj"
        selection_project = ROOT / "tests" / "store_link_selection" / "StoreLinkSelection.csproj"
        build = subprocess.run(
            [dotnet, "build", str(store_project), "-c", "Release", "--nologo"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        dll = ROOT / "scripts" / "store-link" / "bin" / "Release" / "net10.0" / "StoreLink.dll"
        self.assertTrue(dll.is_file())
        run = subprocess.run(
            [dotnet, "run", "--project", str(selection_project), "-c", "Release", "--", str(dll)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("OK only a bad version selects nothing", run.stdout)
        self.assertIn("OK bad dependency version is dropped", run.stdout)
        self.assertIn("OK the known publisher wins when the other bundle is listed first", run.stdout)
        self.assertIn("OK a newer bundle still wins over the known publisher", run.stdout)
        self.assertIn("OK the known publisher wins an x64 tie when the other package is listed first", run.stdout)
        self.assertIn("OK a newer x64 package still wins over the known publisher", run.stdout)
        self.assertIn("OK a neutral probe with no bundle keeps the known publisher when loose versions tie", run.stdout)
        self.assertNotIn("FAIL ", run.stdout)


class MirrorHelperTests(unittest.TestCase):
    def test_version_tuple(self):
        self.assertEqual(mirror_windows.version_tuple("6.22.0.0"), (6, 22, 0, 0))
        self.assertEqual(mirror_windows.version_tuple("2.7.2.0"), (2, 7, 2, 0))
        self.assertGreater(mirror_windows.version_tuple("2.7.2.0"), mirror_windows.version_tuple("2.5.1.0"))
        self.assertGreater(mirror_windows.version_tuple("2.7.2.0"), mirror_windows.version_tuple("2.7"))
        self.assertEqual(mirror_windows.version_tuple("2.8"), mirror_windows.version_tuple("2.8.0.0"))
        self.assertEqual(mirror_windows.version_tuple("2.8.0"), mirror_windows.version_tuple("2.8.0.0"))
        self.assertGreater(mirror_windows.version_tuple("2.8.0.0"), mirror_windows.version_tuple("2.7.2.0"))
        self.assertGreater(mirror_windows.version_tuple("2.10"), mirror_windows.version_tuple("2.8.0.0"))
        with self.assertRaises(ValueError):
            mirror_windows.version_tuple("2.8.0.0.1")
        self.assertGreater(mirror_windows.version_tuple("6.31.0.0"), mirror_windows.version_tuple("6.27.0.0"))
        self.assertLess(mirror_windows.version_tuple("10.0.0.0"), mirror_windows.version_tuple("10.0.0.1"))
        for bad in ("", "2.7.2.0-preview", "v2.7", "2..7"):
            with self.assertRaises(ValueError):
                mirror_windows.version_tuple(bad)

    def test_base64_sha256_to_hex(self):
        raw = bytes(range(32))
        encoded = base64.b64encode(raw).decode("ascii")
        self.assertEqual(mirror_windows.base64_sha256_to_hex(encoded), raw.hex())

    def test_base64_sha256_rejects_wrong_length(self):
        with self.assertRaises(ValueError):
            mirror_windows.base64_sha256_to_hex(base64.b64encode(b"short").decode("ascii"))

    def test_sha256_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "payload.bin"
            payload = b"muse-app-mirror-test"
            path.write_bytes(payload)
            self.assertEqual(mirror_windows.sha256_file(path), hashlib.sha256(payload).hexdigest())

    def test_verify_declared_dependencies_accepts_satisfied(self):
        bundle = {
            "architectures": ["arm64", "x64"],
            "declaredDependencies": [
                {
                    "name": "Microsoft.WindowsAppRuntime.2",
                    "minVersion": "2.5.1.0",
                    "publisher": "CN=Microsoft Corporation",
                    "type": "package",
                    "optional": False,
                }
            ],
        }
        dependencies = [
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "x64"},
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "arm64"},
        ]
        mirror_windows.verify_declared_dependencies(bundle, dependencies)

    def test_verify_declared_dependencies_rejects_missing(self):
        bundle = {
            "architectures": ["arm64", "x64"],
            "declaredDependencies": [
                {
                    "name": "Microsoft.WindowsAppRuntime.2",
                    "minVersion": "2.5.1.0",
                    "publisher": "CN=Microsoft Corporation",
                    "type": "package",
                    "optional": False,
                }
            ],
        }
        dependencies = [
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "x64"},
        ]
        with self.assertRaises(RuntimeError):
            mirror_windows.verify_declared_dependencies(bundle, dependencies)

    def test_inspect_appx_accepts_matching_package(self):
        publisher = "CN=Microsoft Corporation, O=Microsoft Corporation"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "dependency.appx"
            manifest = f'''<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">
  <Identity Name="Test.Package" Publisher="{publisher}" Version="1.2.3.0" ProcessorArchitecture="x64" />
</Package>'''
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("AppxManifest.xml", manifest)

            info = mirror_windows.inspect_appx(
                path,
                "Test.Package_1.2.3.0_x64__abc",
                {"signerSubject": publisher},
            )
            self.assertEqual(info["name"], "Test.Package")
            self.assertEqual(info["version"], "1.2.3.0")
            self.assertEqual(info["architecture"], "x64")

    def test_inspect_appx_rejects_an_expanded_manifest_entity(self):
        publisher = "CN=Expected"
        chunk = "A" * 1000
        references = "&a;" * 1000
        manifest = (
            "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n"
            f"<!DOCTYPE Package [<!ENTITY a \"{chunk}\">]>\n"
            "<Package xmlns=\"http://schemas.microsoft.com/appx/manifest/foundation/windows10\">\n"
            f"  <Identity Name=\"Test.Package\" Publisher=\"{publisher}\" Version=\"1.2.3.0\" ProcessorArchitecture=\"x64\" />\n"
            f"  <Noise>{references}</Noise>\n"
            "</Package>"
        )
        self.assertLess(len(manifest.encode()), mirror_windows.MAX_MANIFEST_XML_BYTES)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "dependency.appx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("AppxManifest.xml", manifest)
            with self.assertRaisesRegex(RuntimeError, "document type or entity"):
                mirror_windows.inspect_appx(
                    path,
                    "Test.Package_1.2.3.0_x64__abc",
                    {"signerSubject": publisher},
                )

    def test_inspect_appx_rejects_publisher_mismatch(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "dependency.appx"
            manifest = '''<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">
  <Identity Name="Test.Package" Publisher="CN=Expected" Version="1.2.3.0" ProcessorArchitecture="x64" />
</Package>'''
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("AppxManifest.xml", manifest)
            with self.assertRaises(RuntimeError):
                mirror_windows.inspect_appx(
                    path,
                    "Test.Package_1.2.3.0_x64__abc",
                    {"signerSubject": "CN=SomeoneElse"},
                )



    def test_release_notes_include_english(self):
        notes = mirror_windows.render_release_notes(
            {
                "product": {"storeProductId": "9PPFK9B2FP5M"},
                "windows": {
                    "version": "6.27.0.0",
                    "packageMoniker": "Facebook.Muse_6.27.0.0_neutral_~_8xx8rvfyw5nnt",
                    "architectures": ["x64", "arm64"],
                    "minWindowsVersion": "10.0.19041.0",
                    "contentLength": 222307897,
                    "sha256": "b" * 64,
                    "fileName": "Facebook.Muse_6.27.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
                    "dependencies": [],
                },
            }
        )
        self.assertIn("非官方镜像", notes)
        self.assertTrue(notes.startswith("# Muse for Windows 6.27.0.0（非官方镜像）\n\n先下载"))
        self.assertLess(notes.index("先下载，再安装"), notes.index("## 这一版"))
        self.assertIn("要下的主包是名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那一个，不要按下拉列表的第一行", notes)
        self.assertIn("下面这一节列出 6 个要下的文件，不含本页这份说明", notes)
        self.assertIn("`uploading-` 开头的名字是传了一半留下的临时文件，不是安装包", notes)
        self.assertNotIn("页顶 **Assets** 计数是 9", notes)
        self.assertNotIn("所以会比下面这 7 个文件多", notes)
        self.assertNotIn("所以显示的是 9，不是 6", notes)
        self.assertNotIn("主包在最上面", notes)
        self.assertNotIn("主包不在最上面", notes)
        self.assertNotIn("主包在本页 **Assets** 最上方", notes)
        self.assertIn("普通 64 位电脑只装名字里有 `_x64_` 的", notes)
        self.assertIn("`SHA256SUMS-windows.txt`、`release-manifest.json` 和 `Install-Muse.ps1`。`release-notes.md` 不用下", notes)
        self.assertNotIn("`release-manifest.json` 和 `release-notes.md` 不用下", notes)
        self.assertLess(notes.index("```powershell\n(Get-FileHash"), notes.index("## 这一版"))
        self.assertEqual(notes.count("约 212.0 MB（222307897 bytes）"), 4)
        self.assertEqual(notes.count("about 212.0 MB (222307897 bytes)"), 4)
        self.assertNotIn("大约 212 MB", notes)
        self.assertNotIn("about 212 MB,", notes)
        self.assertNotIn("约 212.0 MB（222307897 bytes）).", notes)
        chinese_notes, english_notes = notes.split("## English", 1)
        self.assertIn("红字写 `confirmation was canceled`", chinese_notes)
        self.assertNotIn("Red text that says `confirmation was canceled`", chinese_notes)
        self.assertIn("Red text that says `confirmation was canceled`", english_notes)
        self.assertNotIn("红字写 `confirmation was canceled`", english_notes)
        self.assertNotIn("about 212.0 MB", chinese_notes)
        self.assertNotIn("约 212.0 MB", english_notes)
        self.assertIn("## English", notes)
        english = notes.split("## English", 1)[1]
        self.assertTrue(english.lstrip().startswith("Download first."))
        self.assertIn("download the package whose name starts with `Facebook.Muse_` and ends with `.msixbundle`", english)
        self.assertIn("Do not take the first row in that list", english)
        self.assertIn("The Files section below lists the 6 files to download and does not include these notes", english)
        self.assertIn("A name that starts with `uploading-` is a leftover temporary file, not an installer", english)
        self.assertNotIn("The **Assets** count at the top of this page is 9", english)
        self.assertNotIn("higher than these 7 files", english)
        self.assertNotIn("so it shows 9, not 6", english)
        self.assertNotIn("not the first one", english)
        self.assertIn("A normal 64-bit PC installs only the name that contains `_x64_`", english)
        self.assertIn("You do not need `release-notes.md`.", english)
        self.assertNotIn("You do not need `release-manifest.json`", english)
        self.assertIn("Unofficial mirror of Muse for Windows 6.27.0.0", notes)
        self.assertIn("SHA-256: `" + ("b" * 64) + "`", notes)
        self.assertIn("SHA-256：`" + ("b" * 64) + "`", notes)
        self.assertEqual(notes.count("Get-FileHash -Algorithm SHA256 -LiteralPath"), 4)
        self.assertEqual(notes.count("Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate"), 4)
        self.assertNotIn("Facebook.Muse_*.msixbundle", notes)
        chinese, english = notes.split("## English", 1)
        self.assertIn("文件名不要用通配符，否则同目录里的旧包也会被算进去", chinese.split("## 这一版", 1)[0])
        self.assertIn("Do not use a wildcard. Another package in the same folder would be included", english.split("## This release", 1)[0])
        self.assertIn("不要用通配符", notes)
        self.assertIn("Do not use a wildcard", notes)
        self.assertIn("TimeStamperCertificate", notes)
        self.assertIn("`CAB` 不算", notes)
        self.assertIn("`CAB` does not count", notes)
        self.assertIn("不要关掉证书检查", notes)
        self.assertIn("Do not turn certificate checks off", notes)
        self.assertIn(r"-LiteralPath '.\Facebook.Muse_6.27.0.0_neutral_._8xx8rvfyw5nnt.msixbundle'", notes)
        self.assertIn("Install-Muse.ps1))) -Online", notes)
        self.assertIn(r"powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1", notes)
        self.assertIn("不要加 `-Online`", notes)
        self.assertIn("Do not add `-Online`", notes)
        self.assertIn("Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.", notes)
        self.assertIn("Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.", notes)
        self.assertIn("Muse was not registered for this account", notes)
        self.assertIn("红字 `is registered for this account, not`", notes)
        self.assertIn("says `is registered for this account, not`", notes)
        self.assertIn("did not replace the older copy", notes)
        self.assertIn("关掉 Muse 后再跑同一条命令", notes)
        self.assertIn("close Muse and run the same command again", notes)
        self.assertIn("去掉 `-ReleaseTag` 再跑一次", notes)
        self.assertIn("without `-ReleaseTag`", notes)
        self.assertIn("Success: this account can now open Muse.", notes)
        self.assertIn("Success: the files in this folder match this release. Nothing was installed.", notes)
        self.assertIn("Downloading release files from Happiness-J/muse-app-mirror (latest)...", notes)
        self.assertNotIn("Downloading release metadata...", notes)
        self.assertIn("Could not read release-manifest.json", notes)
        self.assertIn("红字停在 `Installing dependency`", notes)
        self.assertIn("stops on `Installing dependency` and says the runtime was not installed, or this account still has no same-architecture runtime with Status Ok", notes)
        self.assertEqual(notes.count("红字写 `confirmation was canceled` 时，是取消了确认，不是管理员拦住"), 2)
        self.assertEqual(notes.count("红字写 `does not have permission` 时，是这个账户没有权限"), 2)
        self.assertEqual(notes.count("Red text that says `confirmation was canceled` means the confirmation was canceled, not that an administrator blocked it."), 2)
        self.assertEqual(notes.count("Red text that says `does not have permission` means this account cannot install it."), 2)
        self.assertEqual(notes.count("Run the same command again in this window and confirm that prompt."), 2)
        self.assertIn("红字停在 `irm`", notes)
        self.assertIn("stops on `irm` before `Downloading release files`", notes)
        self.assertIn("-ReleaseTag` 后面不是发布名称", notes)
        self.assertIn("`-ReleaseTag` is not a release name", notes)
        self.assertIn("`-ReleaseTag` 名字对，但仓库里没有这个标签", notes)
        self.assertIn("`-ReleaseTag` and `was not found`", notes)
        self.assertIn("does not mean the tag is missing", notes)
        self.assertIn("Could not read the GitHub response", notes)
        self.assertEqual(notes.count("这一句不写本机路径。"), 1)
        self.assertEqual(notes.count("That line does not include a local path."), 1)
        self.assertIn("HTTP 407 means this network's proxy refused it.", notes)
        self.assertIn("Another status such as HTTP 500 is exit code 24", notes)
        self.assertIn("HTTP 500 这类其他状态、退出码 24", notes)
        self.assertIn("红字是 HTTP 407 时", notes)
        self.assertIn("Nothing was downloaded and nothing was installed. To install the latest, run the same command again without `-ReleaseTag`.", notes)
        self.assertIn("Not enough free disk space", notes)
        self.assertIn("Could not create the download folder", notes)
        self.assertIn("path is too long", notes)
        self.assertIn("Chinese characters and spaces in the folder name are fine.", notes)
        self.assertIn("another program has that file open", notes)
        self.assertIn("这一版附带的 `Install-Muse.ps1` 对这一句用退出码 38", notes)
        self.assertIn("The `Install-Muse.ps1` shipped with this release uses exit code 38 for this sentence.", notes)
        self.assertNotIn("仍把文件被占用和别的保存失败写在同一句", notes)
        self.assertNotIn("still puts a file that is in use in the same sentence", notes)
        self.assertIn("Do not turn security software off.", notes)
        self.assertNotIn("Could not read the GitHub release list", notes)
        self.assertIn("not affiliated with Meta or Microsoft", notes)
        self.assertIn("### 怎么确认装好了", notes)
        self.assertIn("### How to tell it installed", notes)
        self.assertIn("Get-AppxPackage Facebook.Muse", notes)
        self.assertIn("Muse <版本号> is already installed (Status Ok). Nothing changed.", notes)
        self.assertIn("Muse <version> is already installed (Status Ok). Nothing changed.", notes)
        self.assertIn(
            "下一行和刚装完相同：普通窗口是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`",
            notes,
        )
        self.assertIn(
            "The next line is the same as a fresh install: a normal window says `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`",
            notes,
        )
        self.assertNotIn("下一行同样以 `Success:` 开头。这也是成功", notes)
        self.assertNotIn("The next line also starts with `Success:`. That is also success.", notes)
        self.assertIn("Status 不是 Ok 的会重新安装。", notes)
        self.assertIn("A registered copy whose Status is not Ok is installed again.", notes)
        self.assertIn("Muse <较高版本> is already installed", notes)
        self.assertIn("Muse <newer version> is already installed", notes)
        self.assertIn("Nothing was installed. Run the same command again without -WhatIf.", notes)
        self.assertEqual(notes.count("Nothing was installed. Run the same command again without -WhatIf."), 2)
        self.assertEqual(notes.count("without -WhatIf, and keep"), 2)
        self.assertIn("只去掉 `-WhatIf`", notes)
        self.assertIn("退出码 25，预览不下载", notes)
        self.assertIn("remove only `-WhatIf`", notes)
        self.assertIn("stops before any download, at exit 25", notes)
        self.assertIn("窗口能开，里面却是一片白", notes)
        self.assertIn("inside stays white", notes)
        self.assertIn("同一个 Windows 账户", notes)
        self.assertIn("same Windows account", notes)
        chinese, english = notes.split("## English", 1)
        chinese_check = chinese.split("### 怎么确认装好了", 1)[1].split("### 已经装过：换新版、再跑一次、卸掉", 1)[0]
        english_check = english.split("### How to tell it installed", 1)[1].split("### Already installed: a newer version, running it again, or removing it", 1)[0]
        chinese_upgrade = chinese.split("### 已经装过：换新版、再跑一次、卸掉", 1)[1].split("### 手动下载这一版", 1)[0]
        english_upgrade = english.split("### Already installed: a newer version, running it again, or removing it", 1)[1].split("### Download this version yourself", 1)[0]
        self.assertIn("不会在后台替你更新", chinese_upgrade)
        self.assertIn("这一版就是 Assets 里以 `Facebook.Muse_` 开头的文件名中的数字（这一版是 `6.27.0.0`）。", chinese_upgrade)
        self.assertNotIn("6.33.100.0", chinese_upgrade)
        self.assertIn("正在读取，或写着没读到，都还不是版本号。", chinese_upgrade)
        self.assertIn("已装的版本更旧、并且 Status 为 Ok 时", chinese_upgrade)
        self.assertIn("不要先卸掉", chinese_upgrade)
        self.assertIn("比这一版低就继续", chinese_upgrade)
        self.assertIn(
            "装完后普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`",
            chinese_upgrade,
        )
        self.assertIn(
            "管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`",
            chinese_upgrade,
        )
        self.assertIn("这一段不是叫人先卸掉", chinese_upgrade)
        self.assertIn("Get-AppxPackage Facebook.Muse | Remove-AppxPackage", chinese_upgrade)
        self.assertIn("这条命令不删用户文件夹里的 `MuseAppMirror` 安装包", chinese_upgrade)
        self.assertIn("在线安装会留下主包和这一台电脑的运行库，近年主包大约 220 MB", chinese_upgrade)
        self.assertNotIn("212 MB", chinese_upgrade)
        self.assertNotIn("260 MB", chinese_upgrade)
        self.assertIn("这条命令不删用户文件夹里的 `MuseAppMirror` 安装包", chinese_upgrade)
        self.assertIn("卸完要再装，把上面那一整行再贴一次。", chinese_upgrade)
        self.assertIn(
            "装完后普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`",
            chinese_upgrade,
        )
        self.assertIn(
            "第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。",
            chinese_upgrade.split("卸完要再装", 1)[1],
        )
        self.assertIn("要清掉下载，再删掉整个 `MuseAppMirror` 文件夹", chinese_upgrade)
        self.assertIn("只是装好、还留着 Muse 时，也可以删这个文件夹", chinese_upgrade)
        self.assertNotIn("装好后可以删掉整个 `MuseAppMirror` 文件夹", chinese_upgrade)
        self.assertIn("半截文件在 Windows 临时文件夹", chinese_upgrade)
        self.assertIn("同一个文件夹同时只跑一个窗口", chinese_upgrade)
        self.assertIn("Another install is already using this folder", chinese_upgrade)
        self.assertIn("旧 Release 仍留在仓库里", chinese_upgrade)
        self.assertIn("那些旧标签的 Assets 展开后，也是下名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那一个，不要按下拉列表的第一行", chinese_upgrade)
        self.assertIn("`muse-app-7.16.0.0` 及以后那一份离线安装会因此停下", chinese_upgrade)
        self.assertIn("`muse-app-6.36.100.0` 及更早那一份离线安装认 `SHA256SUMS-windows.txt`", chinese_upgrade)
        self.assertIn("用这一版附带的 Install-Muse.ps1 装旧标签时，也要下 release-manifest.json", chinese_upgrade)
        self.assertNotIn("按那个说明下，脚本会停，不会安装。旧标签也要下", chinese_upgrade)
        self.assertIn("`-ReleaseTag muse-app-6.31.0.0`", chinese_upgrade)
        self.assertIn("不会用旧版本替换", chinese_upgrade)
        self.assertIn("退出码是 51", chinese_upgrade)
        self.assertIn("红字没有 `-ReleaseTag` 时", chinese_upgrade)
        self.assertIn("红字里有 `-ReleaseTag` 和那个旧标签时", chinese_upgrade)
        self.assertIn("先只卸当前账户里的 Muse", chinese_upgrade)
        self.assertIn("These notes do not update Muse in the background", english_upgrade)
        self.assertIn("This version is the number in the Asset file name that starts with `Facebook.Muse_` (this Release is `6.27.0.0`).", english_upgrade)
        self.assertNotIn("6.33.100.0", english_upgrade)
        self.assertIn("A line that is still reading, or that says it did not load, is not a version yet.", english_upgrade)
        self.assertIn("When the installed version is older and Status is Ok", english_upgrade)
        self.assertIn("Do not remove Muse first.", english_upgrade)
        self.assertIn("An older one continues", english_upgrade)
        self.assertIn(
            "After that, a normal window's green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.`",
            english_upgrade,
        )
        self.assertIn(
            "An administrator window instead says `for every account on this PC` and `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`",
            english_upgrade,
        )
        self.assertIn("This paragraph is not that step.", english_upgrade)
        self.assertIn("Get-AppxPackage Facebook.Muse | Remove-AppxPackage", english_upgrade)
        self.assertIn("To install it again after that, paste the same whole line again.", english_upgrade)
        self.assertIn(
            "After that, a normal window's green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.`",
            english_upgrade,
        )
        self.assertIn(
            "The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram).",
            english_upgrade.split("To install it again after that", 1)[1],
        )
        self.assertIn("This command does not delete the `MuseAppMirror` packages in your user folder.", english_upgrade)
        self.assertIn("Recent Muse packages are about 220 MB, and one runtime is about 50 MB", english_upgrade)
        self.assertNotIn("212 MB", english_upgrade)
        self.assertNotIn("260 MB", english_upgrade)
        self.assertIn("This command does not delete the `MuseAppMirror` packages", english_upgrade)
        self.assertIn("After it is removed, delete the whole `MuseAppMirror` folder", english_upgrade)
        self.assertIn("If Muse is still installed, that same folder can be deleted", english_upgrade)
        self.assertNotIn("After Muse is installed, you can delete the whole `MuseAppMirror` folder", english_upgrade)
        self.assertIn("partial file in the Windows temp folder", english_upgrade)
        self.assertIn("Run only one window for the same folder at a time.", english_upgrade)
        self.assertIn("Another install is already using this folder", english_upgrade)
        self.assertIn("Older Releases stay in this repository", english_upgrade)
        self.assertIn("Open Assets on those older tags and download the file whose name starts with `Facebook.Muse_` and ends with `.msixbundle`, not whichever row is first", english_upgrade)
        self.assertIn("The copy shipped with `muse-app-7.16.0.0` or later stops on that offline install", english_upgrade)
        self.assertIn("The copy shipped with `muse-app-6.36.100.0` or earlier reads `SHA256SUMS-windows.txt`", english_upgrade)
        self.assertIn("Using the Install-Muse.ps1 shipped with this release on an older tag also needs release-manifest.json", english_upgrade)
        self.assertNotIn("Following that stops the script, and nothing is installed. An older tag also needs", english_upgrade)
        self.assertIn("`-ReleaseTag muse-app-6.31.0.0`", english_upgrade)
        self.assertIn("will not replace it with an older version", english_upgrade)
        self.assertIn("The Install-Muse.ps1 shipped with this release is the copy that uses these numbers. If this PC already has a newer Muse, the script stops with exit code 51", english_upgrade)
        self.assertNotIn("If this PC already has a newer Muse, The Install-Muse.ps1", english_upgrade)
        self.assertEqual(english_upgrade.count("If this PC already has a newer Muse"), 1)
        self.assertIn("exit code 51", english_upgrade)
        self.assertIn("When the red text has no `-ReleaseTag`", english_upgrade)
        self.assertIn("When the red text includes `-ReleaseTag` and that older tag", english_upgrade)
        self.assertIn("remove Muse for this account only", english_upgrade)
        self.assertIn("开始菜单里没有它、但脚本说已安装时，用装的时候同一个 Windows 账户登录。", chinese_check)
        self.assertIn("If Start has no Muse but the script said it installed, sign in with that same Windows account.", english_check)
        self.assertIn("An administrator window registers every account on this PC.", english_check)
        self.assertIn("%USERPROFILE%\\MuseAppMirror", notes)
        help_zh = "上面这些对不上、窗口停住，或红字不在上面时"
        help_en = "If none of the notes above match, the window stays still, or the red text is not listed"
        self.assertEqual(notes.count(help_zh), 1)
        self.assertEqual(notes.count(help_en), 1)
        self.assertIn("https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml", notes)
        self.assertIn("这一步直接打开安装失败表单，不用再选模板。", notes)
        self.assertIn("There is no template list to choose from.", notes)
        self.assertNotIn("issues/new/choose", notes)
        self.assertIn("不要贴账号、密码、令牌、聊天记录", notes)
        self.assertIn("窗口退出码", notes)
        self.assertIn("the window exit code", notes)
        self.assertIn("这里不承诺回复时间", notes)
        self.assertIn("does not promise a reply time", notes)
        self.assertIn("32 位 Windows 装不了", notes)
        self.assertIn("32-bit Windows cannot install this package", notes)
        self.assertIn("Do not include an account, a password, a token, chat history", notes)
        chinese_help = chinese.split("### 常见报错", 1)[1].split("## 校验", 1)[0]
        english_help = english.split("### Common errors", 1)[1].split("This project is not affiliated", 1)[0]
        self.assertIn(help_zh, chinese_help)
        self.assertIn(help_en, english_help)
        self.assertIn("muse-app-6.33.100.0", chinese_help)
        self.assertIn("x64 or arm64", english_help)
        self.assertLess(english.index("## This release"), english.index("## Files"))
        self.assertLess(english.index("## Files"), english.index("### Recommended: one command"))
        self.assertLess(english.index("### Common errors"), english.index("## Verify"))
        self.assertLess(english.index("## Verify"), english.index("## Notice"))
        self.assertIn("- Source: Microsoft Store (`9PPFK9B2FP5M`), unmodified mirror", english)
        self.assertIn("- Package identity: `Facebook.Muse_6.27.0.0_neutral_~_8xx8rvfyw5nnt`", english)
        self.assertIn("- Architectures: x64, arm64", english)
        self.assertIn("- Minimum Windows: `10.0.19041.0`", english)
        self.assertIn("- Package size: about 212.0 MB (222307897 bytes)", english)
        self.assertIn("- `SHA256SUMS-windows.txt` (checksums for every package)", english)
        self.assertIn("- `release-manifest.json` (machine-readable metadata, signature, and version)", english)
        self.assertIn("- `Install-Muse.ps1` (needed for the offline check and install; a double-click install can leave it out)", english)
        self.assertNotIn("optional verify and install script", english)
        self.assertNotIn("可选的校验与安装脚本", notes)
        self.assertIn("离线核对与安装要用；只双击安装可以不下", notes)
        self.assertEqual(english.count("## This release"), 1)
        self.assertEqual(english.count("## Files"), 1)
        self.assertEqual(english.count("## Verify"), 1)
        self.assertEqual(english.count("## Notice"), 1)
        self.assertNotIn("## This release", chinese)
        self.assertNotIn("## Notice", chinese)
        english_verify = english.split("## Verify", 1)[1].split("## Notice", 1)[0]
        self.assertEqual(english_verify.count("(Get-FileHash -Algorithm SHA256 -LiteralPath"), 1)
        self.assertEqual(english_verify.count(".Hash.ToLowerInvariant()"), 1)
        self.assertEqual(
            english_verify.count("Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate"),
            1,
        )
        self.assertIn("Muse accounts, service regions, and feature availability are decided by Meta.", english)

    def test_next_release_notes_match_the_published_manifest_reader(self):
        """A dry-run of the next notes must not say the published script skips the manifest.

        muse-app-7.16.0.0 ships Install-Muse.ps1 ScriptVersion 2026-12-20. That
        copy stops an offline install when release-manifest.json is missing
        (exit 45) and stops when the minimum Windows line cannot be read (exit
        17). Notes that say the published copy does not read the file would send
        someone to install without it.
        """
        published = (
            "# muse-app-mirror Install-Muse.ps1\n"
            "# ScriptVersion: 2026-12-20\n"
            "Stop-Install -Code 17 -Message \"release-manifest.json was not found next to the packages\"\n"
            "Stop-Install -Code 45 -Message \"release-manifest.json was not found next to the packages, so this script cannot tell which .msixbundle is Muse\"\n"
        )
        self.assertIn("# ScriptVersion: 2026-12-20", published)
        self.assertIn("Stop-Install -Code 45", published)
        self.assertIn("Stop-Install -Code 17", published)
        manifest = {
            "product": {"storeProductId": "9PPFK9B2FP5M"},
            "windows": {
                "version": "7.99.0.0",
                "packageMoniker": "Facebook.Muse_7.99.0.0_neutral_~_8xx8rvfyw5nnt",
                "architectures": ["x64", "arm64"],
                "minWindowsVersion": "10.0.19041.0",
                "contentLength": 1024 * 1024,
                "sha256": "c" * 64,
                "fileName": "Facebook.Muse_7.99.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
                "dependencies": [
                    {
                        "fileName": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
                        "name": "Microsoft.WindowsAppRuntime.2",
                        "version": "2.7.2.0",
                        "architecture": "x64",
                        "sha256": "d" * 64,
                        "contentLength": 2048,
                    },
                    {
                        "fileName": "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
                        "name": "Microsoft.WindowsAppRuntime.2",
                        "version": "2.7.2.0",
                        "architecture": "arm64",
                        "sha256": "e" * 64,
                        "contentLength": 4096,
                    },
                ],
            },
        }
        notes = mirror_windows.render_release_notes(manifest)
        checksums = "\n".join(
            [
                "c" * 64 + "  Facebook.Muse_7.99.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
                "e" * 64 + "  Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
                "d" * 64 + "  Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
            ]
        ) + "\n"
        mirror_windows.release_notes_match_metadata(manifest, notes, checksums)
        self.assertIn("多出来的 `uploading-` 名字不在这 6 个里面", notes)
        self.assertNotIn("页顶 **Assets** 计数是 9", notes)
        self.assertIn("An extra `uploading-` name is not one of those 6", notes)
        self.assertNotIn("The **Assets** count at the top of this page is 9", notes)
        self.assertIn("Facebook.Muse_7.99.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", notes)
        self.assertIn("Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx", notes)
        self.assertIn("Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx", notes)
        self.assertIn("`SHA256SUMS-windows.txt`", notes)
        self.assertIn("`release-manifest.json`", notes)
        self.assertIn("`Install-Muse.ps1`", notes)
        self.assertIn("这一版附带的 Install-Muse.ps1 会读 `release-manifest.json`。文件夹里没有它就会停", notes)
        self.assertIn("The Install-Muse.ps1 shipped with this release reads `release-manifest.json`.", notes)
        self.assertNotIn("已发布的那一份不读它", notes)
        self.assertNotIn("The published copy does not read it", notes)
        self.assertIn("退出码是 51", notes)
        self.assertIn("exit code 51", notes)
        self.assertIn("参数写错时退出码是 19，还没下载也没安装", notes)
        self.assertIn("缩写 `-On` 红字写出全名 `-Online`，下一步是改用 `-Online`", notes)
        self.assertIn("A bad parameter exits 19, and nothing is downloaded or installed", notes)
        self.assertIn("the short `-On` names the full `-Online`, and the next step is `-Online`", notes)
        self.assertNotIn("参数写错时 PowerShell 退出码是 1", notes)
        self.assertNotIn("A bad parameter exits 1 from PowerShell", notes)
        self.assertIn("30 是下载中断", notes)
        self.assertIn("30 is a download that stopped", notes)
        self.assertNotIn("不读它", notes)
        self.assertNotIn("does not read it", notes)

    def test_next_release_notes_do_not_call_exit_23_new(self):
        """A dry-run of the next notes must not call this copy the next release.

        muse-app-7.17.0.0 already ships the disk-full sentence in Install-Muse.ps1
        ScriptVersion 2026-12-24. The notes rendered for the next release are
        that next copy. They must say this release already has the sentence,
        not that a still-later release will be the first.
        """
        published = (
            "# muse-app-mirror Install-Muse.ps1\n"
            "# ScriptVersion: 2026-12-24\n"
            "Exit 23 means the download could not be written because the disk is full.\n"
        )
        self.assertIn("# ScriptVersion: 2026-12-24", published)
        self.assertIn(
            "Exit 23 means the download could not be written because the disk is full.",
            published,
        )
        repository = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertIn("# ScriptVersion: 2026-12-28", repository)
        self.assertIn(
            "The download could not be written because the disk is full.",
            repository,
        )
        self.assertIn("if ($curlExit -eq 23)", repository)
        manifest = {
            "product": {"storeProductId": "9PPFK9B2FP5M"},
            "windows": {
                "version": "7.99.0.0",
                "packageMoniker": "Facebook.Muse_7.99.0.0_neutral_~_8xx8rvfyw5nnt",
                "architectures": ["x64", "arm64"],
                "minWindowsVersion": "10.0.19041.0",
                "contentLength": 1024 * 1024,
                "sha256": "c" * 64,
                "fileName": "Facebook.Muse_7.99.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
                "dependencies": [],
            },
        }
        notes = mirror_windows.render_release_notes(manifest)
        chinese = notes.split("## English", 1)[0]
        english = notes.split("## English", 1)[1]
        self.assertIn("exit 23` 才是磁盘写不下这一份。", chinese)
        self.assertIn("这一版附带的 `Install-Muse.ps1` 按 `curl.exe` 退出码分开这几句。", chinese)
        self.assertIn("不再把 407、403、429、`exit 60` 和 `exit 23` 写在同一句。", chinese)
        self.assertNotIn("仍把 407、403、429、`exit 60` 和 `exit 23` 写在同一句。", chinese)
        self.assertIn("退出码 36 才写至少 700 MB。", chinese)
        self.assertNotIn("或保存文件时磁盘已满：腾出至少 700 MB", chinese)
        self.assertIn("Only exit code 36 says at least 700 MB.", english)
        self.assertNotIn("or the disk is full while saving a file: free at least 700 MB", english)
        self.assertIn(
            "The `Install-Muse.ps1` shipped with this release splits these by the `curl.exe` exit code.",
            english,
        )
        self.assertIn("It does not name 407, 403, 429, `exit 60`, and `exit 23` in one sentence.", english)
        self.assertNotIn("still names 407, 403, 429, `exit 60`, and `exit 23` in one sentence.", english)
        self.assertNotIn("这一版附带的 Install-Muse.ps1 里就有这一句。", chinese)
        self.assertNotIn("已发布的 Install-Muse.ps1（ScriptVersion", notes)
        self.assertNotIn("不是下一版才有", notes)
        self.assertNotIn("It is not new in the next release", notes)
        self.assertNotIn("ScriptVersion 2026-12-20", notes)
        self.assertNotIn("已发布的 Install-Muse.ps1（ScriptVersion", notes)
        shipped = (ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1").read_text(encoding="utf-8")
        repo = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertIn("Another install is already using this folder", shipped)
        self.assertIn("Could not create the install lock", shipped)
        self.assertIn("This is not another window using the folder.", shipped)
        self.assertIn("Could not create the install lock", repo)
        self.assertIn("14 是另一个窗口占用这个文件夹，或临时文件夹建不起锁文件", notes)
        self.assertIn("14 is another window using this folder, or the lock file could not be created", notes)
        self.assertNotIn("14 是另一个窗口占用这个文件夹；", notes)
        self.assertNotIn("14 is another window using this folder;", notes)


    def test_release_notes_keep_backticks_inside_code_spans(self):
        notes = mirror_windows.render_release_notes(
            {
                "product": {"storeProductId": "9PPF`K9"},
                "windows": {
                    "version": "6.31.0.0",
                    "packageMoniker": "Facebook.Muse_6.31`0",
                    "architectures": ["x64"],
                    "minWindowsVersion": "10.0.19041.0",
                    "contentLength": 12,
                    "sha256": "a" * 63 + "`",
                    "fileName": "Facebook.Muse_6.31`.msixbundle",
                    "dependencies": [
                        {
                            "fileName": "runtime`x64.appx",
                            "name": "Windows`Runtime",
                            "version": "2.7.2.0",
                            "architecture": "x64",
                            "sha256": "d" * 63 + "`",
                        }
                    ],
                },
            }
        )
        for literal in (
            "Facebook.Muse_6.31.msixbundle",
            "runtimex64.appx",
            "WindowsRuntime",
            "9PPFK9",
            "Facebook.Muse_6.310",
            "a" * 63,
            "d" * 63,
        ):
            self.assertIn(literal, notes)
        for dropped in ("Facebook.Muse_6.31`", "runtime`", "Windows`", "9PPF`", "6.31`0"):
            self.assertNotIn(dropped, notes)
        leaked = [
            line for line in notes.splitlines()
            if not line.startswith("```") and line.count("`") % 2
        ]
        self.assertEqual(leaked, [])

    def test_release_notes_keep_external_fields_on_their_own_line(self):
        """Store fields cannot open a heading, list item, or link.

        A newline in the package version or a dependency name used to become
        its own Markdown heading or list item. A closing bracket in a
        dependency version used to start a link. The Chinese architecture
        line also copied those bytes without the backtick strip used elsewhere.
        """
        notes = mirror_windows.render_release_notes(
            {
                "product": {"storeProductId": "9PPFK9B2FP5M"},
                "windows": {
                    "version": "7.19.0.0\n## injected",
                    "packageMoniker": "Facebook.Muse_7.19.0.0",
                    "architectures": ["x64\n- injected", "arm64"],
                    "minWindowsVersion": "10.0.19041.0",
                    "contentLength": 12,
                    "sha256": "a" * 64,
                    "fileName": "Facebook.Muse_7.19.0.0.msixbundle",
                    "dependencies": [
                        {
                            "fileName": "runtime.appx",
                            "name": "Runtime\n- injected",
                            "version": "2.7.2.0](http://evil)",
                            "architecture": "x64",
                            "sha256": "b" * 64,
                            "contentLength": 10,
                        }
                    ],
                },
            }
        )
        self.assertTrue(notes.startswith("# Muse for Windows 7.19.0.0## injected（非官方镜像）\n"))
        self.assertIn("Unofficial mirror of Muse for Windows 7.19.0.0## injected.", notes)
        self.assertIn("（这一版是 `7.19.0.0## injected`）", notes)
        self.assertIn("(this Release is `7.19.0.0## injected`)", notes)
        self.assertIn("架构：x64- injected, arm64", notes)
        self.assertIn("Architectures: x64- injected, arm64", notes)
        self.assertIn("`runtime.appx`（Runtime- injected 2.7.2.0(http://evil) / x64，10 bytes）", notes)
        self.assertIn("`runtime.appx` (Runtime- injected 2.7.2.0(http://evil) / x64, 10 bytes)", notes)
        for injected in ("\n## injected", "\n- injected", "](http://evil)"):
            self.assertNotIn(injected, notes)
        headings = [line for line in notes.splitlines() if line.startswith("## injected")]
        self.assertEqual(headings, [])
        items = [line for line in notes.splitlines() if line.startswith("- injected")]
        self.assertEqual(items, [])


    def test_package_publisher_id_matches_the_runtime_family(self):
        publisher = "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
        self.assertEqual(mirror_windows.package_publisher_id(publisher), "8wekyb3d8bbwe")
        moniker = "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe"
        self.assertEqual(mirror_windows.package_moniker_publisher_id(moniker), "8wekyb3d8bbwe")
        with self.assertRaises(ValueError):
            mirror_windows.package_moniker_publisher_id("Microsoft.WindowsAppRuntime.2_2.7.2.0_x64")

    def test_verify_declared_dependencies_rejects_a_different_publisher(self):
        publisher = "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
        bundle = {
            "architectures": ["x64", "arm64"],
            "declaredDependencies": [
                {
                    "name": "Microsoft.WindowsAppRuntime.2",
                    "minVersion": "2.5.1.0",
                    "publisher": publisher,
                    "type": "package",
                    "optional": False,
                }
            ],
        }
        current = [
            {
                "name": "Microsoft.WindowsAppRuntime.2",
                "version": "2.7.2.0",
                "architecture": "x64",
                "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe",
            },
            {
                "name": "Microsoft.WindowsAppRuntime.2",
                "version": "2.7.2.0",
                "architecture": "arm64",
                "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe",
            },
        ]
        mirror_windows.verify_declared_dependencies(bundle, current)
        changed = [
            {
                "name": "Microsoft.WindowsAppRuntime.2",
                "version": "2.8.0.0",
                "architecture": "x64",
                "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.8.0.0_x64__otherpublisher",
            },
            current[1],
        ]
        with self.assertRaisesRegex(RuntimeError, "otherpublisher"):
            mirror_windows.verify_declared_dependencies(bundle, changed)
        newer = [
            {
                "name": "Microsoft.WindowsAppRuntime.2",
                "version": "2.8.0.0",
                "architecture": "x64",
                "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.8.0.0_x64__8wekyb3d8bbwe",
            },
            {
                "name": "Microsoft.WindowsAppRuntime.2",
                "version": "2.8.0.0",
                "architecture": "arm64",
                "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.8.0.0_arm64__8wekyb3d8bbwe",
            },
        ]
        mirror_windows.verify_declared_dependencies(bundle, newer)

class ManifestAndSignatureTests(unittest.TestCase):
    def bundle_bytes(self, publisher, version="6.22.0.0"):
        inner_manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">\n'
            f'  <Identity Name="Facebook.Muse" Publisher="{publisher}" Version="{version}" ProcessorArchitecture="x64" />\n'
            "  <Dependencies>\n"
            '    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />\n'
            '    <PackageDependency Name="Microsoft.WindowsAppRuntime.2" MinVersion="2.5.1.0" Publisher="CN=Microsoft Corporation" />\n'
            "  </Dependencies>\n"
            "</Package>"
        )
        inner_buffer = io.BytesIO()
        with zipfile.ZipFile(inner_buffer, "w") as inner_archive:
            inner_archive.writestr("AppxManifest.xml", inner_manifest)
        arm_manifest = inner_manifest.replace('ProcessorArchitecture="x64"', 'ProcessorArchitecture="arm64"', 1)
        arm_buffer = io.BytesIO()
        with zipfile.ZipFile(arm_buffer, "w") as inner_archive:
            inner_archive.writestr("AppxManifest.xml", arm_manifest)
        x64_bytes = inner_buffer.getvalue()
        arm_bytes = arm_buffer.getvalue()
        bundle_manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Bundle xmlns="http://schemas.microsoft.com/appx/2013/bundle" SchemaVersion="5.0">\n'
            f'  <Identity Name="Facebook.Muse" Publisher="{publisher}" Version="{version}" />\n'
            "  <Packages>\n"
            f'    <Package Type="application" Version="{version}" Architecture="x64" FileName="Facebook.Muse_{version}_x64.msix" Offset="0" Size="{len(x64_bytes)}" />\n'
            f'    <Package Type="application" Version="{version}" Architecture="arm64" FileName="Facebook.Muse_{version}_arm64.msix" Offset="0" Size="{len(arm_bytes)}" />\n'
            "  </Packages>\n"
            "</Bundle>"
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("AppxMetadata/AppxBundleManifest.xml", bundle_manifest)
            archive.writestr(f"Facebook.Muse_{version}_x64.msix", x64_bytes)
            archive.writestr(f"Facebook.Muse_{version}_arm64.msix", arm_bytes)
        return buffer.getvalue()

    def test_inspect_bundle_reads_identity_and_dependencies(self):
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(self.bundle_bytes(publisher))
            info = mirror_windows.inspect_bundle(
                path,
                "Facebook.Muse",
                "6.22.0.0",
                {"signerSubject": publisher},
            )
            payload = path.read_bytes()
        self.assertEqual(info["name"], "Facebook.Muse")
        self.assertEqual(info["architectures"], ["x64", "arm64"])
        self.assertEqual(info["minWindowsVersion"], "10.0.19041.0")
        self.assertEqual(info["maxVersionTested"], "10.0.26100.0")
        self.assertEqual(info["declaredDependencies"][0]["name"], "Microsoft.WindowsAppRuntime.2")
        self.assertEqual(info["declaredDependencies"][0]["minVersion"], "2.5.1.0")
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            x64_name = "Facebook.Muse_6.22.0.0_x64.msix"
            arm_name = "Facebook.Muse_6.22.0.0_arm64.msix"
            listed = {
                "x64": archive.getinfo(x64_name).file_size,
                "arm64": archive.getinfo(arm_name).file_size,
            }
            manifest = archive.read("AppxMetadata/AppxBundleManifest.xml")
        self.assertNotIn(b'Size="42"', manifest)
        for architecture, file_size in listed.items():
            self.assertGreater(file_size, 42)
            self.assertIn(f'Size="{file_size}"'.encode(), manifest)
            package = next(item for item in info["innerPackages"] if item["architecture"] == architecture)
            self.assertEqual(package["size"], file_size)

    def test_inspect_bundle_rejects_a_listed_package_with_no_bytes(self):
        """A listed application package of size 0 is not a package the manifest can publish.

        The release schema requires each inner package size to be at least 1.
        Inspection used to copy Size="0" through, and writing the manifest then failed.
        """
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        raw = self.bundle_bytes(publisher)
        source = io.BytesIO(raw)
        with zipfile.ZipFile(source) as archive:
            entries = {name: archive.read(name) for name in archive.namelist()}
        x64_size = len(entries["Facebook.Muse_6.22.0.0_x64.msix"])
        entries["AppxMetadata/AppxBundleManifest.xml"] = entries["AppxMetadata/AppxBundleManifest.xml"].replace(
            f'Size="{x64_size}"'.encode(), b'Size="0"', 1
        )
        rebuilt = io.BytesIO()
        with zipfile.ZipFile(rebuilt, "w") as archive:
            for name, payload in entries.items():
                archive.writestr(name, payload)
        with tempfile.TemporaryDirectory() as temp_dir:
            bundle_path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            bundle_path.write_bytes(rebuilt.getvalue())
            with self.assertRaisesRegex(RuntimeError, "no bytes"):
                mirror_windows.inspect_bundle(
                    bundle_path,
                    "Facebook.Muse",
                    "6.22.0.0",
                    {"signerSubject": publisher},
                )

    def test_inspect_bundle_keeps_desktop_windows_version_after_later_family(self):
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        version = "6.22.0.0"
        inner_manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">\n'
            f'  <Identity Name="Facebook.Muse" Publisher="{publisher}" Version="{version}" ProcessorArchitecture="x64" />\n'
            "  <Dependencies>\n"
            '    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />\n'
            '    <PackageDependency Name="Microsoft.WindowsAppRuntime.2" MinVersion="2.5.1.0" Publisher="CN=Microsoft Corporation" />\n'
            '    <TargetDeviceFamily Name="Windows.Universal" MinVersion="10.0.0.0" MaxVersionTested="10.0.0.0" />\n'
            "  </Dependencies>\n"
            "</Package>"
        )
        bundle_manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Bundle xmlns="http://schemas.microsoft.com/appx/2013/bundle" SchemaVersion="5.0">\n'
            f'  <Identity Name="Facebook.Muse" Publisher="{publisher}" Version="{version}" />\n'
            "  <Packages>\n"
            f'    <Package Type="application" Version="{version}" Architecture="x64" FileName="Facebook.Muse_{version}_x64.msix" Offset="0" Size="42" />\n'
            "  </Packages>\n"
            "</Bundle>"
        )
        inner_buffer = io.BytesIO()
        with zipfile.ZipFile(inner_buffer, "w") as inner_archive:
            inner_archive.writestr("AppxManifest.xml", inner_manifest)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("AppxMetadata/AppxBundleManifest.xml", bundle_manifest)
            archive.writestr(f"Facebook.Muse_{version}_x64.msix", inner_buffer.getvalue())
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "bundle.msixbundle"
            path.write_bytes(buffer.getvalue())
            info = mirror_windows.inspect_bundle(
                path,
                "Facebook.Muse",
                version,
                {"signerSubject": publisher},
            )
        self.assertEqual(info["minWindowsVersion"], "10.0.19041.0")
        self.assertEqual(info["maxVersionTested"], "10.0.26100.0")
        self.assertNotEqual(info["minWindowsVersion"], "10.0.0.0")

    def test_inspect_bundle_rejects_a_path_outside_the_archive(self):
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        version = "6.22.0.0"
        payload = self.bundle_bytes(publisher, version)
        rewritten = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(payload)) as source, zipfile.ZipFile(rewritten, "w") as target:
            for item in source.infolist():
                data = source.read(item)
                name = item.filename
                if name.endswith("_x64.msix"):
                    name = "../" + Path(name).name
                if name == "AppxMetadata/AppxBundleManifest.xml":
                    data = data.replace(
                        f'FileName="Facebook.Muse_{version}_x64.msix"'.encode(),
                        f'FileName="../Facebook.Muse_{version}_x64.msix"'.encode(),
                    )
                target.writestr(name, data)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(rewritten.getvalue())
            with self.assertRaisesRegex(RuntimeError, "not a single file name"):
                mirror_windows.inspect_bundle(
                    path,
                    "Facebook.Muse",
                    version,
                    {"signerSubject": publisher},
                )

    def test_inspect_bundle_rejects_an_unlisted_path_and_too_many_entries(self):
        """A bundle member that is not the listed package can still leave the archive.

        zip_entries used to keep every central-directory name, including ../,
        and it had no cap on how many members it would record.
        """
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        version = "6.22.0.0"
        payload = self.bundle_bytes(publisher, version)
        rewritten = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(payload)) as source, zipfile.ZipFile(rewritten, "w") as target:
            for item in source.infolist():
                target.writestr(item, source.read(item))
            target.writestr("../escaped.txt", b"outside")
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(rewritten.getvalue())
            with self.assertRaisesRegex(RuntimeError, "not a single file name|path|outside"):
                mirror_windows.inspect_bundle(
                    path,
                    "Facebook.Muse",
                    version,
                    {"signerSubject": publisher},
                )
        crowded = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(payload)) as source, zipfile.ZipFile(crowded, "w") as target:
            for item in source.infolist():
                target.writestr(item, source.read(item))
            for index in range(mirror_windows.MAX_PACKAGE_ENTRIES):
                target.writestr(f"pad{index}.txt", b"x")
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(crowded.getvalue())
            with self.assertRaisesRegex(RuntimeError, "too many|entry limit|entries"):
                mirror_windows.inspect_bundle(
                    path,
                    "Facebook.Muse",
                    version,
                    {"signerSubject": publisher},
                )

    def test_inspect_bundle_rejects_a_repeated_zip_entry(self):
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        version = "6.22.0.0"
        payload = bytearray(self.bundle_bytes(publisher, version))
        name = f"Facebook.Muse_{version}_x64.msix".encode()
        central_signature = bytes((0x50, 0x4B, 0x01, 0x02))
        central_at = payload.find(central_signature)
        entry = None
        while central_at >= 0:
            name_len = int.from_bytes(payload[central_at + 28:central_at + 30], "little")
            extra_len = int.from_bytes(payload[central_at + 30:central_at + 32], "little")
            comment_len = int.from_bytes(payload[central_at + 32:central_at + 34], "little")
            entry_len = 46 + name_len + extra_len + comment_len
            entry_name = bytes(payload[central_at + 46:central_at + 46 + name_len])
            if entry_name == name:
                entry = bytes(payload[central_at:central_at + entry_len])
                break
            central_at = payload.find(central_signature, central_at + 4)
        eocd_signature = bytes((0x50, 0x4B, 0x05, 0x06))
        eocd_at = payload.rfind(eocd_signature)
        if entry is None or eocd_at < 0:
            raise AssertionError("fixture is missing the x64 central directory entry")
        payload[eocd_at + 8:eocd_at + 10] = (int.from_bytes(payload[eocd_at + 8:eocd_at + 10], "little") + 1).to_bytes(2, "little")
        payload[eocd_at + 10:eocd_at + 12] = (int.from_bytes(payload[eocd_at + 10:eocd_at + 12], "little") + 1).to_bytes(2, "little")
        payload[eocd_at + 12:eocd_at + 16] = (int.from_bytes(payload[eocd_at + 12:eocd_at + 16], "little") + len(entry)).to_bytes(4, "little")
        payload[eocd_at + 16:eocd_at + 20] = (int.from_bytes(payload[eocd_at + 16:eocd_at + 20], "little") + len(entry)).to_bytes(4, "little")
        payload = payload[:eocd_at] + entry + payload[eocd_at:]
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(payload)
            with self.assertRaisesRegex(RuntimeError, "repeats"):
                mirror_windows.inspect_bundle(
                    path,
                    "Facebook.Muse",
                    version,
                    {"signerSubject": publisher},
                )

    def test_inspect_bundle_rejects_an_entry_above_the_size_limit(self):
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        version = "6.22.0.0"
        payload = bytearray(self.bundle_bytes(publisher, version))
        name = f"Facebook.Muse_{version}_x64.msix".encode()
        local_signature = bytes((0x50, 0x4B, 0x03, 0x04))
        local_at = payload.find(local_signature)
        found = False
        while local_at >= 0:
            name_len = int.from_bytes(payload[local_at + 26:local_at + 28], "little")
            entry_name = bytes(payload[local_at + 30:local_at + 30 + name_len])
            if entry_name == name:
                declared = (mirror_windows.MAX_PACKAGE_ENTRY_BYTES + 1).to_bytes(4, "little")
                payload[local_at + 18:local_at + 22] = declared
                payload[local_at + 22:local_at + 26] = declared
                found = True
                break
            local_at = payload.find(local_signature, local_at + 4)
        central_signature = bytes((0x50, 0x4B, 0x01, 0x02))
        central_at = payload.find(central_signature)
        central_found = False
        while central_at >= 0:
            name_len = int.from_bytes(payload[central_at + 28:central_at + 30], "little")
            entry_name = bytes(payload[central_at + 46:central_at + 46 + name_len])
            if entry_name == name:
                declared = (mirror_windows.MAX_PACKAGE_ENTRY_BYTES + 1).to_bytes(4, "little")
                payload[central_at + 20:central_at + 24] = declared
                payload[central_at + 24:central_at + 28] = declared
                central_found = True
                break
            central_at = payload.find(central_signature, central_at + 4)
        if not found or not central_found:
            raise AssertionError("fixture is missing the x64 package headers")
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(payload)
            with self.assertRaisesRegex(RuntimeError, "byte limit"):
                mirror_windows.inspect_bundle(
                    path,
                    "Facebook.Muse",
                    version,
                    {"signerSubject": publisher},
                )

    def test_inspect_bundle_rejects_a_listed_architecture_that_is_missing(self):
        publisher = "CN=00000000-0000-0000-0000-000000000000"
        version = "6.22.0.0"
        payload = self.bundle_bytes(publisher, version)
        buffer = io.BytesIO(payload)
        trimmed = io.BytesIO()
        with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(trimmed, "w") as target:
            for item in source.infolist():
                if item.filename.endswith("_arm64.msix"):
                    continue
                target.writestr(item, source.read(item))
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Facebook.Muse_6.22.0.0_neutral.msixbundle"
            path.write_bytes(trimmed.getvalue())
            with self.assertRaisesRegex(RuntimeError, "arm64"):
                mirror_windows.inspect_bundle(
                    path,
                    "Facebook.Muse",
                    version,
                    {"signerSubject": publisher},
                )

    def test_inspect_bundle_rejects_version_mismatch(self):
        publisher = "CN=Expected"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "bundle.msixbundle"
            path.write_bytes(self.bundle_bytes(publisher))
            with self.assertRaises(RuntimeError):
                mirror_windows.inspect_bundle(path, "Facebook.Muse", "9.9.9.9", {"signerSubject": publisher})

    def test_inspect_bundle_rejects_missing_manifest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "not-a-bundle.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("readme.txt", "not a package")
            with self.assertRaises(RuntimeError):
                mirror_windows.inspect_bundle(path, "Facebook.Muse", "6.22.0.0", {"signerSubject": "CN=Expected"})

    def test_verify_declared_dependencies_rejects_older_version(self):
        bundle = {
            "architectures": ["x64"],
            "declaredDependencies": [
                {
                    "name": "Microsoft.WindowsAppRuntime.2",
                    "minVersion": "2.7.2.0",
                    "type": "package",
                    "optional": False,
                }
            ],
        }
        dependencies = [
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.5.1.0", "architecture": "x64"},
        ]
        with self.assertRaises(RuntimeError):
            mirror_windows.verify_declared_dependencies(bundle, dependencies)
        short = [{"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7", "architecture": "x64"}]
        with self.assertRaises(RuntimeError):
            mirror_windows.verify_declared_dependencies(bundle, short)
        equal = [{"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "x64"}]
        mirror_windows.verify_declared_dependencies(bundle, equal)
        newer_bundle = {
            "architectures": ["x64", "arm64"],
            "declaredDependencies": [
                {
                    "name": "Microsoft.WindowsAppRuntime.2",
                    "minVersion": "2.8.0.0",
                    "type": "package",
                    "optional": False,
                }
            ],
        }
        short_runtime = [
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.8", "architecture": "x64"},
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.8.0", "architecture": "arm64"},
        ]
        mirror_windows.verify_declared_dependencies(newer_bundle, short_runtime)
        still_old = [
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "x64"},
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": "arm64"},
        ]
        with self.assertRaisesRegex(RuntimeError, "2.8.0.0"):
            mirror_windows.verify_declared_dependencies(newer_bundle, still_old)

    def test_release_stops_when_probe_version_differs_from_package(self):
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.assert_release_versions_consistent(
                "6.27.0.0",
                "muse-app-6.25.0.0",
                "6.25.0.0",
            )
        message = str(caught.exception)
        self.assertIn("6.27.0.0", message)
        self.assertIn("6.25.0.0", message)
        self.assertIn("refusing to publish", message)

    def test_release_versions_accept_verified_package(self):
        mirror_windows.assert_release_versions_consistent(
            "6.25.0.0",
            "muse-app-6.25.0.0",
            "6.25.0.0",
        )

    def test_release_stops_when_package_version_is_not_four_numbers(self):
        """A short or padded version is not a publishable Muse tag.

        String equality used to accept 7.19 and 07.19.0.0 together with a
        matching tag. Those are not the four-number version already published,
        so the mirror must stop before it writes a release manifest.
        """
        for version in ("7.19", "07.19.0.0", "7.19.0.0-preview"):
            with self.subTest(version=version):
                with self.assertRaisesRegex(RuntimeError, "not four dotted numbers"):
                    mirror_windows.assert_release_versions_consistent(
                        version,
                        f"muse-app-{version}",
                        version,
                    )


    def test_checksum_file_uses_two_spaces(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            mirror_windows.write_checksums(out_dir, [("b.appx", "ab" * 32), ("a.msixbundle", "cd" * 32)])
            text = (out_dir / "SHA256SUMS-windows.txt").read_text(encoding="utf-8")
        self.assertEqual(text, f"{'cd' * 32}  a.msixbundle\n{'ab' * 32}  b.appx\n")

    def test_checksum_file_rejects_missing_duplicate_and_empty_entries(self):
        digest = "ab" * 32
        other = "cd" * 32
        cases = (
            ([(None, digest)], "missing"),
            ([("a.appx", None)], "missing"),
            ([("a.appx", digest), ("A.appx", other)], "repeats"),
            ([("a.appx", digest), ("a.appx", other)], "repeats"),
            ([("a.appx", "")], "not a lowercase SHA-256"),
            ([("a.appx", "AB" * 32)], "not a lowercase SHA-256"),
            ([("../a.appx", digest)], "not a plain file name"),
            ([("dir/a.appx", digest)], "not a plain file name"),
            ([(" ", digest)], "not a plain file name"),
        )
        for entries, message in cases:
            with self.subTest(message=message, entries=entries):
                with tempfile.TemporaryDirectory() as temp_dir:
                    out_dir = Path(temp_dir)
                    previous = out_dir / "SHA256SUMS-windows.txt"
                    previous.write_text("kept\n", encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, message):
                        mirror_windows.write_checksums(out_dir, entries)
                    self.assertEqual(previous.read_text(encoding="utf-8"), "kept\n")

    def test_checksum_file_order_is_stable_for_distinct_names(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            first = "11" * 32
            second = "22" * 32
            third = "33" * 32
            mirror_windows.write_checksums(
                out_dir,
                [("Zed.appx", third), ("beta.appx", second), ("Alpha.appx", first)],
            )
            text = (out_dir / "SHA256SUMS-windows.txt").read_text(encoding="utf-8")
        self.assertEqual(
            text,
            f"{first}  Alpha.appx\n{second}  beta.appx\n{third}  Zed.appx\n",
        )

    def test_marketplace_issuer_matcher(self):
        self.assertTrue(mirror_windows.issuer_is_microsoft_marketplace("CN=Microsoft Marketplace CA G2"))
        self.assertTrue(
            mirror_windows.issuer_is_microsoft_marketplace("CN=Microsoft Marketplace CA, O=Microsoft Corporation")
        )
        self.assertTrue(
            mirror_windows.issuer_is_microsoft_marketplace("CN=Microsoft Marketplace CA G 026")
        )
        self.assertFalse(mirror_windows.issuer_is_microsoft_marketplace("CN=Someone Else"))
        self.assertFalse(mirror_windows.issuer_is_microsoft_marketplace("CN=Microsoft Marketplace CAB"))
        self.assertFalse(mirror_windows.issuer_is_microsoft_marketplace("CN=Microsoft Marketplace CAExtra"))

    def test_parse_certificate_text(self):
        parsed = mirror_windows.parse_certificate_text(
            "subject=CN=Package Signer\nissuer=CN=Microsoft Marketplace CA G2\n"
        )
        self.assertEqual(parsed["subject"], "CN=Package Signer")
        self.assertEqual(parsed["issuer"], "CN=Microsoft Marketplace CA G2")

    def test_certificate_text_stops_past_one_mebibyte(self):
        """An openssl print past 1 MiB is not the signer subject and issuer."""
        huge = "subject=CN=Package Signer\n" + ("x" * (1024 * 1024))
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.parse_certificate_text(huge)
        self.assertIn("more than 1048576 bytes", str(caught.exception))
        self.assertNotIn("Package Signer", str(caught.exception))

    def test_verify_extracted_pkcs7_accepts_marketplace_signer(self):
        openssl = mirror_windows.find_executable(("openssl",))
        if not openssl:
            self.skipTest("openssl is not installed")
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            key = directory / "key.pem"
            cert = directory / "cert.pem"
            payload = directory / "payload.bin"
            signature = directory / "signature.p7x"
            payload.write_bytes(b"offline-signature-fixture")
            # Bound both openssl calls. A prompt or a stuck child used to wait
            # until the 20 minute Windows job limit.
            subprocess.run(
                [
                    openssl, "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", str(key), "-out", str(cert),
                    "-days", "1", "-nodes", "-subj", "/CN=Microsoft Marketplace CA",
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
            subprocess.run(
                [
                    openssl, "cms", "-sign", "-binary",
                    "-in", str(payload), "-signer", str(cert), "-inkey", str(key),
                    "-outform", "DER", "-nodetach", "-out", str(signature),
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
            certificate = mirror_windows.verify_extracted_pkcs7(signature)
        self.assertTrue(mirror_windows.issuer_is_microsoft_marketplace(certificate["issuer"]))

    def test_signature_result_stops_past_one_mebibyte(self):
        """A signature body past 1 MiB is not the status object."""
        huge = "{" + (" " * (1024 * 1024))
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.signature_result_object(huge, "package.msixbundle")
        self.assertIn("more than 1048576 bytes", str(caught.exception))

    def test_signature_result_rejects_a_json_list(self):
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.signature_result_object("[]", "package.msixbundle")
        self.assertIn("response is not an object", str(caught.exception))

    def test_signature_tool_timeout_stops(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            signature = Path(temp_dir) / "signature.p7x"
            signature.write_bytes(b"not-read")

            def hang(*_args, **kwargs):
                self.assertEqual(kwargs["timeout"], 60)
                raise subprocess.TimeoutExpired(_args[0], kwargs["timeout"])

            with mock.patch.object(mirror_windows.subprocess, "run", hang):
                with self.assertRaisesRegex(RuntimeError, "timed out after 60s"):
                    mirror_windows.verify_extracted_pkcs7(signature)

    def test_mirror_job_stops_if_it_hangs(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count("timeout-minutes:"), 1)
        job = workflow.split("jobs:", 1)[1]
        self.assertIn("runs-on: windows-latest", job)
        self.assertLess(job.index("runs-on: windows-latest"), job.index("timeout-minutes: 360"))
        self.assertLess(job.index("timeout-minutes: 360"), job.index("steps:"))
        self.assertIn("group: muse-app-mirror", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        self.assertIn("`timeout-minutes` 是 360", architecture)
        self.assertIn("`timeout-minutes` 是 360", operations)
        self.assertIn("Absence compares scheduled runs 12 hours apart.", workflow)
        self.assertNotIn("90 minutes apart", workflow)

    def test_ci_jobs_stop_if_they_hang(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        triggers, _jobs = workflow.split("jobs:", 1)
        self.assertIn("pull_request:", triggers)
        self.assertNotIn("pull_request_target:", triggers)
        push_at = triggers.index("push:")
        branch_filter = triggers.index("branches: [main]", push_at)
        pull_at = triggers.index("pull_request:", branch_filter)
        self.assertLess(branch_filter, pull_at)
        self.assertNotIn("branches:", triggers[pull_at:])
        self.assertEqual(workflow.count("timeout-minutes:"), 3)
        self.assertEqual(workflow.count("python -W error::SyntaxWarning -m compileall -q -f scripts tests"), 3)
        self.assertEqual(workflow.count("scripts/prove-arm64-checksums.ps1"), 2)
        self.assertEqual(workflow.count("python -m pip install --disable-pip-version-check -r requirements.txt"), 3)
        self.assertNotIn("jsonschema==", workflow)
        self.assertNotIn("python -m py_compile scripts/probe_release.py scripts/mirror_windows.py", workflow)
        windows = "runs-on: windows-latest\n    timeout-minutes: 20"
        arm = "runs-on: windows-11-arm\n    timeout-minutes: 25"
        linux = "runs-on: ubuntu-latest\n    timeout-minutes: 15"
        self.assertIn(windows, workflow)
        self.assertIn(arm, workflow)
        self.assertIn(linux, workflow)
        self.assertEqual(workflow.count("persist-credentials: false"), 3)
        self.assertNotIn("persist-credentials: true", workflow)
        self.assertEqual(workflow.count("cache: pip\n"), 3)
        self.assertEqual(workflow.count("cache-dependency-path: requirements.txt"), 3)
        self.assertNotIn("cache: true", workflow)
        concurrency = workflow.split("concurrency:", 1)[1].split("jobs:", 1)[0]
        self.assertIn("group: ci-${{ github.workflow }}-${{ github.ref }}", concurrency)
        self.assertIn("cancel-in-progress: false", concurrency)
        self.assertNotIn("cancel-in-progress: true", workflow)

    def test_arm64_real_install_is_manual_only(self):
        workflow = (ROOT / ".github" / "workflows" / "arm64-install.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("pull_request:", workflow)
        self.assertNotIn("push:", workflow)
        self.assertIn("runs-on: windows-11-arm", workflow)
        self.assertIn("timeout-minutes: 45", workflow)
        self.assertIn("permissions:", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("PROCESSOR_ARCHITECTURE", workflow)
        self.assertIn("gh release download", workflow)
        self.assertIn("Install-Muse.ps1", workflow)
        self.assertNotIn("-Online", workflow)
        self.assertNotIn("-WhatIf", workflow)
        self.assertIn("Facebook.Muse", workflow)
        self.assertIn("Microsoft.WindowsAppRuntime.2", workflow)
        self.assertIn("Arm64", workflow)
        self.assertIn("SHA256SUMS-windows.txt", workflow)
        self.assertIn("scripts/prove-arm64-checksums.ps1", workflow)
        self.assertNotIn("Expected 3 checksum lines", workflow)
        self.assertNotIn("$ok -ne 3", workflow)
        self.assertIn("$null -ne $LASTEXITCODE -and $LASTEXITCODE -ne 0", workflow)
        self.assertNotIn("if ($LASTEXITCODE -ne 0)", workflow)
        script = (ROOT / "scripts" / "prove-arm64-checksums.ps1").read_text(encoding="utf-8")
        self.assertNotIn("-ne 3", script)
        self.assertIn("does not match the list", script)

    def test_arm64_checksum_proof_accepts_an_extra_listed_runtime(self):
        """A second listed arm64 runtime is still a successful proof.

        The workflow used to require exactly three package files. One bundle
        plus the x64 runtime plus one arm64 runtime is three. A release that
        also lists another *_arm64__ runtime already installed those files,
        then the proof threw. The count now follows SHA256SUMS-windows.txt.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        names = (
            "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
            "Microsoft.WindowsAppRuntime.2_2.8.0.0_arm64__8wekyb3d8bbwe.appx",
        )
        script = ROOT / "scripts" / "prove-arm64-checksums.ps1"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            lines = []
            for name in names:
                path = root / name
                path.write_text(f"fixture-not-a-package {name}\n", encoding="utf-8")
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                lines.append(f"{digest}  {name}")
            (root / "SHA256SUMS-windows.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            (root / "Install-Muse.ps1").write_text("not hashed\n", encoding="utf-8")
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(script), "-Destination", str(root)],
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        self.assertEqual(output.count("OK  "), 4)
        self.assertIn(names[-1], output)
        self.assertNotIn("Expected 3 checksum lines", output)

    def test_arm64_checksum_proof_rejects_a_listed_package_that_changed(self):
        """A listed package whose bytes no longer match stops the proof.

        The extra runtime is still named by the list. Only its bytes differ
        from the hash written before the script runs.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        names = (
            "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
            "Microsoft.WindowsAppRuntime.2_2.8.0.0_arm64__8wekyb3d8bbwe.appx",
        )
        script = ROOT / "scripts" / "prove-arm64-checksums.ps1"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            lines = []
            for name in names:
                path = root / name
                path.write_text("fixture-not-a-package " + name + "\n", encoding="utf-8")
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                lines.append(digest + "  " + name)
            changed = root / names[-1]
            changed.write_text("fixture-bytes-changed\n", encoding="utf-8")
            (root / "SHA256SUMS-windows.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(script), "-Destination", str(root)],
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
        output = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, output)
        self.assertIn("SHA-256 does not match for", output)
        self.assertIn(names[-1], output)

    def test_arm64_checksum_proof_rejects_a_listed_package_left_out(self):
        """A name in the checksum list still has to be in the folder.

        Hashing only the packages that happen to be present would ignore a
        listed arm64 runtime that the download step dropped.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        present = (
            "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
        )
        missing = "Microsoft.WindowsAppRuntime.2_2.8.0.0_arm64__8wekyb3d8bbwe.appx"
        script = ROOT / "scripts" / "prove-arm64-checksums.ps1"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            lines = []
            for name in present:
                path = root / name
                path.write_text("fixture-not-a-package " + name + "\n", encoding="utf-8")
                lines.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + name)
            lines.append("ab" * 32 + "  " + missing)
            (root / "SHA256SUMS-windows.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(script), "-Destination", str(root)],
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
        output = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, output)
        self.assertIn("SHA256SUMS-windows.txt names", output)
        self.assertIn(missing, output)

    def test_verify_extracted_pkcs7_rejects_garbage(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            signature = Path(temp_dir) / "bad.p7x"
            signature.write_bytes(b"not-a-pkcs7")
            with self.assertRaises(RuntimeError):
                mirror_windows.verify_extracted_pkcs7(signature)


class InstallScriptStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))

    def test_script_checks_checksums_before_install(self):
        checksum_at = self.script.index("Get-FileHash")
        install_at = self.script.index("Add-AppxPackage")
        self.assertLess(checksum_at, install_at)
        self.assertIn("SHA256SUMS-windows.txt", self.script)
        self.assertIn("does not name a $packageIdentity msixbundle", self.script)
        self.assertLess(
            self.script.index("Those two records are not the same file"),
            self.script.index("Add-AppxPackage"),
        )

    def test_exit_code_42_covers_a_zero_byte_file_already_in_the_folder(self):
        zero_at = self.script.index("File listed in SHA256SUMS-windows.txt is 0 bytes: $fileName")
        missing_at = self.script.index("Missing file listed in SHA256SUMS-windows.txt: $fileName")
        folder_at = self.script.index("but that name is a folder in this directory, not the package file")
        self.assertLess(missing_at, folder_at)
        self.assertLess(folder_at, zero_at)
        self.assertIn("Stop-Install -Code 42", self.script[folder_at - 180:folder_at])
        self.assertIn("Stop-Install -Code 42", self.script[zero_at - 220:zero_at])
        self.assertNotIn("Stop-Install -Code 31", self.script[zero_at - 220:zero_at])
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        self.assertEqual(readme.count("42 是清单点名的文件缺失、那个文件是 0 字节，或这个名字在文件夹里是一个文件夹而不是文件"), 1)
        self.assertEqual(readme_en.count("42 is a file named by the checksum list that is missing, that file is 0 bytes, or that name is a folder here instead of a file"), 1)
        self.assertEqual(readme.count("35 是路径太长。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不安装。下一步是换一个更短的文件夹，或用 `-Destination` 指到短路径，例如 `C:\\MuseAppMirror`。文件夹名里的中文和空格本身可以用。"), 1)
        self.assertEqual(readme_en.count("35 is a path that is too long. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is installed. The next step is a shorter folder, or `-Destination` naming a short folder such as `C:\\MuseAppMirror`. Chinese characters and spaces in the folder name are fine."), 1)
        self.assertIn("\n- 35 是路径太长。", readme)
        self.assertIn("\n- 35 is a path that is too long.", readme_en)
        self.assertNotIn("没有安装。\\n- 35", readme)
        self.assertNotIn("nothing was installed.\\n- 35", readme_en)
        self.assertEqual(page.count("42 是文件缺失、是 0 字节，或这个名字是文件夹"), 0)
        self.assertEqual(app.count("42 是文件缺失、是 0 字节，或这个名字是文件夹"), 0)
        self.assertEqual(app.count("42 is a missing file, that file is 0 bytes, or that name is a folder"), 0)
        self.assertEqual(notes.count("42 是文件缺失、是 0 字节，或这个名字是文件夹"), 1)
        self.assertEqual(notes.count("42 is a missing file, that file is 0 bytes, or that name is a folder"), 1)
        self.assertNotIn("42 是清单点名的文件缺失；", readme)
        self.assertNotIn("42 is a file named by the checksum list that is missing;", readme_en)

    def test_script_supports_preview_and_verify_only(self):
        self.assertIn("[switch]$VerifyOnly", self.script)
        self.assertIn("SupportsShouldProcess", self.script)
        self.assertIn("WhatIf", self.script)
        preview = self.script.index('WhatIf: would install $($bundle.Name).')
        closing = self.script.index("Nothing was installed. Run the same command again $again.", preview)
        install = self.script.rindex("Add-AppxPackage -Path $bundle.FullName")
        self.assertLess(preview, closing)
        self.assertLess(closing, install)
        self.assertIn("SkipDependencies", self.script)
        self.assertIn("$PSStyle.OutputRendering = 'PlainText'", self.script)

    def test_script_does_not_bypass_policy(self):
        lowered = self.script.lower()
        self.assertNotIn("bypassgrouppolicy", lowered)
        self.assertNotIn("-allowunsigned", lowered)
        self.assertNotIn("-allusers", lowered)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("不要再开一个「以管理员身份运行」的窗口去跑 `Add-AppxPackage`", readme)
        self.assertNotIn("在管理员终端中运行 `Add-AppxPackage`", readme)
        self.assertIn("Do not open another window with Run as administrator and run `Add-AppxPackage`", readme_en)
        self.assertNotIn("An elevated terminal running `Add-AppxPackage`", readme_en)

    def test_online_mode_downloads_before_checksums(self):
        self.assertIn("[switch]$Online", self.script)
        self.assertIn("$PSCommandPath -match", self.script)
        self.assertIn("MuseAppMirror", self.script)
        self.assertIn("releases/latest/download", self.script)
        self.assertIn("SHA256SUMS-windows.txt", self.script)
        download_at = self.script.index("Receive-ReleasePackages")
        checksum_at = self.script.index("Get-FileHash -Algorithm SHA256 -LiteralPath $filePath")
        self.assertLess(download_at, checksum_at)
        self.assertNotIn("Invoke-Expression", self.script)
        self.assertIn("curl.exe", self.script)
        self.assertNotIn("DownloadString", self.script)

    def test_online_mode_uses_fixed_download_names(self):
        receive = self.script[self.script.index("function Receive-ReleasePackages"):]
        next_function = receive.find("\nfunction ", 1)
        if next_function != -1:
            receive = receive[:next_function]
        self.assertNotIn("api.github.com", self.script)
        self.assertNotIn("Invoke-RestMethod", self.script)
        self.assertIn("function Get-ReleaseDownloadBase", self.script)
        self.assertIn('"$downloadBase/SHA256SUMS-windows.txt"', self.script)
        self.assertIn('"$downloadBase/release-manifest.json"', self.script)
        sums_at = receive.index('"$downloadBase/SHA256SUMS-windows.txt"')
        manifest_at = receive.index('"$downloadBase/release-manifest.json"')
        package_at = receive.index("EscapeDataString($fileName)")
        size_at = receive.index("$sizeByName[$fileName]")
        self.assertLess(sums_at, manifest_at)
        self.assertLess(manifest_at, size_at)
        self.assertLess(size_at, package_at)
        self.assertIn("releases/download/$Tag", self.script)
        self.assertIn("$assetName.Replace('~', '.')", self.script)
        self.assertIn("function Save-ReleaseFileUnlessCurrent", self.script)
        sums_keep = receive.index('Save-ReleaseFileUnlessCurrent -Url "$downloadBase/SHA256SUMS-windows.txt"')
        manifest_keep = receive.index('Save-ReleaseFileUnlessCurrent -Url "$downloadBase/release-manifest.json"')
        package_save = receive.index("Save-ReleaseFile -Url $fileUrl")
        self.assertLess(sums_keep, manifest_keep)
        self.assertLess(manifest_keep, package_save)
        self.assertNotIn(
            'Save-ReleaseFile -Url "$downloadBase/SHA256SUMS-windows.txt"',
            receive,
        )
        helper = self.script[self.script.index("function Save-ReleaseFileUnlessCurrent"):self.script.index("function Receive-ReleasePackages")]
        self.assertLess(
            helper.index("if ($currentHash -eq $incomingHash)"),
            helper.index("Move-Item -LiteralPath $incoming -Destination $TargetPath"),
        )
        self.assertLess(
            self.script.index("Test-HttpsUrl -Url $Url"),
            self.script.index("--output $partPath"),
        )
        curl_line = self.script[self.script.index("& $curl.Source"):self.script.index("--output $partPath")]
        self.assertIn("--location", curl_line)
        self.assertIn("--proto-redir =https", curl_line)
        self.assertIn("--progress-bar", curl_line)
        self.assertNotIn("--silent", curl_line)
        self.assertLess(curl_line.index("--location"), curl_line.index("--proto-redir =https"))
        self.assertLess(
            self.script.index("Still working on $FileName. A slow connection can sit here for several minutes."),
            self.script.index("& $curl.Source"),
        )

    def test_online_mode_skips_the_other_runtime_architecture(self):
        receive = self.script[self.script.index("function Receive-ReleasePackages"):self.script.index("$architectureName = Get-TargetArchitecture")]
        self.assertIn("$fileName -notlike \"*_${architectureName}__*\"", receive)
        self.assertLess(
            receive.index("this PC is $architectureName, so that runtime is not downloaded"),
            receive.index("Save-ReleaseFile -Url $fileUrl"),
        )
        self.assertLess(
            receive.index("this PC is $architectureName, so that runtime is not downloaded"),
            receive.index("already matches this release"),
        )
        verify = self.script[self.script.index("Verifying package checksums"):self.script.index("$bundleName = @(")]
        self.assertLess(
            verify.index("not downloaded; this PC is $architectureName"),
            verify.index("Missing file listed in SHA256SUMS-windows.txt"),
        )
        self.assertIn("($Online -or $invokedFromRelease)", verify)
        names = [
            "Facebook.Muse_6.33.100.0_neutral_._8xx8rvfyw5nnt.msixbundle",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
        ]
        for architecture, skipped in (("x64", names[2]), ("arm64", names[1])):
            downloaded = [
                name
                for name in names
                if not (
                    name.endswith(".appx")
                    and "__" in name
                    and not name.endswith(".msixbundle")
                    and f"_{architecture}__" not in name
                )
            ]
            self.assertIn(names[0], downloaded)
            self.assertNotIn(skipped, downloaded)
            self.assertEqual(len(downloaded), 2)

    def test_installs_bundle_named_by_checksums(self):
        self.assertNotIn("Filter 'Facebook.Muse_*.msixbundle'", self.script)
        self.assertIn("SHA256SUMS-windows.txt does not name a $packageIdentity msixbundle.", self.script)
        self.assertIn("function Get-ManifestPackageIdentity", self.script)
        self.assertIn("Get-AppxPackage -Name $packageIdentity", self.script)
        self.assertNotIn("Get-AppxPackage -Name 'Facebook.Muse'", self.script)
        identity_at = self.script.index("$packageIdentity = Get-ManifestPackageIdentity")
        install_at = self.script.index("Add-AppxPackage -Path $bundle.FullName")
        self.assertLess(identity_at, install_at)

    def test_architecture_selection_matches_only_that_dependency(self):
        native = self.script[self.script.index("function Get-NativeArchitecture"):self.script.index("function Get-TargetArchitecture")]
        target = self.script[self.script.index("function Get-TargetArchitecture"):self.script.index("function Get-ReleaseDownloadBase")]
        self.assertIn("$processorArchitecture -eq 'ARM64'", native)
        self.assertIn("$processorArchitectureWow -eq 'ARM64'", native)
        self.assertIn("$processorArchitecture -eq 'AMD64'", native)
        self.assertIn("$processorArchitectureWow -eq 'AMD64'", native)
        self.assertIn("$processorArchitecture -eq 'X86'", native)
        self.assertIn(".ToUpperInvariant()", native)
        self.assertNotIn("M343_", native)
        self.assertNotIn("$env:M", native)
        self.assertLess(native.index("$env:PROCESSOR_ARCHITEW6432"), native.index("return 'arm64'"))
        self.assertIn("$processorArchitectureWow -ne 'AMD64'", native)
        self.assertLess(native.index("return 'arm64'"), native.index("return 'x64'"))
        self.assertLess(native.index("return 'x64'"), native.index("return 'x86'"))
        self.assertLess(native.index("return 'x86'"), native.index("return 'unknown'"))
        self.assertNotIn("M143_NATIVE_ARCHITECTURE", native)
        self.assertIn("if ($native -eq 'x86')", target)
        self.assertIn("if ($native -eq 'unknown')", target)
        self.assertLess(
            target.index("This PC is 32-bit (x86)"),
            target.index("processor architecture was not recognized"),
        )
        self.assertLess(
            target.index("processor architecture was not recognized"),
            target.index("if ($Requested -eq 'auto')"),
        )
        self.assertLess(
            target.index("if ($Requested -eq 'auto')"),
            target.index("if ($Requested -ne $native)"),
        )
        self.assertIn("Stop-Install -Code 10 -Message", target)
        self.assertIn("Nothing was downloaded and nothing was installed.", target)
        self.assertIn("if ($Requested -ne $native)", target)
        self.assertLess(
            self.script.index("$architectureName = Get-TargetArchitecture -Requested $Architecture"),
            self.script.index("Verifying package checksums"),
        )
        dependency = self.script[self.script.index("$verifiedNames |"):self.script.index("if ($dependencies.Count -eq 0)")]
        self.assertIn("$_ -like '*.appx'", dependency)
        self.assertIn('$_ -like "*_${architectureName}__*"', dependency)
        self.assertIn("$_ -notlike ($packageIdentity + '_*')", dependency)
        names = [
            "Facebook.Muse_6.31.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
            "SHA256SUMS-windows.txt",
        ]
        for architecture, expected in (
            ("x64", names[1]),
            ("arm64", names[2]),
        ):
            matched = [
                name
                for name in names
                if name.endswith(".appx")
                and f"_{architecture}__" in name
                and not name.endswith(".msixbundle")
            ]
            self.assertEqual(matched, [expected])

    def test_offline_names_stay_plain_and_dependencies_are_verified(self):
        self.assertEqual(self.script.count("Checksum entry is not a plain file name"), 2)
        reason = "so this checksum list cannot be used. Nothing is downloaded and nothing is installed."
        self.assertEqual(self.script.count(reason), 2)
        verify_at = self.script.index("Verifying package checksums")
        offline_guard = self.script.index("Checksum entry is not a plain file name", verify_at)
        hash_at = self.script.index(
            "(Get-FileHash -Algorithm SHA256 -LiteralPath $filePath).Hash.ToLowerInvariant()",
            verify_at,
        )
        self.assertLess(offline_guard, hash_at)
        self.assertLess(offline_guard, self.script.index(reason, offline_guard))
        receive = self.script[self.script.index("function Receive-ReleasePackages"):verify_at]
        online_guard = receive.index("Checksum entry is not a plain file name")
        self.assertLess(online_guard, receive.index("so that runtime is not downloaded"))
        self.assertLess(online_guard, receive.index(reason))
        self.assertEqual(self.script.count("$fileName.EndsWith('.')"), 2)
        self.assertLess(receive.index("$fileName.EndsWith('.')"), online_guard)
        self.assertLess(
            self.script.index("$fileName.EndsWith('.')", verify_at),
            hash_at,
        )
        self.assertIn("$verifiedNames += $fileName", self.script)
        dependency_at = self.script.index("$verifiedNames |")
        self.assertLess(hash_at, dependency_at)
        self.assertLess(dependency_at, self.script.index("Add-AppxPackage -Path $dependency.FullName"))
        self.assertNotIn("Get-ChildItem -LiteralPath $packageDir -Filter '*.appx'", self.script)

    def test_error_paths_name_the_reason(self):
        self.assertIn("This PC is $native, so -Architecture $Requested cannot be installed.", self.script)
        self.assertLess(
            self.script.index("if ($Requested -ne $native)"),
            self.script.index("Add-AppxPackage"),
        )
        self.assertIn("Windows will not replace it with older version", self.script)
        self.assertIn("from -ReleaseTag $ReleaseTag", self.script)
        self.assertLess(
            self.script.index("if ($ReleaseTag)"),
            self.script.index("from -ReleaseTag $ReleaseTag"),
        )
        self.assertLess(
            self.script.index("Windows will not replace it with older version"),
            self.script.rindex("Add-AppxPackage -Path $bundle.FullName"),
        )
        self.assertIn("Could not download $FileName after 6 attempts", self.script)
        self.assertIn("HTTP 407). This PC's proxy refused the download.", self.script)
        self.assertIn("before any retry", self.script)
        self.assertIn("already retried this server response", self.script)
        self.assertNotIn("403 or 429 means GitHub refused or limited it.", self.script)
        self.assertIn("Sign in to this network's proxy, or ask whoever runs it to allow github.com", self.script)
        self.assertIn("The TLS certificate check failed.", self.script)
        self.assertIn("Ask whoever runs this network to fix the TLS certificate", self.script)
        self.assertIn("The download could not be written because the disk is full.", self.script)
        self.assertNotIn("exit 22 with 407 means this PC's proxy refused the download; exit 22 with 403", self.script)
        self.assertIn("Do not turn certificate checking off", self.script)
        save = self.script.split("function Save-ReleaseFile", 1)[1].split("function Save-ReleaseFileUnlessCurrent", 1)[0]
        self.assertNotIn(" -k ", save)
        self.assertNotIn("--insecure", save)
        self.assertNotIn("insecure", save.lower())
        self.assertIn("the release lists $ExpectedSize", self.script)
        self.assertLess(
            self.script.index("the release lists $ExpectedSize"),
            self.script.index("No package was installed.", self.script.index("the release lists $ExpectedSize")),
        )
        self.assertIn("-Repository $Repo is not owner/name.", self.script)
        self.assertIn("leave -Repository off.", self.script)
        self.assertLess(
            self.script.index("-Repository $Repo is not owner/name."),
            self.script.index("Test-ReleaseTagExists -Repo $Repo -Tag $Tag"),
        )
        self.assertIn("-ReleaseTag $Tag is not a release name.", self.script)
        self.assertIn("-ReleaseTag $Tag was not found.", self.script)
        self.assertIn("Stop-Install -Code 24 -Message \"Could not check -ReleaseTag $Tag (HTTP $status). This does not mean the tag is missing. Check the network and run the same command again. Do not turn certificate checking off.", self.script)
        self.assertIn("This does not mean the tag is missing.", self.script)
        self.assertLess(
            self.script.index("-ReleaseTag $Tag is not a release name."),
            self.script.index("Test-ReleaseTagExists -Repo $Repo -Tag $Tag"),
        )
        self.assertLess(
            self.script.index("Test-ReleaseTagExists -Repo $Repo -Tag $Tag"),
            self.script.index("New-Item -ItemType Directory -Force -Path $TargetDirectory"),
        )
        tag_check = self.script.split("function Test-ReleaseTagExists", 1)[1].split("function Save-ReleaseFile", 1)[0]
        self.assertNotIn("$env:M", tag_check)
        self.assertLess(
            tag_check.index("if (-not $curl)"),
            tag_check.index("Get-CurlHttpStatus -CurlPath $curl.Source"),
        )
        self.assertLess(
            self.script.index("-ReleaseTag $Tag was not found."),
            self.script.index("Downloading release files from $Repo"),
        )
        self.assertLess(
            self.script.index("Nothing was downloaded and nothing was installed.", self.script.index("-ReleaseTag $Tag is not a release name.")),
            self.script.index('"$downloadBase/SHA256SUMS-windows.txt"'),
        )
        self.assertIn("Not enough free disk space to download Muse and its runtime", self.script)
        self.assertIn("about 220 MB for Muse in recent releases", self.script)
        self.assertIn("Free at least 700 MB", self.script)
        self.assertIn("this folder refused the write", self.script)
        self.assertIn("this account cannot write there", self.script)
        self.assertEqual(self.script.count("because this folder's path is too long"), 2)
        self.assertEqual(self.script.count("because this path is too long"), 1)
        self.assertEqual(self.script.count("because another program has that file open"), 2)
        self.assertEqual(self.script.count("Stop-Install -Code 38"), 2)
        self.assertIn("Chinese characters and spaces in the folder name are fine.", self.script)
        self.assertLess(
            self.script.index("because this path is too long"),
            self.script.index("Could not create the download folder. No package was installed."),
        )
        self.assertLess(
            self.script.index("Get-PSDrive -Name $spaceName"),
            self.script.index('"$downloadBase/SHA256SUMS-windows.txt"'),
        )
        self.assertLess(
            self.script.index("[System.IO.Path]::GetTempPath()"),
            self.script.index('"$downloadBase/SHA256SUMS-windows.txt"'),
        )
        self.assertIn("The same disk is checked once.", self.script)
        drive_check = self.script.split("$spaceRoots = @(", 1)[1].split("$downloadBase = Get-ReleaseDownloadBase", 1)[0]
        self.assertNotIn("$env:M", drive_check)
        self.assertLess(
            drive_check.index("if ($driveName.Length -ge 2 -and $driveName[1] -eq ':')"),
            drive_check.index("Get-PSDrive -Name $spaceName"),
        )
        self.assertLess(
            drive_check.index("$driveName.StartsWith('\\\\')"),
            drive_check.index("Get-PSDrive -Name $spaceName"),
        )
        self.assertLess(drive_check.index("Get-PSDrive -Name $spaceName"), drive_check.index("$drive.Free -lt 700MB"))
        self.assertIn("No package was installed.", self.script)
        self.assertIn("Could not read release-manifest.json", self.script)
        dependency_call = self.script.index("Add-AppxPackage -Path $dependency.FullName -ErrorAction Stop")
        self.assertLess(dependency_call, self.script.index("The runtime was not installed, so Muse was not installed either.", dependency_call))
        self.assertLess(
            self.script.index("The runtime was not installed, so Muse was not installed either.", dependency_call),
            self.script.rindex("Add-AppxPackage -Path $bundle.FullName"),
        )
        self.assertIn("Downloaded packages for release $releaseLabel. Next: checksums.", self.script)
        install_call = self.script.rindex("Add-AppxPackage -Path $bundle.FullName")
        confirm = self.script.index("Write-InstallScope -Version $registeredMuse.Version", install_call)
        self.assertLess(install_call, confirm)
        scope_fn = self.script.index("function Write-InstallScope")
        self.assertLess(scope_fn, install_call)
        self.assertLess(scope_fn, self.script.index("Muse $Version is installed for this account (Status Ok). Launch it from the Start menu.", scope_fn))
        self.assertLess(scope_fn, self.script.index("Muse $Version is installed for every account on this PC (Status Ok). Launch it from the Start menu.", scope_fn))
        self.assertLess(install_call, self.script.index("Muse was not registered for this account", install_call))
        self.assertLess(install_call, self.script.index("Windows reported Status $reportedStatus", install_call))
        self.assertLess(install_call, self.script.index("[string]$_.Status -eq 'Ok'", install_call))
        self.assertIn("Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.", self.script)
        self.assertIn("Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.", self.script)
        verify_only = self.script.index("if ($VerifyOnly)")
        verify_line = self.script.index("Checksums match, so nothing was installed.", verify_only)
        self.assertLess(verify_line, self.script.index("Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.", verify_line))
        self.assertLess(
            self.script.index("Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.", verify_only),
            self.script.index("return", verify_line),
        )
        same_version = self.script.index("is already installed (Status Ok). Nothing changed.")
        installed_muse = self.script.index("$installedMuse = Select-HighestVersion")
        self.assertLess(self.script.index("Where-Object { [string]$_.Status -eq 'Ok' }", installed_muse), same_version)
        same_block = self.script[same_version:self.script.index("return", same_version)]
        self.assertIn("Write-InstallScope -Version $installedMuse.Version", same_block)
        self.assertNotIn("Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.", same_block)
        self.assertNotIn("Test-InstallRunsAsAdministrator", same_block)
        self.assertLess(same_version, self.script.index("return", same_version))
        self.assertIn("That file was removed. Download it again into this same folder, then run this script again. Files that already match are kept. No package was installed.", self.script)
        self.assertEqual(self.script.count("Invalid checksum line in SHA256SUMS-windows.txt"), 2)
        receive = self.script[self.script.index("function Receive-ReleasePackages"):self.script.index("Verifying package checksums")]
        verify = self.script[self.script.index("Verifying package checksums"):self.script.index("if ($VerifyOnly)")]
        checksum_pattern = "^([0-9a-fA-F]{64})" + r"\s{2}(\S+)$"
        loose_pattern = "^([0-9a-fA-F]{64})" + r"\s{2}(.+)$"
        self.assertIn(checksum_pattern, receive)
        self.assertIn(checksum_pattern, verify)
        self.assertLess(
            receive.index("Invalid checksum line in SHA256SUMS-windows.txt"),
            receive.index("so that runtime is not downloaded"),
        )
        self.assertIn("so this checksum list cannot be used", receive)
        self.assertIn("Nothing else is downloaded and nothing is installed", receive)
        self.assertIn("so this checksum list cannot be used", verify)
        self.assertIn("Do not add -Online unless you meant to download a new copy.", verify)
        self.assertNotIn(loose_pattern, self.script)
        self.assertNotIn("Downloading release metadata...", self.script)
        self.assertIn("$packageDirExisted = Test-Path -LiteralPath $packageDir", self.script)

    def test_shorter_runtime_version_is_not_treated_as_newer(self):
        helper = self.script[self.script.index("function ConvertTo-DottedVersion"):self.script.index("function Get-ReleaseDownloadBase")]
        self.assertIn("$parts += '0'", helper)
        self.assertLess(helper.index("while ($parts.Count -lt 4)"), helper.index("return [version]"))
        compare = self.script[
            self.script.index("$dependencyVersion = ConvertTo-DottedVersion -Text $parts[1]"):
            self.script.index("if ($needsInstall)")
        ]
        self.assertIn("$installedVersion -ge $dependencyVersion", compare)
        self.assertNotIn("[version]$installed.Version -ge $dependencyVersion", compare)
        self.assertNotIn("[version]$parts[1]", self.script)
        self.assertIn("[string]$_.Status -eq 'Ok'", compare)
        self.assertLess(compare.index("Select-HighestVersion"), compare.index("[string]$_.Status -eq 'Ok'"))
        self.assertNotIn("Sort-Object Version", self.script)

    def test_downloads_use_https_and_a_random_partial(self):
        self.assertIn("function Test-HttpsUrl", self.script)
        self.assertIn("GetRandomFileName", self.script)
        self.assertIn("GetTempPath", self.script)
        self.assertNotIn(".partial", self.script)
        self.assertNotIn("--continue-at", self.script)
        https_at = self.script.index("Test-HttpsUrl -Url $Url")
        download_at = self.script.index("--output $partPath")
        self.assertLess(https_at, download_at)
        self.assertNotIn("browser_download_url", self.script)

    def test_one_folder_lock_stops_the_second_window(self):
        self.assertIn("function Enter-InstallLock", self.script)
        self.assertNotIn("$env:M", self.script)
        self.assertIn("[System.IO.FileShare]::None", self.script)
        self.assertIn("Another install is already using this folder.", self.script)
        self.assertIn("This window did not download or install anything.", self.script)
        self.assertIn("Could not create the install lock for this folder", self.script)
        self.assertIn("This is not another window using the folder.", self.script)
        busy_at = self.script.index("being used by another process")
        busy_message = self.script.index("Another install is already using this folder.", busy_at)
        create_message = self.script.index("Could not create the install lock for this folder", busy_message)
        self.assertLess(busy_message, create_message)
        lock_at = self.script.index("Enter-InstallLock -Folder $packageDir")
        download_at = self.script.index("Receive-ReleasePackages -Repo $Repository")
        install_at = self.script.index("Add-AppxPackage -Path $bundle.FullName")
        self.assertLess(lock_at, download_at)
        self.assertLess(lock_at, install_at)
        self.assertLess(self.script.index("} finally {"), self.script.rindex("Exit-InstallLock"))


    def test_exit_code_31_names_a_manifest_size_that_is_missing(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        install = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        size_at = install.index("does not list a size for $fileName")
        self.assertIn("Stop-Install -Code 31", install[size_at - 180:size_at])
        self.assertEqual(readme.count("31 是下到的字节数和清单不一致。未完成的那一份已经删掉。清单没写这一份的大小时还没有下载，没有未完成的那一份。"), 1)
        self.assertEqual(readme_en.count("31 is a downloaded file whose byte count does not match the release. The unfinished download was removed. When the manifest lists no size for that file, nothing was downloaded, so there is no unfinished download."), 1)
        self.assertNotIn("The unfinished download was removed", install[size_at:size_at + 280])
        self.assertIn("还没有下载，没有未完成的那一份", operations)
        self.assertIn("清单没写大小时还没有下载，没有未完成的那一份", operations)
        self.assertEqual(page.count("31 是字节数和清单不一致，或清单没写这一份的大小"), 0)
        self.assertEqual(page.count("31 is a byte count that does not match, or the manifest lists no size"), 0)
        self.assertEqual(notes.count("31 是字节数和清单不一致，或清单没写这一份的大小"), 1)
        self.assertEqual(notes.count("31 is a byte count that does not match, or the manifest lists no size"), 1)
        self.assertIn("| 31 | 下到的字节数和清单不一致，或清单没写这一份的大小 |", operations)
        self.assertNotIn("31 是下到的字节数和清单不一致；", readme)
        self.assertNotIn("31 是字节数不对；", page)
        self.assertNotIn("31 是字节数不对；", notes)


class ReleaseManifestSchemaTests(unittest.TestCase):
    def valid_manifest_sample(self):
        signature = {
            "status": "Valid",
            "signerSubject": "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US",
            "signerIssuer": "CN=Microsoft Marketplace CA G 028, OU=EOC, O=Microsoft Corporation, L=Redmond, S=Washington, C=US",
            "signerThumbprint": "167F3FF309EC58F63836ECFA5ED10CFEDC28EEEB",
            "signerNotBefore": "2026-12-08T17:08:01.0000000Z",
            "signerNotAfter": "2026-12-11T17:08:01.0000000Z",
            "timeStamperSubject": "CN=Microsoft Time-Stamp Service",
            "trust": "windows-authenticode",
        }
        return {
            "schemaVersion": 1,
            "generatedAt": "2026-12-16T00:00:00Z",
            "releaseTag": "muse-app-6.22.0.0",
            "project": {
                "name": "muse-app-mirror",
                "unofficial": True,
                "disclaimer": "Unofficial mirror. Not affiliated with Meta or Microsoft.",
                "codeLicense": "MIT",
            },
            "product": {
                "name": "Muse",
                "publisher": "Meta",
                "storeProductId": "9PPFK9B2FP5M",
                "packageIdentity": "Facebook.Muse",
                "packageFamilyName": "Facebook.Muse_8xx8rvfyw5nnt",
                "storeUrl": "https://apps.microsoft.com/detail/9PPFK9B2FP5M",
                "officialSite": "https://ai.meta.com/muse/",
            },
            "windows": {
                "version": "6.22.0.0",
                "packageMoniker": "Facebook.Muse_6.22.0.0_neutral_~_8xx8rvfyw5nnt",
                "packageType": "UAP",
                "packageFormat": "MsixBundle",
                "bundle": True,
                "fileName": "Facebook.Muse_6.22.0.0_neutral_~_8xx8rvfyw5nnt.msixbundle",
                "contentLength": 10,
                "sha256": "ab" * 32,
                "architectures": ["x64"],
                "innerPackages": [
                    {"architecture": "x64", "fileName": "Muse.Root_6.22.0.0_x64.msix", "size": 10}
                ],
                "minWindowsVersion": "10.0.19041.0",
                "maxVersionTested": "10.0.26100.0",
                "declaredDependencies": [
                    {
                        "name": "Microsoft.WindowsAppRuntime.2",
                        "minVersion": "2.5.1.0",
                        "publisher": "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US",
                        "type": "package",
                        "optional": False,
                    }
                ],
                "source": {
                    "type": "microsoft-store",
                    "productId": "9PPFK9B2FP5M",
                    "packageIdentity": "Facebook.Muse",
                    "wuCategoryId": "category",
                    "updateId": "update",
                    "revisionNumber": "1",
                },
                "verification": {
                    "authenticodeStatus": "Pkcs7Verified",
                    "publisherMatchesManifest": True,
                    "signature": dict(signature),
                },
                "dependencies": [
                    {
                        "packageMoniker": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe",
                        "name": "Microsoft.WindowsAppRuntime.2",
                        "version": "2.7.2.0",
                        "architecture": "x64",
                        "publisher": "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US",
                        "fileName": "runtime.appx",
                        "contentLength": 10,
                        "sha256": "cd" * 32,
                        "signature": dict(signature),
                    }
                ],
            },
            "storeCatalog": None,
        }

    def test_sample_manifest_matches_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema is not installed")
        schema = json.loads((ROOT / "schemas" / "release-manifest.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(self.valid_manifest_sample(), schema)
        mirror_windows.validate_release_manifest(self.valid_manifest_sample())

    def test_store_url_follows_product_id(self):
        self.assertEqual(
            mirror_windows.store_url_for("9PPFK9B2FP5M"),
            "https://apps.microsoft.com/detail/9PPFK9B2FP5M",
        )
        self.assertEqual(
            mirror_windows.store_url_for("9NBLGGH4R32N"),
            "https://apps.microsoft.com/detail/9NBLGGH4R32N",
        )
        with self.assertRaises(ValueError):
            mirror_windows.store_url_for("bad/id")

    def test_validate_release_manifest_rejects_duplicate_file_names(self):
        sample = self.valid_manifest_sample()
        dependency = dict(sample["windows"]["dependencies"][0])
        dependency["fileName"] = sample["windows"]["fileName"].upper()
        sample["windows"]["dependencies"].append(dependency)
        with self.assertRaisesRegex(RuntimeError, "repeats a file name"):
            mirror_windows.validate_release_manifest(sample)

    def test_schema_rejects_a_dependency_name_that_is_not_a_string(self):
        """A dependency name is required text. A number used to pass the schema.

        The manifest lists that name beside the file. A checker that only loaded
        the schema accepted ``1`` where the written manifest always uses text.
        """
        import jsonschema

        sample = self.valid_manifest_sample()
        sample["windows"]["dependencies"][0]["name"] = 1
        schema = json.loads((ROOT / "schemas" / "release-manifest.schema.json").read_text(encoding="utf-8"))
        with self.assertRaises(jsonschema.ValidationError) as caught:
            jsonschema.Draft202012Validator(schema).validate(sample)
        self.assertIn("dependencies", str(caught.exception.absolute_path))

    def test_validate_release_manifest_rejects_bad_sha256(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["sha256"] = "not-a-sha256"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation", str(caught.exception))

    def test_validate_release_manifest_rejects_incomplete_dependency(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["dependencies"] = [{"packageMoniker": "runtime"}]
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation", str(caught.exception))

    def test_validate_release_manifest_rejects_a_dependency_signature_that_did_not_pass(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["dependencies"][0]["signature"]["status"] = "NotSigned"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation", str(caught.exception))
        self.assertIn("dependencies/0/signature/status", str(caught.exception))

    def test_validate_release_manifest_rejects_unknown_schema_version(self):
        sample = self.valid_manifest_sample()
        sample["schemaVersion"] = 2
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation", str(caught.exception))

    def test_validate_release_manifest_rejects_uppercase_sha256(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["sha256"] = "AB" * 32
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation", str(caught.exception))

    def test_validate_release_manifest_rejects_a_store_url_that_is_not_https(self):
        sample = self.valid_manifest_sample()
        sample["product"]["storeUrl"] = "not a uri"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at product/storeUrl", str(caught.exception))

    def test_validate_release_manifest_rejects_a_missing_package_moniker(self):
        sample = self.valid_manifest_sample()
        del sample["windows"]["packageMoniker"]
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at windows", str(caught.exception))
        self.assertIn("packageMoniker", str(caught.exception))

    def test_validate_release_manifest_rejects_a_string_content_length(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["contentLength"] = "10"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at windows/contentLength", str(caught.exception))

    def test_validate_release_manifest_rejects_a_string_inner_package_size(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["innerPackages"][0]["size"] = "10"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at windows/innerPackages/0/size", str(caught.exception))

    def test_validate_release_manifest_rejects_a_missing_source_product(self):
        sample = self.valid_manifest_sample()
        del sample["windows"]["source"]["productId"]
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at windows/source", str(caught.exception))
        self.assertIn("productId", str(caught.exception))

    def test_validate_release_manifest_rejects_a_list(self):
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest([])
        self.assertIn("schema validation at <root>", str(caught.exception))

    def test_validate_release_manifest_rejects_a_missing_minimum_windows_version(self):
        sample = self.valid_manifest_sample()
        del sample["windows"]["minWindowsVersion"]
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at windows", str(caught.exception))
        self.assertIn("minWindowsVersion", str(caught.exception))

    def test_validate_release_manifest_rejects_a_minimum_windows_version_without_a_build(self):
        sample = self.valid_manifest_sample()
        sample["windows"]["minWindowsVersion"] = "10"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at windows/minWindowsVersion", str(caught.exception))

    def test_validate_release_manifest_accepts_an_empty_max_version_tested(self):
        """Appx TargetDeviceFamily may omit MaxVersionTested.

        inspect_bundle writes that omission as an empty string, and the
        publisher still emits maxVersionTested. A minimum length of 1 used
        to reject that manifest.
        """
        sample = self.valid_manifest_sample()
        sample["windows"]["maxVersionTested"] = ""
        mirror_windows.validate_release_manifest(sample)

    def test_validate_release_manifest_rejects_a_field_the_publisher_does_not_write(self):
        """A key outside the published manifest used to pass as additionalProperties.

        The official muse-app-7.19.0.0 manifest is the shape this schema keeps.
        One extra root field is not that manifest, so validation stops.
        """
        sample = self.valid_manifest_sample()
        mirror_windows.validate_release_manifest(sample)
        sample["leaked"] = "not a published field"
        with self.assertRaises(RuntimeError) as caught:
            mirror_windows.validate_release_manifest(sample)
        self.assertIn("schema validation at <root>", str(caught.exception))
        self.assertIn("leaked", str(caught.exception))



class ReleaseAssetPlanTests(unittest.TestCase):
    def names(self, filename):
        return f"uploading-00000001-{filename}"

    def test_new_release_uploads_final_names_without_deleting(self):
        actions = mirror_windows.release_asset_actions(
            ["Install-Muse.ps1", "SHA256SUMS-windows.txt"],
            set(),
            self.names,
        )
        self.assertEqual([item["action"] for item in actions], ["upload", "upload"])
        self.assertEqual([item["upload_name"] for item in actions], ["Install-Muse.ps1", "SHA256SUMS-windows.txt"])

    def test_replacement_keeps_old_assets_until_all_uploads_are_planned(self):
        actions = mirror_windows.release_asset_actions(
            ["Install-Muse.ps1", "SHA256SUMS-windows.txt"],
            {"Install-Muse.ps1", "old.bin", "uploading-deadbeef-SHA256SUMS-windows.txt"},
            self.names,
        )
        kinds = [item["action"] for item in actions]
        self.assertEqual(kinds, ["upload", "upload", "delete", "rename", "delete"])
        self.assertTrue(actions[-1]["name"].startswith("uploading-"))
        uploads = [item for item in actions if item["action"] == "upload"]
        self.assertEqual(uploads[0]["upload_name"], "uploading-00000001-Install-Muse.ps1")
        self.assertEqual(uploads[1]["upload_name"], "SHA256SUMS-windows.txt")
        first_real_delete = next(index for index, item in enumerate(actions) if item["action"] == "delete" and item["name"] == "Install-Muse.ps1")
        last_upload = max(index for index, item in enumerate(actions) if item["action"] == "upload")
        self.assertLess(last_upload, first_real_delete)
        self.assertNotIn("old.bin", [item["name"] for item in actions if item["action"] == "delete"])

    def test_replacement_retries_when_temporary_name_is_taken(self):
        calls = {"count": 0}

        def names(filename):
            calls["count"] += 1
            if calls["count"] == 1:
                return "uploading-taken-Install-Muse.ps1"
            return f"uploading-free-{calls['count']}-{filename}"

        actions = mirror_windows.release_asset_actions(
            ["Install-Muse.ps1"],
            {"Install-Muse.ps1", "uploading-taken-Install-Muse.ps1"},
            names,
        )
        uploads = [item for item in actions if item["action"] == "upload"]
        self.assertEqual(uploads[0]["upload_name"], "uploading-free-2-Install-Muse.ps1")
        self.assertEqual(
            [item["from"] for item in actions if item["action"] == "rename"],
            ["uploading-free-2-Install-Muse.ps1"],
        )
        deleted = [item["name"] for item in actions if item["action"] == "delete"]
        self.assertIn("uploading-taken-Install-Muse.ps1", deleted)
        self.assertEqual(deleted.count("Install-Muse.ps1"), 1)
        taken_delete = next(index for index, item in enumerate(actions) if item["name"] == "uploading-taken-Install-Muse.ps1")
        rename_at = next(index for index, item in enumerate(actions) if item["action"] == "rename")
        self.assertLess(rename_at, taken_delete)

    def test_interrupted_upload_keeps_the_previous_starter_until_rename(self):
        """A rerun must not delete the only complete starter before the next upload."""
        existing = {
            "Install-Muse.ps1",
            "SHA256SUMS-windows.txt",
            "uploading-deadbeef-Install-Muse.ps1",
        }
        desired = ["Install-Muse.ps1", "SHA256SUMS-windows.txt"]
        actions = mirror_windows.release_asset_actions(
            desired,
            existing,
            lambda filename: f"uploading-new-{filename}",
        )
        kinds = [item["action"] for item in actions]
        self.assertEqual(kinds[:2], ["upload", "upload"])
        self.assertNotIn("delete", kinds[:2])
        starter_delete = next(
            index for index, item in enumerate(actions)
            if item["action"] == "delete" and item["name"] == "uploading-deadbeef-Install-Muse.ps1"
        )
        last_rename = max(index for index, item in enumerate(actions) if item["action"] == "rename")
        self.assertLess(last_rename, starter_delete)
        self.assertEqual(kinds[-1], "delete")
        current = {
            "Install-Muse.ps1": b"old-script",
            "SHA256SUMS-windows.txt": b"old-sums",
            "uploading-deadbeef-Install-Muse.ps1": b"complete-starter",
        }
        incoming = {
            "Install-Muse.ps1": b"new-script",
            "SHA256SUMS-windows.txt": b"new-sums",
        }
        first_upload = next(index for index, item in enumerate(actions) if item["action"] == "upload")
        stopped = mirror_windows.apply_release_replacement(actions, current, incoming, fail_at=first_upload)
        self.assertEqual(stopped, current)
        finished = mirror_windows.apply_release_replacement(actions, current, incoming)
        self.assertEqual(finished["Install-Muse.ps1"], b"new-script")
        self.assertEqual(finished["SHA256SUMS-windows.txt"], b"new-sums")
        self.assertNotIn("uploading-deadbeef-Install-Muse.ps1", finished)
        self.assertNotIn("uploading-new-Install-Muse.ps1", finished)
        first_final_delete = next(
            index for index, item in enumerate(actions)
            if item["action"] == "delete" and not item["name"].startswith("uploading-")
        )
        stopped_later = mirror_windows.apply_release_replacement(
            actions, current, incoming, fail_at=first_final_delete
        )
        self.assertEqual(stopped_later["Install-Muse.ps1"], b"old-script")
        self.assertEqual(stopped_later["SHA256SUMS-windows.txt"], b"old-sums")
        self.assertEqual(stopped_later["uploading-deadbeef-Install-Muse.ps1"], b"complete-starter")
        self.assertIn("uploading-new-Install-Muse.ps1", stopped_later)

    def test_one_file_starter_survives_another_files_rename(self):
        existing = {
            "Install-Muse.ps1",
            "SHA256SUMS-windows.txt",
            "uploading-deadbeef-SHA256SUMS-windows.txt",
        }
        actions = mirror_windows.release_asset_actions(
            ["Install-Muse.ps1", "SHA256SUMS-windows.txt"],
            existing,
            lambda filename: f"uploading-new-{filename}",
        )
        last_rename = max(index for index, item in enumerate(actions) if item["action"] == "rename")
        sums_delete = next(index for index, item in enumerate(actions) if item["action"] == "delete" and item["name"] == "uploading-deadbeef-SHA256SUMS-windows.txt")
        self.assertLess(last_rename, sums_delete)
        current = {
            "Install-Muse.ps1": b"old-script",
            "SHA256SUMS-windows.txt": b"old-sums",
            "uploading-deadbeef-SHA256SUMS-windows.txt": b"sums-starter",
        }
        incoming = {
            "Install-Muse.ps1": b"new-script",
            "SHA256SUMS-windows.txt": b"new-sums",
        }
        stopped = mirror_windows.apply_release_replacement(actions, current, incoming, fail_at=sums_delete)
        self.assertEqual(stopped["uploading-deadbeef-SHA256SUMS-windows.txt"], b"sums-starter")
        self.assertEqual(stopped["SHA256SUMS-windows.txt"], b"new-sums")
        self.assertEqual(stopped["Install-Muse.ps1"], b"new-script")

    def test_unfinished_final_name_is_deleted_before_the_next_upload(self):
        """A starter at the final name blocks that upload until it is gone.

        A finished file under another name stays until its replacement is stored.
        """
        actions = mirror_windows.release_asset_actions(
            ["Install-Muse.ps1", "SHA256SUMS-windows.txt"],
            {"Install-Muse.ps1", "SHA256SUMS-windows.txt"},
            self.names,
            unfinished_names={"Install-Muse.ps1"},
        )
        self.assertEqual(actions[0], {"action": "delete", "name": "Install-Muse.ps1"})
        uploads = [item for item in actions if item["action"] == "upload"]
        self.assertEqual(uploads[0]["upload_name"], "Install-Muse.ps1")
        self.assertEqual(uploads[1]["upload_name"], "uploading-00000001-SHA256SUMS-windows.txt")
        starter_delete = actions.index({"action": "delete", "name": "Install-Muse.ps1"})
        script_upload = next(index for index, item in enumerate(actions) if item.get("upload_name") == "Install-Muse.ps1")
        sums_upload = next(index for index, item in enumerate(actions) if item.get("upload_name") == "uploading-00000001-SHA256SUMS-windows.txt")
        finished_delete = next(
            index for index, item in enumerate(actions)
            if item == {"action": "delete", "name": "SHA256SUMS-windows.txt"}
        )
        self.assertLess(starter_delete, script_upload)
        self.assertLess(sums_upload, finished_delete)

    def test_replacement_stops_when_every_temporary_name_is_taken(self):
        with self.assertRaises(RuntimeError):
            mirror_windows.release_asset_actions(
                ["Install-Muse.ps1"],
                {"Install-Muse.ps1"},
                lambda filename: "Install-Muse.ps1",
            )

    def test_rejected_temporary_name_does_not_occupy_another_final_name(self):
        """A colliding candidate must not publish one file under another's name.

        Treating the rejected name as occupied makes the other file upload to
        a second temporary name. Until the rename, that final name serves the
        half-written replacement.
        """
        calls = {"count": 0}

        def names(filename):
            calls["count"] += 1
            if calls["count"] == 1:
                return "SHA256SUMS-windows.txt"
            return f"uploading-free-{calls['count']}-{filename}"

        actions = mirror_windows.release_asset_actions(
            ["Install-Muse.ps1", "SHA256SUMS-windows.txt"],
            {"Install-Muse.ps1"},
            names,
        )
        uploads = [item for item in actions if item["action"] == "upload"]
        self.assertEqual(uploads[0]["upload_name"], "uploading-free-2-Install-Muse.ps1")
        self.assertEqual(uploads[1]["upload_name"], "SHA256SUMS-windows.txt")
        current = {"Install-Muse.ps1": b"old-script"}
        incoming = {
            "Install-Muse.ps1": b"new-script",
            "SHA256SUMS-windows.txt": b"new-sums",
        }
        first_delete = next(
            index for index, item in enumerate(actions)
            if item["action"] == "delete" and item["name"] == "Install-Muse.ps1"
        )
        stopped = mirror_windows.apply_release_replacement(
            actions, current, incoming, fail_at=first_delete
        )
        self.assertEqual(stopped["Install-Muse.ps1"], b"old-script")
        self.assertEqual(stopped["SHA256SUMS-windows.txt"], b"new-sums")
        self.assertNotEqual(stopped.get("SHA256SUMS-windows.txt"), b"new-script")




def comment_page(body, count=1, created_at="2026-12-23T14:28:51Z"):
    """One gh api --jq comment page, plus the newline gh adds."""
    if body == "":
        payload = {"count": 0, "created_at": "", "body": ""}
    else:
        payload = {"count": count, "created_at": created_at, "body": body}
    return json.dumps(payload, ensure_ascii=False) + "\n\n", 0


class WorkflowReportTests(unittest.TestCase):
    def gh(self, responses):
        calls = []

        def fake(args):
            calls.append(args)
            stdout, code = responses.pop(0)
            return subprocess.CompletedProcess(["gh", *args], code, stdout, "")

        return calls, fake

    def test_failure_records_run_and_step_then_creates(self):
        calls, fake = self.gh(
            [
                ('[{"name":"Mirror Windows package","steps":["Probe latest Muse package"]}]\n', 0),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/7\n", 0),
            ]
        )
        steps = report_workflow.failed_step_names("example/repo", "99", fake)
        self.assertEqual(steps, ["Mirror Windows package / Probe latest Muse package"])
        body = report_workflow.failure_body(
            "https://github.com/example/repo/actions/runs/99",
            steps,
            "Mirror",
            "schedule",
            "refs/heads/main",
            "abc",
        )
        self.assertIn("actions/runs/99", body)
        self.assertIn("Probe latest Muse package", body)
        created = report_workflow.report_failure(
            "example/repo",
            "https://github.com/example/repo/actions/runs/99",
            body,
            fake,
        )
        self.assertTrue(created.startswith("created:"))
        self.assertEqual(calls[-1][0:2], ["issue", "create"])
        self.assertIn("Mirror workflow failed", calls[-1])
        self.assertIn(body, calls[-1])

    def test_failure_comments_when_issue_exists(self):
        calls, fake = self.gh(
            [
                ('[{"number":4,"title":"Mirror workflow failed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.report_failure("example/repo", "https://example/run", "again\n", fake)
        self.assertEqual(result, "commented:4")
        self.assertEqual(calls[2][0:3], ["issue", "comment", "4"])
        self.assertNotIn("create", [item for call in calls for item in call])

    def test_success_closes_open_issue(self):
        calls, fake = self.gh(
            [
                ('[{"number":4,"title":"Mirror workflow failed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.close_failure("example/repo", "https://example/run", fake)
        self.assertEqual(result, "closed:4")
        self.assertEqual(calls[2][0:2], ["issue", "close"])
        self.assertIn("completed", calls[2])

    def test_success_without_issue_does_nothing(self):
        calls, fake = self.gh([("[]\n", 0)])
        self.assertEqual(report_workflow.close_failure("example/repo", "https://example/run", fake), "none")
        self.assertEqual(len(calls), 1)

    def test_step_failure_comments_on_open_issue(self):
        calls, fake = self.gh(
            [
                ('[{"number":4,"title":"Mirror workflow failed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.report_step_failure("example/repo", "https://example/run", "step broke\n", fake)
        self.assertEqual(result, "commented:4")
        self.assertEqual(calls[2][0:3], ["issue", "comment", "4"])

    def test_step_failure_reopens_closed_issue(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ('[{"number":9,"title":"Mirror workflow failed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.report_step_failure("example/repo", "https://example/run", "step broke\n", fake)
        self.assertEqual(result, "reopened:9")
        self.assertEqual(calls[1][0:4], ["issue", "list", "--repo", "example/repo"])
        self.assertIn("closed", calls[1])
        self.assertEqual(calls[2][0:3], ["issue", "reopen", "9"])
        self.assertEqual(calls[3][0:3], ["issue", "comment", "9"])
        self.assertIn("step broke\n", calls[3])

    def test_step_failure_creates_when_no_issue_exists(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/11\n", 0),
            ]
        )
        result = report_workflow.report_step_failure("example/repo", "https://example/run", "step broke\n", fake)
        self.assertEqual(result, "created:https://github.com/example/repo/issues/11")
        self.assertEqual(calls[-1][0:2], ["issue", "create"])
        self.assertIn("step broke\n", calls[-1])

    def test_failed_step_lookup_uses_explicit_get(self):
        calls, fake = self.gh([("[]\n", 0)])
        self.assertEqual(report_workflow.failed_step_names("example/repo", "99", fake), [])
        self.assertEqual(calls[0][0:3], ["api", "--method", "GET"])
        self.assertIn("repos/example/repo/actions/runs/99/jobs", calls[0])

    def test_failed_step_lookup_does_not_hide_a_failed_query(self):
        """A jobs query that fails is not an unavailable step name.

        ``step-failure`` runs because the report step already failed. Treating
        HTTP 502 as an empty step list lets that command exit 0 and file the
        placeholder. The original report failure then looks recorded. A
        successful query with no jobs text is still that placeholder.
        """
        calls, fake = self.gh([("HTTP 502\n", 1)])
        with self.assertRaises(RuntimeError):
            report_workflow.failed_step_names("example/repo", "99", fake)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("issue", calls[0])
        calls, fake = self.gh([("", 0)])
        self.assertEqual(report_workflow.failed_step_names("example/repo", "99", fake), [])

        calls, fake = self.gh(
            [
                ("HTTP 502\n", 1),
                ("[]\n", 0),
                ("[]\n", 0),
                ("https://example/issues/9\n", 0),
            ]
        )
        with self.assertRaises(RuntimeError):
            report_workflow.main(
                [
                    "step-failure",
                    "--repo",
                    "example/repo",
                    "--run-id",
                    "99",
                    "--run-url",
                    "https://example/runs/99",
                ],
                fake,
            )
        self.assertEqual(calls, [calls[0]])
        self.assertNotIn("create", [item for call in calls for item in call])

    def test_operations_names_how_a_maintainer_sees_a_failure(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        for phrase in (
            "维护者怎么知道这次失败",
            "Participating",
            "连续失败留在同一条 open issue 上",
            "step-failure",
            "重开最近一条已关闭的 **Mirror workflow failed**",
            "被取消的运行不会开这条 issue",
            "定时档没触发也没有失败结论",
            "**Deploy Download Page** 失败不会开 **Mirror workflow failed**",
        ):
            self.assertIn(phrase, text)
        self.assertIn("python scripts/report_workflow.py step-failure", workflow)
        self.assertEqual(workflow.count("steps.report_failure.conclusion == 'failure'"), 1)
        self.assertEqual(workflow.count("steps.close_failure.conclusion == 'failure'"), 1)
        self.assertIn("Mirror workflow failed", readme)
        self.assertIn("Mirror workflow failed", readme_en)
        self.assertIn("docs/operations.md", readme)
        self.assertIn("docs/operations.md", readme_en)
        self.assertIn("Mirror schedule was absent", text)
        self.assertIn("超过 12 小时", text)
        self.assertIn("Mirror schedule was absent", (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8"))
        self.assertIn("超过 12 小时", readme)
        self.assertIn("more than 12 hours older", readme_en)
        self.assertIn('cron: "17 * * * *"', workflow)
        self.assertIn('cron: "47 * * * *"', workflow)
        self.assertIn("手动运行和合并到 `main` 的 `push` 运行都不比较", (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8"))
        self.assertIn("手动运行和 `push` 运行都不开关这条 issue", readme)
        self.assertIn("A manual run and a `push` run neither open nor close that issue.", readme_en)

    def test_schedule_absence_comments_when_the_gap_is_over_ninety_minutes(self):
        calls, fake = self.gh(
            [
                (
                    '[{"databaseId":1,"createdAt":"2026-12-20T12:37:37Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/1"}]\n',
                    0,
                ),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/9\n", 0),
            ]
        )
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/2",
            "2",
            "2026-12-21T00:37:38Z",
            "schedule",
            fake,
        )
        self.assertTrue(result.startswith("created:"))
        self.assertEqual(calls[-1][0:2], ["issue", "create"])
        self.assertIn("Mirror schedule was absent", calls[-1])
        self.assertIn("Threshold: 12 hours", calls[-1][-1])
        self.assertIn("https://example/runs/1", calls[-1][-1])

    def test_cancelled_schedule_does_not_reset_the_absence_gap(self):
        """A cancelled slot did not probe, so it cannot close the absence issue.

        The newest other schedule run used to win even when its conclusion
        was cancelled. That short gap returned ok and the success path closed
        Mirror schedule was absent. The earlier success is the previous probe.
        A full page of cancelled runs still pages back to that success.
        """
        cancelled = [
            {
                "databaseId": 30 + index,
                "createdAt": "2026-12-21T12:00:00Z",
                "event": "schedule",
                "status": "completed",
                "conclusion": "cancelled",
                "url": "https://example/runs/%s" % (30 + index),
            }
            for index in range(20)
        ]
        success = {
            "databaseId": 1,
            "createdAt": "2026-12-20T12:00:00Z",
            "event": "schedule",
            "status": "completed",
            "conclusion": "success",
            "url": "https://example/runs/1",
        }
        calls = []

        def gh(args):
            calls.append(list(args))
            if args[:2] == ["issue", "list"]:
                return subprocess.CompletedProcess(args, 0, "[]\n", "")
            if "--created" not in args:
                return subprocess.CompletedProcess(args, 0, json.dumps(cancelled) + "\n", "")
            created = args[args.index("--created") + 1]
            if created == "<=2026-12-21T11:59:59Z":
                return subprocess.CompletedProcess(args, 0, json.dumps([success]) + "\n", "")
            return subprocess.CompletedProcess(args, 0, "[]\n", "")

        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/9",
            "9",
            "2026-12-21T12:30:00Z",
            "schedule",
            gh,
        )
        self.assertTrue(result.startswith("created:"), result)
        self.assertIn("https://example/runs/1", calls[-1][-1])
        self.assertNotIn("https://example/runs/30", calls[-1][-1])
        self.assertIn("<=2026-12-21T11:59:59Z", calls[1])

        failed = {
            "databaseId": 8,
            "createdAt": "2026-12-21T12:00:00Z",
            "event": "schedule",
            "status": "completed",
            "conclusion": "failure",
            "url": "https://example/runs/8",
        }
        calls, fake = self.gh(
            [
                (json.dumps([failed, success]) + "\n", 0),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/11\n", 0),
            ]
        )
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/9",
            "9",
            "2026-12-21T23:00:00Z",
            "schedule",
            fake,
        )
        self.assertTrue(result.startswith("created:"), result)
        self.assertIn("https://example/runs/1", calls[-1][-1])
        self.assertNotIn("https://example/runs/8", calls[-1][-1])

    def test_operations_records_a_cancelled_schedule_is_not_a_probe(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M625（2026-12-30，缺席间隔不再把取消或失败的定时档当成上一次探测）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("cancelled", section)
        self.assertIn("免责声明原文没有改", section)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("cancelled 或 failed 的那一档没有探测商店", readme)
        self.assertIn("a cancelled or failed slot did not probe the store", readme_en)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("结论为 success 的 schedule", architecture)

    def test_schedule_absence_stays_quiet_inside_ninety_minutes_and_closes(self):
        calls, fake = self.gh(
            [
                (
                    '[{"databaseId":8,"createdAt":"2026-12-20T22:47:10Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/8"}]\n',
                    0,
                ),
                ('[{"number":9,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/9",
            "9",
            "2026-12-20T23:56:36Z",
            "schedule",
            fake,
        )
        self.assertEqual(result, "ok")
        closed = report_workflow.close_schedule_absence("example/repo", "https://example/runs/9", fake)
        self.assertEqual(closed, "closed:9")
        self.assertEqual(calls[-1][0:2], ["issue", "close"])
        self.assertNotIn("create", [item for call in calls for item in call])

    def test_manual_success_does_not_judge_schedule_absence(self):
        calls, fake = self.gh([])
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/3",
            "3",
            "2026-12-20T23:56:36Z",
            "workflow_dispatch",
            fake,
        )
        self.assertEqual(result, "skipped:not-schedule")
        self.assertEqual(calls, [])

    def test_push_success_does_not_judge_schedule_absence(self):
        calls, fake = self.gh([("[]\n", 0)])
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/4",
            "4",
            "2026-12-21T04:08:17Z",
            "push",
            fake,
        )
        self.assertEqual(result, "skipped:not-schedule")
        self.assertEqual(calls, [])
        calls, fake = self.gh([("[]\n", 0), ("[]\n", 0)])
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-id",
                "4",
                "--run-url",
                "https://example/runs/4",
                "--event",
                "push",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][0:2], ["issue", "list"])
        self.assertIn("example/repo", calls[0])
        self.assertNotIn("Mirror schedule was absent", " ".join(" ".join(call) for call in calls))

    def test_schedule_absence_pages_past_twenty_unrelated_runs(self):
        filler = [
            {
                "databaseId": 1000 + index,
                "createdAt": f"2026-12-21T{index:02d}:00:00Z",
                "event": "schedule",
                "status": "completed",
                "conclusion": "success",
                "url": f"https://example/runs/{1000 + index}",
            }
            for index in range(20)
        ]
        # Every filler row is the current run id, so the first full page has no
        # other schedule. The previous success is only on the next page.
        for row in filler:
            row["databaseId"] = 2
        previous = {
            "databaseId": 1,
            "createdAt": "2026-12-20T12:37:37Z",
            "event": "schedule",
            "status": "completed",
            "conclusion": "success",
            "url": "https://example/runs/1",
        }
        calls, fake = self.gh(
            [
                (json.dumps(filler) + "\n", 0),
                (json.dumps([previous]) + "\n", 0),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/21\n", 0),
            ]
        )
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/2",
            "2",
            "2026-12-21T00:37:38Z",
            "schedule",
            fake,
        )
        self.assertTrue(result.startswith("created:"))
        self.assertEqual(calls[0].count("--limit"), 1)
        self.assertIn("20", calls[0])
        self.assertNotIn("--created", calls[0])
        self.assertIn("--created", calls[1])
        self.assertIn("<=2026-12-20T23:59:59Z", calls[1])
        self.assertNotIn("<=2026-12-21T00:00:00Z", calls[1])
        self.assertIn("https://example/runs/1", calls[-1][-1])

    def test_same_second_page_moves_before_that_second(self):
        """A full page sharing one second must not be queried again.

        GitHub records createdAt to the second. Asking for `<=` that second
        returns the same twenty rows, and the earlier schedule run is never
        read. The absence check then reports no previous run. The next page
        has to start one second earlier, where that run is visible, and the
        open issue is the absence issue rather than a skipped comparison.
        """
        filler = [
            {
                "databaseId": 2,
                "createdAt": "2026-12-21T10:00:00Z",
                "event": "schedule",
                "status": "completed",
                "conclusion": "success",
                "url": "https://example/runs/2",
            }
            for _index in range(20)
        ]
        previous = {
            "databaseId": 1,
            "createdAt": "2026-12-21T09:59:59Z",
            "event": "schedule",
            "status": "completed",
            "conclusion": "success",
            "url": "https://example/runs/1",
        }

        def gh(args):
            calls.append(list(args))
            created = None
            if "--created" in args:
                created = args[args.index("--created") + 1]
            if args[:2] == ["issue", "list"]:
                return subprocess.CompletedProcess(args, 0, "[]\n", "")
            if created is None:
                return subprocess.CompletedProcess(args, 0, json.dumps(filler) + "\n", "")
            if created == "<=2026-12-21T09:59:59Z":
                return subprocess.CompletedProcess(args, 0, json.dumps([previous]) + "\n", "")
            if created == "<=2026-12-21T10:00:00Z":
                return subprocess.CompletedProcess(args, 0, json.dumps(filler) + "\n", "")
            return subprocess.CompletedProcess(args, 0, "[]\n", "")

        calls = []
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/2",
            "2",
            "2026-12-21T22:00:00Z",
            "schedule",
            gh,
        )
        self.assertTrue(result.startswith("created:"), result)
        self.assertEqual([call[:2] for call in calls], [
            ["run", "list"],
            ["run", "list"],
            ["issue", "list"],
            ["issue", "create"],
        ])
        self.assertNotIn("--created", calls[0])
        self.assertIn("<=2026-12-21T09:59:59Z", calls[1])
        self.assertNotIn("<=2026-12-21T10:00:00Z", " ".join(calls[1]))
        self.assertEqual(calls[3][:4], ["issue", "create", "--repo", "example/repo"])
        self.assertIn("https://example/runs/1", calls[3][-1])
        self.assertNotIn("skipped:no-previous", result)

    def test_schedule_page_over_one_mebibyte_is_not_a_missing_run(self):
        """A schedule page past 1 MiB is not an empty page.

        Padding an empty JSON array past the cap used to parse as no previous
        run, so the absence check skipped. The oversized page stops instead.
        """
        page = "[]" + (" " * (1024 * 1024))
        self.assertGreater(len(page.encode("utf-8")), 1024 * 1024)
        calls, fake = self.gh([(page, 0)])
        with self.assertRaises(RuntimeError) as raised:
            report_workflow.previous_scheduled_run("example/repo", "2", fake)
        self.assertIn("more than 1048576 bytes", str(raised.exception))
        self.assertEqual(calls[0][:2], ["run", "list"])
        self.assertEqual(len(calls), 1)

    def test_operations_records_the_schedule_page_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M566（2026-12-29，缺席查询超过 1 MiB 不再当成没有上一档）", 1)[1]
        self.assertIn("2026-12-28T16:22:17Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_probe_time_page_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M567（2026-12-29，探测时间页超过 1 MiB 不再当成最近一次成功探测）", 1)[1]
        self.assertIn("2026-12-28T16:39:56Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_pr_template_warns_against_closing_keywords(self):
        names = (
            ".github/PULL_REQUEST_TEMPLATE.md",
            "CONTRIBUTING.md",
            "docs/operations.md",
        )
        keywords = (
            "close",
            "closes",
            "closed",
            "fix",
            "fixes",
            "fixed",
            "resolve",
            "resolves",
            "resolved",
        )
        for name in names:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("完成关键词", text)
            for word in keywords:
                self.assertIn(word, text)
            self.assertIn("编号 273", text)
        self.assertIn("previous_scheduled_run", (ROOT / "docs" / "operations.md").read_text(encoding="utf-8"))
        self.assertIn("--limit 20", (ROOT / "docs" / "operations.md").read_text(encoding="utf-8"))

    def test_success_reports_absence_only_for_schedule(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
                (
                    '[{"databaseId":1,"createdAt":"2026-12-20T12:37:37Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/1"},{"databaseId":2,"createdAt":"2026-12-20T23:56:36Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/2"}]\n',
                    0,
                ),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/12\n", 0),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-id",
                "2",
                "--run-url",
                "https://example/runs/2",
                "--event",
                "schedule",
                "--created-at",
                "2026-12-21T00:37:38Z",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        joined = [" ".join(call) for call in calls]
        self.assertIn("Mirror workflow failed", joined[0])
        self.assertTrue(any("Mirror schedule was absent" in item for item in joined))
        self.assertNotIn("issue close", " ".join(joined))

    def test_runtime_change_opens_one_issue_and_does_not_republish(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
                ("https://github.com/example/repo/issues/14\n", 0),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-url",
                "https://example/runs/4",
                "--event",
                "push",
                "--runtime-changes",
                "Microsoft.WindowsAppRuntime.2/x64 2.7.2.0 -> 2.8.0.0",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertEqual(calls[-1][0:2], ["issue", "create"])
        self.assertIn("Mirror runtime version changed", calls[-1])
        self.assertIn("does not republish", calls[-1][-1])
        self.assertIn("2.7.2.0 -> 2.8.0.0", calls[-1][-1])
        joined = [" ".join(call) for call in calls]
        self.assertFalse(any("Mirror schedule was absent" in item for item in joined))

    def test_unchanged_runtime_prints_none(self):
        calls, fake = self.gh([("[]\n", 0), ("[]\n", 0)])
        code = report_workflow.main(
            ["success", "--repo", "example/repo", "--run-url", "https://example/runs/5", "--event", "push"],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][0:2], ["issue", "list"])
        self.assertIn('in:title "Mirror workflow failed"', calls[0])
        self.assertIn('in:title "Mirror runtime version changed"', calls[1])
        self.assertEqual(len(calls), 2)

    def test_repeat_runtime_change_comments_and_does_not_open_another(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ('[{"number":14,"title":"Mirror runtime version changed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-url",
                "https://example/runs/6",
                "--event",
                "push",
                "--runtime-changes",
                "Microsoft.WindowsAppRuntime.2/x64 2.7.2.0 -> 2.8.0.0",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertEqual(calls[1][0:2], ["issue", "list"])
        self.assertEqual(calls[3][0:3], ["issue", "comment", "14"])
        self.assertIn("2.7.2.0 -> 2.8.0.0", calls[3][-1])
        joined = " ".join(" ".join(call) for call in calls)
        self.assertNotIn("issue create", joined)
        self.assertNotIn("issue close", joined)
        self.assertNotIn("Mirror schedule was absent", joined)

    def test_matching_runtime_closes_only_the_runtime_issue(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ('[{"number":14,"title":"Mirror runtime version changed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-url",
                "https://example/runs/7",
                "--event",
                "push",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][0:4], ["issue", "list", "--repo", "example/repo"])
        self.assertIn('in:title "Mirror workflow failed"', calls[0])
        self.assertIn('in:title "Mirror runtime version changed"', calls[1])
        closed = [call for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed[0][0:3], ["issue", "close", "14"])
        self.assertIn("matches the published release again", closed[0][-1])
        self.assertNotIn("Mirror schedule was absent", " ".join(" ".join(call) for call in calls))

    def test_success_closes_every_open_copy_and_ignores_other_titles(self):
        calls, fake = self.gh(
            [
                (
                    '[{"number":11,"title":"Mirror workflow failed"},'
                    '{"number":4,"title":"Mirror workflow failed"},'
                    '{"number":14,"title":"Mirror runtime version changed"},'
                    '{"number":273,"title":"Mirror schedule was absent"}]\n',
                    0,
                ),
                comment_page(""),
                comment_page(""),
                comment_page(""),
                comment_page(""),
                (
                    '[{"number":14,"title":"Mirror runtime version changed"},'
                    '{"number":15,"title":"Mirror runtime version changed"}]\n',
                    0,
                ),
                comment_page(""),
                comment_page(""),
                comment_page(""),
                comment_page(""),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-url",
                "https://example/runs/30",
                "--event",
                "push",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        closed = [call[2] for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed, ["11", "4", "14", "15"])
        joined = " ".join(" ".join(call) for call in calls)
        self.assertNotIn("issue close 273", joined)
        self.assertNotIn("issue comment 273", joined)
        self.assertNotIn("issue comment 14", joined)
        self.assertEqual(joined.count("issue create"), 0)


    def test_repeat_alert_with_the_same_body_does_not_comment_again(self):
        """The same failure, absence, or runtime text stays on the open issue.

        A later run used to add that comment again. A different body still
        comments. Closing an on-time absence issue does not use this check.
        """
        same = "again\n"
        calls, fake = self.gh(
            [
                ('[{"number":11,"title":"Mirror workflow failed"}]\n', 0),
                comment_page(same),
            ]
        )
        result = report_workflow.report_failure("example/repo", "https://example/runs/40", same, fake)
        self.assertEqual(result, "commented:unchanged:11")
        self.assertEqual(calls[1][0:3], ["api", "--method", "GET"])
        self.assertIn("repos/example/repo/issues/11/comments?per_page=100&page=1", calls[1])

    def test_comment_past_the_first_hundred_uses_the_newest_page(self):
        """A full comment page is not the newest comment.

        The stand-in is the one JSON object ``gh api --jq`` prints, plus the
        newline gh adds. A full page is followed. The same body on the next
        page is not posted again, including when that JSON writes the
        characters as ``\\uXXXX`` or writes each UTF-8 byte as Latin-1.
        A different body is posted. A failed lookup does not comment.
        """
        same = 'quote " and \\ and 中文\n- Threshold: 6 hours\n'

        def printed(body, count, created_at="2026-12-23T14:28:51Z"):
            payload = {"count": count, "created_at": created_at, "body": body}
            return json.dumps(payload, ensure_ascii=True) + "\n\n", 0

        calls, fake = self.gh(
            [
                printed("oldest of the first hundred\n", report_workflow.COMMENT_PAGE, "2026-12-23T00:00:00Z"),
                printed(same, 1),
            ]
        )
        result = report_workflow.comment_unless_same(
            "example/repo", "365", same, fake, "commented"
        )
        self.assertEqual(result, "commented:unchanged:365")
        self.assertIn("comments?per_page=100&page=1", " ".join(calls[0]))
        self.assertIn("comments?per_page=100&page=2", " ".join(calls[1]))
        self.assertNotIn("comment", [call[1] for call in calls])

        calls, fake = self.gh(
            [
                printed("oldest of the first hundred\n", report_workflow.COMMENT_PAGE, "2026-12-23T00:00:00Z"),
                printed("different\n", 1),
                comment_page(""),
            ]
        )
        result = report_workflow.comment_unless_same(
            "example/repo", "365", same, fake, "commented"
        )
        self.assertEqual(result, "commented:365")
        self.assertEqual(calls[-1][:3], ["issue", "comment", "365"])
        self.assertEqual(calls[-1][-1], same)

        mojibake = same.encode("utf-8").decode("latin-1")
        calls, fake = self.gh([printed(mojibake, 1)])
        result = report_workflow.comment_unless_same(
            "example/repo", "365", same, fake, "commented"
        )
        self.assertEqual(result, "commented:unchanged:365")
        self.assertNotIn("comment", [call[1] for call in calls])

        calls, fake = self.gh([("not-json\n", 0)])
        with self.assertRaises(RuntimeError) as raised:
            report_workflow.latest_issue_comment("example/repo", "11", fake)
        self.assertIn("gh issue comments returned no page count", str(raised.exception))

        calls, fake = self.gh([("", 1)])
        with self.assertRaises(RuntimeError) as raised:
            report_workflow.latest_issue_comment("example/repo", "11", fake)
        self.assertIn("gh issue comments failed", str(raised.exception))
        self.assertEqual(len(calls), 1)


    def test_gh_jq_trailing_newline_does_not_repost_the_same_alert(self):
        """``gh api --jq`` adds one newline. ``@json`` keeps the body equal.

        The stand-in is the compact JSON line plus that extra newline. The
        same body is not posted again. One different character still comments.
        """
        body = "The previous scheduled mirror run is older than the absence threshold.\n"
        calls, fake = self.gh([comment_page(body)])
        result = report_workflow.comment_unless_same(
            "example/repo", "365", body, fake, "commented"
        )
        self.assertEqual(result, "commented:unchanged:365")
        self.assertEqual(calls[0][0:3], ["api", "--method", "GET"])
        self.assertNotIn("comment", [call[1] for call in calls])

        calls, fake = self.gh(
            [
                comment_page(body[:-1] + "X\n"),
                comment_page(""),
            ]
        )
        result = report_workflow.comment_unless_same(
            "example/repo", "365", body, fake, "commented"
        )
        self.assertEqual(result, "commented:365")
        self.assertEqual(calls[-1][:3], ["issue", "comment", "365"])

        jq = shutil.which("jq")
        if jq is None:
            self.skipTest("jq is not on PATH")
        payload = json.dumps([{"created_at": "2026-12-23T14:28:51Z", "body": body}])
        expression = (
            '[.[] | {created_at, body}] | sort_by(.created_at) | '
            '{count: length, created_at: (.[length - 1].created_at // ""), '
            'body: (.[length - 1].body // "")} | @json'
        )
        completed = subprocess.run(
            [jq, "-r", expression],
            input=payload,
            text=True,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        loaded = json.loads(completed.stdout)
        self.assertEqual(loaded["body"], body)
        # gh api --jq prints that one JSON line and then one more newline.
        printed = completed.stdout if completed.stdout.endswith("\n") else completed.stdout + "\n"
        self.assertEqual(json.loads(printed + "\n")["body"], body)

    def test_repeat_failure_comments_on_one_open_issue_only(self):
        calls, fake = self.gh(
            [
                (
                    '[{"number":11,"title":"Mirror workflow failed"},'
                    '{"number":4,"title":"Mirror workflow failed"}]\n',
                    0,
                ),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.report_failure(
            "example/repo",
            "https://example/runs/31",
            "again\n",
            fake,
        )
        self.assertEqual(result, "commented:11")
        self.assertEqual(calls[2][:3], ["issue", "comment", "11"])
        self.assertEqual(sum(1 for call in calls if call[:2] == ["issue", "comment"]), 1)
        self.assertNotIn("create", [item for call in calls for item in call])

    def test_gap_comments_on_the_open_absence_issue_and_does_not_open_another(self):
        calls, fake = self.gh(
            [
                (
                    '[{"databaseId":1,"createdAt":"2026-12-21T06:27:27Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/1"}]\n',
                    0,
                ),
                ('[{"number":273,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.report_schedule_absence(
            "example/repo",
            "https://example/runs/50844478204",
            "50844478204",
            "2026-12-21T18:27:28Z",
            "schedule",
            fake,
        )
        self.assertEqual(result, "commented:273")
        self.assertEqual(calls[-1][:3], ["issue", "comment", "273"])
        self.assertNotIn("create", [item for call in calls for item in call])
        self.assertNotIn("close", [item for call in calls for item in call])

    def test_on_time_schedule_closes_every_absence_copy_and_leaves_other_alerts(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
                (
                    '[{"databaseId":50844478204,"createdAt":"2026-12-21T16:19:23Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/50844478204"}]\n',
                    0,
                ),
                (
                    '[{"number":273,"title":"Mirror schedule was absent"},'
                    '{"number":300,"title":"Mirror schedule was absent"},'
                    '{"number":4,"title":"Mirror workflow failed"}]\n',
                    0,
                ),
                comment_page(""),
                comment_page(""),
                comment_page(""),
                comment_page(""),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-id",
                "50910000000",
                "--run-url",
                "https://example/runs/50910000000",
                "--event",
                "schedule",
                "--created-at",
                "2026-12-21T17:49:23Z",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        closed = [call[2] for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed, ["273", "300"])
        joined = " ".join(" ".join(call) for call in calls)
        self.assertNotIn("issue close 4", joined)
        self.assertNotIn("issue create", joined)
        self.assertIn("within 12 hours again", calls[-1][-1])

    def test_exact_absence_gap_closes_absence_and_one_second_over_only_comments(self):
        """A gap of exactly 12 hours is still on time. One second later only comments.

        The close path used to be easy to flip to a strict less-than. At the
        boundary the open absence issue must close, and the failure issue must
        stay. One second past that boundary comments the absence issue and does
        not close it.
        """
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
                (
                    '[{"databaseId":51053970756,"createdAt":"2026-12-22T12:10:35Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/51053970756"}]\n',
                    0,
                ),
                ('[{"number":331,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-id",
                "51100000000",
                "--run-url",
                "https://example/runs/51100000000",
                "--event",
                "schedule",
                "--created-at",
                "2026-12-23T00:10:35Z",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        closed = [call[2] for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed, ["331"])
        joined = " ".join(" ".join(call) for call in calls)
        self.assertNotIn("issue create", joined)
        self.assertNotIn("older than the absence threshold", joined)
        self.assertIn("within 12 hours again", calls[-1][-1])

        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
                (
                    '[{"databaseId":51053970756,"createdAt":"2026-12-22T12:10:35Z","event":"schedule","status":"completed","conclusion":"success","url":"https://example/runs/51053970756"}]\n',
                    0,
                ),
                ('[{"number":331,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-id",
                "51100000001",
                "--run-url",
                "https://example/runs/51100000001",
                "--event",
                "schedule",
                "--created-at",
                "2026-12-23T00:10:36Z",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertEqual(calls[-1][:3], ["issue", "comment", "331"])
        self.assertIn("older than the absence threshold", calls[-1][-1])
        self.assertIn("2026-12-22T12:10:35Z", calls[-1][-1])
        self.assertIn("2026-12-23T00:10:36Z", calls[-1][-1])
        joined = " ".join(" ".join(call) for call in calls)
        self.assertNotIn("issue close", joined)
        self.assertNotIn("issue create", joined)

    def test_push_success_does_not_close_an_open_absence_issue(self):
        calls, fake = self.gh(
            [
                ("[]\n", 0),
                ("[]\n", 0),
            ]
        )
        code = report_workflow.main(
            [
                "success",
                "--repo",
                "example/repo",
                "--run-url",
                "https://example/runs/push",
                "--event",
                "push",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        joined = " ".join(" ".join(call) for call in calls)
        self.assertNotIn("Mirror schedule was absent", joined)
        self.assertNotIn("issue close", joined)
        self.assertNotIn("issue create", joined)

    def test_closing_words_in_an_issue_body_do_not_select_another_title(self):
        calls, fake = self.gh(
            [
                (
                    '[{"number":4,"title":"Mirror workflow failed"},'
                    '{"number":273,"title":"Notes say close #14 and fix the runtime"}]\n',
                    0,
                ),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.close_failure("example/repo", "https://example/runs/32", fake)
        self.assertEqual(result, "closed:4")
        closed = [call[2] for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed, ["4"])
        self.assertNotIn("273", [call[2] for call in calls if len(call) > 2 and call[1] in {"close", "comment"}])

    def test_runtime_match_closes_every_runtime_copy_only(self):
        calls, fake = self.gh(
            [
                (
                    '[{"number":14,"title":"Mirror runtime version changed"},'
                    '{"number":16,"title":"Mirror runtime version changed"},'
                    '{"number":4,"title":"Mirror workflow failed"},'
                    '{"number":273,"title":"Mirror schedule was absent"}]\n',
                    0,
                ),
                comment_page(""),
                comment_page(""),
                comment_page(""),
                comment_page(""),
            ]
        )
        result = report_workflow.close_runtime_change("example/repo", "https://example/runs/33", fake)
        self.assertEqual(result, "closed:14,16")
        closed = [call[2] for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed, ["14", "16"])

    def test_repeat_close_note_does_not_comment_again(self):
        """A recovered absence or runtime whose note is already newest only closes.

        The close text names this successful run. The same run used to append
        that sentence again while the issue was still open. A different run
        still comments. The failure close is not part of this check.
        """
        absence = (
            "Closed because the latest scheduled runs are within "
            "12 hours again: https://example/runs/1\n"
        )
        calls, fake = self.gh(
            [
                ('[{"number":331,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page(absence),
                comment_page(""),
            ]
        )
        result = report_workflow.close_schedule_absence(
            "example/repo", "https://example/runs/1", fake
        )
        self.assertEqual(result, "closed:331")
        closed = [call for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(len(closed), 1)
        self.assertNotIn("--comment", closed[0])
        self.assertNotIn("comment", [call[1] for call in calls])

        calls, fake = self.gh(
            [
                ('[{"number":331,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page("some other note\n"),
                comment_page(""),
            ]
        )
        result = report_workflow.close_schedule_absence(
            "example/repo", "https://example/runs/1", fake
        )
        self.assertEqual(result, "closed:331")
        closed = [call for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed[0][-1], absence)

        runtime = (
            "Closed because the store runtime matches the published release again: "
            "https://example/runs/1\n"
        )
        calls, fake = self.gh(
            [
                ('[{"number":14,"title":"Mirror runtime version changed"}]\n', 0),
                comment_page(runtime),
                comment_page(""),
            ]
        )
        result = report_workflow.close_runtime_change(
            "example/repo", "https://example/runs/1", fake
        )
        self.assertEqual(result, "closed:14")
        closed = [call for call in calls if call[:2] == ["issue", "close"]]
        self.assertNotIn("--comment", closed[0])

        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = operations.split("## M476（2026-12-27，恢复后的关闭说明不再重复）", 1)[1]
        self.assertIn("2026-12-26T22:28:13Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("只关闭", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("缺席和运行库的关闭说明也带这次成功运行的链接", architecture)

    def test_failure_lookup_does_not_use_the_runtime_title(self):
        calls, fake = self.gh([("[]\n", 0)])
        self.assertIsNone(report_workflow.open_failure_issue("example/repo", fake))
        self.assertIn('in:title "Mirror workflow failed"', calls[0])
        self.assertNotIn("Mirror runtime version changed", " ".join(calls[0]))

    def test_quoted_title_search_does_not_select_a_similar_issue(self):
        """A quote or backslash in the title must stay inside one search phrase.

        GitHub ends a phrase at the next unescaped quote. The search then
        continues as separate words and can return another issue whose title
        only shares those words. Closing walks every exact row, so that other
        issue would be closed and commented.
        """
        title = 'Mirror "workflow" failed\\again'
        payload = (
            '[{"number":8,"title":"Mirror \\"workflow\\" failed\\\\again"},'
            '{"number":91,"title":"Mirror workflow failed again"}]\n'
        )
        calls, fake = self.gh(
            [
                (payload, 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        original = report_workflow.FAILURE_TITLE
        report_workflow.FAILURE_TITLE = title
        try:
            result = report_workflow.close_failure(
                "example/repo", "https://example/runs/55", fake
            )
        finally:
            report_workflow.FAILURE_TITLE = original
        query = calls[0][calls[0].index("--search") + 1]
        self.assertEqual(query, 'in:title "Mirror \\"workflow\\" failed\\\\again"')
        self.assertEqual(result, "closed:8")
        touched = [
            call[2]
            for call in calls
            if len(call) > 2 and call[1] in {"close", "comment"}
        ]
        self.assertEqual(touched, ["8", "8"])
        self.assertNotIn("91", touched)
        self.assertNotIn("Mirror workflow failed again", query)

    def test_close_walks_the_issue_page_after_twenty(self):
        """A full search page is not the whole set of exact titles.

        GitHub search returns at most 20 rows, and ``gh issue list --limit``
        does not fetch the next search page. Raising ``--limit`` still leaves
        a twenty-first open copy with the same title open. The next page asks
        for issue numbers above the highest one already seen. A short page
        is the end. A later page must not repeat a number already closed.
        """
        def page(start):
            return [
                {"number": index, "title": "Mirror workflow failed"}
                for index in range(start, start + 20)
            ]

        calls, fake = self.gh(
            [
                (json.dumps(page(1)) + "\n", 0),
                (json.dumps(page(21)) + "\n", 0),
                (json.dumps([{"number": 41, "title": "Mirror workflow failed"}]) + "\n", 0),
                *([comment_page("")] * 82),
            ]
        )
        result = report_workflow.close_failure(
            "example/repo", "https://example/runs/56", fake
        )
        expected = [str(index) for index in range(1, 42)]
        self.assertEqual(result, "closed:" + ",".join(expected))
        closed = [call[2] for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed, expected)
        searches = [call for call in calls if call[:2] == ["issue", "list"]]
        self.assertEqual(len(searches), 3)
        self.assertTrue(all(call[call.index("--limit") + 1] == "20" for call in searches))
        queries = [call[call.index("--search") + 1] for call in searches]
        self.assertEqual(queries[0], 'in:title "Mirror workflow failed"')
        self.assertIn("number:>20", queries[1])
        self.assertIn("number:>40", queries[2])
        self.assertEqual(queries[1].count("number:>"), 1)

    def test_mirror_workflow_records_runtime_changes_without_releasing(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        self.assertIn("MIRROR_RUNTIME_CHANGES: ${{ steps.probe.outputs.runtime_changes }}", workflow)
        self.assertIn("MIRROR_RUNTIME_CHANGED: ${{ steps.probe.outputs.runtime_changed }}", workflow)
        self.assertIn("A runtime version change is recorded and alerted. It does not republish.", workflow)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("Mirror runtime version changed", architecture)
        self.assertIn("runtimeVersions", architecture)
        self.assertIn("--include-dependencies", architecture)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("Mirror runtime version changed", readme)
        self.assertIn("Mirror runtime version changed", readme_en)
        self.assertIn("不重发同一版", readme)
        self.assertIn("does not republish the same version", readme_en)
        self.assertIn("重复探测只评论", readme)
        self.assertIn("comments on that issue and does not open another", readme_en)
        self.assertIn("运行库回到已发布版本", readme)
        self.assertIn("matches the published release again", readme_en)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        self.assertIn("已经开着就只评论，不另开", operations)
        self.assertIn("带引号的完整标题", operations)
        self.assertIn("带引号的完整标题", architecture)
        self.assertIn("搜索满 20 条就按更大的编号再取一页", architecture)
        self.assertIn("number:>", (ROOT / "scripts" / "report_workflow.py").read_text(encoding="utf-8"))

    def test_issue_bodies_keep_external_text_inside_their_list_items(self):
        """Store and workflow fields cannot forge headings, lists, or HTML.

        A newline, a new list marker, or a raw tag inside a step name, a
        ref, a runtime change, or a previous-run URL used to leave the
        bullet and become another part of the issue. The field stays in
        the one bullet that names it.
        """
        hostile_step = "Probe\n# forged heading\n- forged: done\n<script>alert(1)</script>"
        body = report_workflow.failure_body(
            "https://github.com/example/repo/actions/runs/99",
            ["Mirror Windows package / " + hostile_step],
            "Mirror\n## forged workflow",
            "schedule<img src=x>",
            "refs/heads/main\n- SHA: forged",
            "abc\r\n# forged sha",
        )
        bullets = [line for line in body.splitlines() if line.startswith("- ")]
        self.assertEqual(
            [line.split(":", 1)[0] for line in bullets[:5]] + [bullets[5].split(" / ", 1)[0]],
            ["- Run", "- Workflow", "- Event", "- Ref", "- SHA", "- Mirror Windows package"],
        )
        self.assertEqual(len(bullets), 6)
        joined = "\n".join(bullets)
        self.assertNotIn("<script>", joined)
        self.assertNotIn("forged heading", "\n".join(line for line in body.splitlines() if line.startswith("#")))
        self.assertNotIn("\n- forged:", body)
        self.assertNotIn("\n# ", body)
        ref_line = next(line for line in bullets if line.startswith("- Ref:"))
        self.assertIn("refs/heads/main", ref_line)
        self.assertNotIn("\n", ref_line)

        changes = "Microsoft.WindowsAppRuntime.2/x64\n- Run: https://forged.example\n<b>bold</b>"
        runtime = report_workflow.runtime_change_body(
            "https://example.test/run\n## forged",
            changes,
            "probe.json\n- Runtime changes: forged",
        )
        runtime_bullets = [line for line in runtime.splitlines() if line.startswith("- ")]
        self.assertEqual(len(runtime_bullets), 3)
        self.assertTrue(runtime_bullets[0].startswith("- Run:"))
        self.assertTrue(runtime_bullets[1].startswith("- Probe:"))
        self.assertTrue(runtime_bullets[2].startswith("- Microsoft.WindowsAppRuntime.2/x64"))
        self.assertNotIn("<b>", "\n".join(runtime_bullets))
        self.assertNotIn("\n## ", runtime)

        previous = {
            "url": "https://example.test/previous\n- Threshold: forged",
            "databaseId": "12\n# forged",
            "createdAt": "2026-12-28T00:00:00Z<script>",
        }
        absence = report_workflow.absence_body(
            "https://example.test/this\n- Previous scheduled run: forged",
            previous,
            "2026-12-28T12:00:00Z",
            "12 hours<img>",
        )
        absence_bullets = [line for line in absence.splitlines() if line.startswith("- ")]
        self.assertEqual(
            [line.split(":", 1)[0] for line in absence_bullets],
            [
                "- Threshold",
                "- Previous scheduled run",
                "- Previous run URL",
                "- This run",
                "- This run URL",
            ],
        )
        self.assertNotIn("<script>", "\n".join(absence_bullets))
        self.assertNotIn("<img>", "\n".join(absence_bullets))
        self.assertNotIn("\n- Threshold:", absence.split("- Previous run URL:", 1)[1])


    def test_success_close_notes_keep_the_run_url_on_one_line(self):
        """A success close note cannot turn the run URL into another bullet.

        Failure, runtime, and absence bodies already fold newlines and raw
        tags. The three notes written when a run succeeds still pasted the
        URL raw, so a newline started a new list item or heading.
        """
        hostile = "https://example.test/runs/9\n- Threshold: forged\n# forged\n<script>"
        calls, fake = self.gh(
            [
                ('[{"number":4,"title":"Mirror workflow failed"}]\n', 0),
                comment_page(""),
                comment_page(""),
            ]
        )
        report_workflow.close_failure("example/repo", hostile, fake)
        notes = [call[-1] for call in calls if call[:2] == ["issue", "comment"] or "--comment" in call]
        self.assertEqual(len(notes), 2)
        for note in notes:
            self.assertNotIn("\n# ", note)
            self.assertNotIn("<script>", note)
            self.assertIn("https://example.test/runs/9", note)
            self.assertIn("&lt;script>", note)
            tail = note.split("https://example.test/runs/9", 1)[1].rstrip("\n")
            self.assertNotIn("\n", tail)

        runtime = (
            "Closed because the store runtime matches the published release again: "
            + report_workflow.issue_field(hostile)
            + "\n"
        )
        calls, fake = self.gh(
            [
                ('[{"number":14,"title":"Mirror runtime version changed"}]\n', 0),
                comment_page("older\n"),
                comment_page(""),
            ]
        )
        report_workflow.close_runtime_change("example/repo", hostile, fake)
        closed = [call for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed[0][-1], runtime)
        self.assertNotIn("\n- ", runtime)
        self.assertNotIn("<script>", runtime)
        self.assertIn("&lt;script>", runtime)

        absence = (
            "Closed because the latest scheduled runs are within "
            "12 hours again: " + report_workflow.issue_field(hostile) + "\n"
        )
        calls, fake = self.gh(
            [
                ('[{"number":331,"title":"Mirror schedule was absent"}]\n', 0),
                comment_page("older\n"),
                comment_page(""),
            ]
        )
        report_workflow.close_schedule_absence("example/repo", hostile, fake)
        closed = [call for call in calls if call[:2] == ["issue", "close"]]
        self.assertEqual(closed[0][-1], absence)
        self.assertNotIn("\n# ", absence)


class JobSummaryTests(unittest.TestCase):
    def test_probe_text_is_not_pasted_into_a_powershell_script(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Write job summary\n", 1)[1]
        self.assertIn("python scripts/write_job_summary.py", step)
        self.assertNotIn('@"', step)
        script_part = step.split("run:", 1)[1]
        self.assertNotIn("${{", script_part)
        env_part = step.split("env:", 1)[1].split("run:", 1)[0]
        for name in (
            "MIRROR_SHOULD_RELEASE: ${{ steps.probe.outputs.should_release }}",
            "MIRROR_VERSION: ${{ steps.probe.outputs.version }}",
            "MIRROR_RELEASE_TAG: ${{ steps.probe.outputs.release_tag }}",
            "MIRROR_PACKAGE: ${{ steps.probe.outputs.package_moniker }}",
            "MIRROR_SKIP_REASON: ${{ steps.probe.outputs.skip_reason }}",
            "MIRROR_RUNTIME_CHANGED: ${{ steps.probe.outputs.runtime_changed }}",
            "MIRROR_SUMMARY_RUNTIME_CHANGES: ${{ steps.probe.outputs.runtime_changes }}",
        ):
            self.assertIn(name, env_part)
        self.assertIn("MIRROR_RUNTIME_CHANGES: ${{ steps.probe.outputs.runtime_changes }}", workflow)

    def test_summary_keeps_probe_text_and_does_not_run_it(self):
        import write_job_summary

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            marker = root / "must-not-run.txt"
            payload = "ok$(Set-Content -LiteralPath '%s' -Value pwned)" % marker
            values = {
                "should_release": "false",
                "version": "7.16.0.0",
                "release_tag": "muse-app-7.16.0.0",
                "package": payload,
                "skip_reason": "release muse-app-7.16.0.0 already exists",
                "runtime_changed": "false",
                "runtime_changes": "kept\nas one line",
            }
            summary_path = root / "summary.md"
            summary_path.write_text("already\n", encoding="utf-8")
            rendered = write_job_summary.write_job_summary(values, summary_path)
            stored = summary_path.read_text(encoding="utf-8")
            self.assertTrue(stored.startswith("already\n"))
            self.assertTrue(stored.endswith(rendered))
            self.assertIn("- package: " + payload, rendered)
            self.assertIn("- should_release: false", rendered)
            self.assertIn("- version: 7.16.0.0", rendered)
            self.assertIn("- release_tag: muse-app-7.16.0.0", rendered)
            self.assertIn("- skip_reason: release muse-app-7.16.0.0 already exists", rendered)
            self.assertIn("- runtime_changed: false", rendered)
            self.assertIn("- runtime_changes: kept as one line", rendered)
            self.assertNotIn("kept\n", rendered)
            self.assertFalse(marker.exists())

            hostile = {
                "should_release": "false",
                "version": "7.19.0.0",
                "release_tag": "muse-app-7.19.0.0",
                "package": "ok | forged | cell",
                "skip_reason": "safe reason\n- version: 9.9.9.9\n| extra | column |",
                "runtime_changed": "false",
                "runtime_changes": "left | right",
            }
            hostile_rendered = write_job_summary.render_job_summary(hostile)
            rows = [line for line in hostile_rendered.splitlines() if line.startswith("- ")]
            self.assertEqual(len(rows), 7)
            self.assertNotIn("\n- version:", hostile_rendered.split("- skip_reason:", 1)[1])
            self.assertTrue(all("|" not in row.split(": ", 1)[-1].replace("\\|", "") for row in rows))
            skip = next(row for row in rows if row.startswith("- skip_reason:"))
            self.assertIn("safe reason", skip)
            self.assertNotIn("\n", skip)

            # The same package text inside the old double-quoted here-string runs.
            pwsh = shutil.which("pwsh")
            if pwsh is None:
                self.skipTest("pwsh is not on PATH")
            injected = root / "injected.txt"
            old_summary = root / "old-summary.md"
            script = root / "old.ps1"
            old_payload = "ok$(Set-Content -LiteralPath '%s' -Value pwned)" % injected
            script.write_text(
                '@"\n### Muse App Mirror\n- package: '
                + old_payload
                + '\n"@ | Set-Content -LiteralPath \''
                + str(old_summary)
                + "'\n",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(script)],
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(injected.read_text(encoding="utf-8").strip(), "pwned")
            self.assertFalse(marker.exists())

    def test_summary_step_still_runs_when_the_mirror_job_failed(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Write job summary\n", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn("if: always()", step)
        self.assertLess(step.index("if: always()"), step.index("run:"))


class DiscoverabilityTests(unittest.TestCase):
    def test_readme_openings_name_the_windows_package(self):
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertEqual(readme_zh.count("红字 `-ReleaseTag` 后面不是发布名称"), 1)
        self.assertEqual(readme_en.count("Red text says `-ReleaseTag` is not a release name"), 1)
        self.assertEqual(readme_zh.count("红字 `-ReleaseTag` 并写 `was not found`"), 1)
        self.assertEqual(readme_en.count("Red text says `-ReleaseTag` and `was not found`"), 1)
        opening_zh = readme_zh.split("[English](README.en.md)", 1)[0]
        opening_en = readme_en.split("<a href=\"https://happiness-j.github.io/muse-app-mirror/\"><picture>", 1)[0]
        self.assertTrue(readme_zh.startswith("# muse-app-mirror\n"))
        self.assertTrue(readme_en.startswith("# muse-app-mirror\n"))
        self.assertIn("Muse Windows 下载", opening_zh)
        self.assertIn("Muse Windows 安装", opening_zh)
        self.assertIn("安装", opening_zh)
        self.assertIn(".msixbundle", opening_zh)
        self.assertIn("非官方", opening_zh)
        self.assertIn("一条 Windows PowerShell 命令", opening_zh)
        self.assertLess(opening_zh.index("一条 Windows PowerShell 命令"), 180)
        self.assertIn("最新版在 [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)", opening_zh)
        self.assertIn("手机、Mac 和 Linux 装不了这一份", opening_zh)
        self.assertIn("platform-Windows%20only-2ea44f", readme_zh)
        self.assertNotIn("macOS%20planned", readme_zh)
        self.assertIn("Muse for Windows download", opening_en)
        self.assertIn("install", opening_en)
        self.assertIn(".msixbundle", opening_en)
        self.assertIn("unofficial", opening_en)
        self.assertIn("One Windows PowerShell command", opening_en)
        self.assertLess(opening_en.index("One Windows PowerShell command"), 320)
        self.assertIn("The latest version is the [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)", opening_en)
        self.assertIn("A phone, Mac, or Linux machine cannot install it.", opening_en)
        self.assertIn("when the Microsoft Store will not open", opening_en)
        self.assertIn("installed without the Microsoft Store", opening_en)
        self.assertIn("This is not the Microsoft Store entry.", opening_en)
        self.assertIn("platform-Windows%20only-2ea44f", readme_en)
        self.assertNotIn("macOS%20planned", readme_en)

    def test_readme_opening_command_wraps_on_a_phone_width(self):
        command = (
            "&amp; ([scriptblock]::Create((irm https://github.com/<wbr>Happiness-J/<wbr>"
            "muse-app-mirror/<wbr>releases/<wbr>latest/<wbr>download/<wbr>"
            "Install-Muse.ps1))) -Online"
        )
        one_line = (
            "& ([scriptblock]::Create((irm https://github.com/"
            "Happiness-J/muse-app-mirror/releases/latest/download/"
            "Install-Muse.ps1))) -Online"
        )
        for name in ("README.md", "README.en.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            opening, later = text.split("## ", 1)
            self.assertEqual(opening.count(command), 1)
            self.assertNotIn("<pre>", opening)
            self.assertNotIn("```powershell", opening)
            self.assertIn(one_line, later)
            self.assertEqual(later.count(one_line), 1)
            self.assertNotIn("<br", opening)
            self.assertNotIn("<wbr>", later)

    def test_readme_says_mac_and_linux_cannot_install_this_windows_package(self):
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        quote_zh = readme_zh.split("> 现在只有 Windows。", 1)[1].split("面向不习惯", 1)[0]
        quote_en = readme_en.split("> Windows only for now.", 1)[1].split("This is for people", 1)[0]
        self.assertIn("都还没接入，也不承诺哪一天接入", quote_zh)
        self.assertNotIn("规划接入", quote_zh)
        self.assertIn("Mac 和 Linux 装不了这一份", quote_zh)
        self.assertIn("不要下载 `.msixbundle` 再硬装", quote_zh)
        self.assertIn("以 Meta 官方为准", quote_zh)
        self.assertIn("这里不写那些入口的链接", quote_zh)
        self.assertIn("not integrated, and no date is promised", quote_en)
        self.assertNotIn("macOS is planned", quote_en)
        self.assertIn("A Mac or a Linux machine cannot install it.", quote_en)
        self.assertIn("Do not download the `.msixbundle` and try to force it on.", quote_en)
        self.assertIn("up to Meta's own pages", quote_en)
        self.assertIn("does not add links for those", quote_en)

    def test_readme_banner_links_to_the_download_page_and_stays_compact(self):
        pairs = (
            (ROOT / "README.md", "mirror-banner-narrow.svg", "mirror-banner.svg"),
            (ROOT / "README.en.md", "mirror-banner-narrow.en.svg", "mirror-banner.en.svg"),
        )
        for path, narrow_name, wide_name in pairs:
            text = path.read_text(encoding="utf-8")
            opening = text.split("\n## ", 1)[0]
            start = opening.index("<picture>")
            picture = opening[start:opening.index("</picture>", start)]
            self.assertEqual(opening.count("<picture>"), 1)
            self.assertIn('media="(max-width: 640px)"', picture)
            self.assertIn(f'srcset="./assets/{narrow_name}"', picture)
            self.assertLess(picture.index("<source"), picture.index("<img"))
            self.assertIn(f'src="./assets/{wide_name}"', picture)
            self.assertIn('width="720"', picture)
            self.assertNotIn('width="100%"', picture)
            self.assertIn(
                '<a href="https://happiness-j.github.io/muse-app-mirror/"><picture>',
                opening,
            )
            self.assertIn("Open the download page.", picture)
            narrow = (ROOT / "assets" / narrow_name).read_text(encoding="utf-8")
            wide = (ROOT / "assets" / wide_name).read_text(encoding="utf-8")
            self.assertIn('viewBox="0 0 720 500"', narrow)
            self.assertIn('viewBox="0 0 1200 380"', wide)

    def test_readme_first_screen_puts_the_download_before_the_badge_note(self):
        download_zh = "**下载：** [打开下载页](https://happiness-j.github.io/muse-app-mirror/) · [最新 Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)"
        download_en = "**Download:** [download page](https://happiness-j.github.io/muse-app-mirror/) · [latest Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)"
        short_platform = "https://img.shields.io/badge/platform-Windows%20only-2ea44f"
        long_platform = "phone%2C%20Mac%2C%20Linux%20cannot%20install"
        for path, download, note, platform_link in (
            (ROOT / "README.md", download_zh, "mirror 徽章是绿", "](#平台支持状态)"),
            (ROOT / "README.en.md", download_en, "A green mirror badge only means", "](#platform-status)"),
        ):
            text = path.read_text(encoding="utf-8")
            opening = text.split("\n## ", 1)[0]
            platform = "[![Platform](" + short_platform + ")" + platform_link
            self.assertEqual(text.count(download), 1)
            self.assertEqual(text.count(platform), 1)
            self.assertLess(opening.index("Install-Muse.ps1))) -Online"), opening.index("<picture>"))
            self.assertLess(opening.index("<picture>"), opening.index(download))
            self.assertLess(opening.index(download), opening.index(note))
            self.assertLess(opening.index(platform), opening.index(download))
            if path.name == "README.md":
                self.assertIn("把最近一次成功探测的时间写在页脚，不写在版本行上", opening)
            else:
                self.assertIn("puts the last successful probe time in the footer, not on the version line", opening)
                self.assertNotIn("puts the last successful probe time on the version line", opening)
            self.assertLess(opening.index("> [!IMPORTANT]"), opening.index("<picture>"))
            self.assertNotIn(long_platform, text)
            self.assertNotIn("![Platform](" + short_platform + ")\n", text)
            self.assertNotIn('<p align="center">', opening)
            self.assertIn('width="720"', opening)
            self.assertNotIn('width="100%"', opening)
            if path.name == "README.md":
                kept = "**不修改、不捆绑、不破解、不绕过**账号、地区、授权或企业策略。如果 Microsoft Store 可直接使用，请优先选择 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。"
                self.assertEqual(text.count(kept), 2)
                self.assertLess(opening.index("**非官方项目**"), opening.index("<picture>"))
            else:
                kept = "**without modifying, bundling, cracking, or bypassing** accounts, regions, licensing, or enterprise policy. If the Microsoft Store works for you, use the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M) instead."
                self.assertEqual(opening.count(kept), 1)
                self.assertLess(opening.index("**Unofficial project.**"), opening.index("<picture>"))

    def test_banner_probe_cadence_matches_the_schedule(self):
        banners = {
            "mirror-banner.svg": "名义每小时，定时可能迟到",
            "mirror-banner-narrow.svg": "名义每小时，定时可能迟到",
            "mirror-banner.en.svg": "Nominal hourly; a run can arrive late",
            "mirror-banner-narrow.en.svg": "Nominal hourly; a run can arrive late",
        }
        for name, chip in banners.items():
            text = (ROOT / "assets" / name).read_text(encoding="utf-8")
            self.assertEqual(text.count(chip), 1)
            self.assertIn(
                "The probe is nominal hourly. A scheduled run can arrive late.",
                text,
            )
            self.assertNotIn("每 3 小时自动探测新版", text)
            self.assertNotIn("Probed every 3 hours", text)
            self.assertNotIn("probed every 3 hours", text)
            self.assertNotIn("every 3 hours", text)
        alt = (
            "probed on a nominal hourly schedule. "
            "A scheduled run can arrive late."
        )
        for name in ("README.md", "README.en.md"):
            readme = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(alt, readme)
            self.assertNotIn("checked every 3 hours", readme)
            self.assertNotIn("3-hour schedule", readme)

    def test_visual_assets_match_the_plain_page_and_skip_a_fixed_version(self):
        disclaimer = (ROOT / "DISCLAIMER.md").read_text(encoding="utf-8")
        self.assertIn(
            "本仓库是一个**非官方、非商业的开源镜像项目**，与 Meta Platforms, Inc.、Microsoft Corporation 及其关联公司没有任何隶属、合作或背书关系。",
            disclaimer,
        )
        sizes = {
            "mirror-banner.svg": (1200, 380),
            "mirror-banner.en.svg": (1200, 380),
            "mirror-banner-narrow.svg": (720, 500),
            "mirror-banner-narrow.en.svg": (720, 500),
        }
        for name, (width, height) in sizes.items():
            text = (ROOT / "assets" / name).read_text(encoding="utf-8")
            self.assertTrue((ROOT / "assets" / name).is_file())
            self.assertIn(f'viewBox="0 0 {width} {height}"', text)
            self.assertIn("#f7f8f6", text)
            self.assertIn("#17211c", text)
            self.assertIn("#0f6e56", text)
            self.assertNotIn("7.16.0.0", text)
            self.assertNotIn("7.17.0.0", text)
            self.assertNotIn("href=", text)
            self.assertNotIn("url(", text)
            self.assertNotIn("xlink", text)
        chinese = (ROOT / "assets" / "mirror-banner.svg").read_text(encoding="utf-8")
        english = (ROOT / "assets" / "mirror-banner.en.svg").read_text(encoding="utf-8")
        self.assertIn("不用微软商店，装 Muse", chinese)
        self.assertIn("Install Muse without the Store", english)
        self.assertIn("Windows", chinese)
        self.assertIn("Windows", english)
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        share = {
            ROOT / "web" / "og.png": (1200, 630),
            ROOT / "assets" / "social-preview.png": (1280, 640),
        }
        for path, size in share.items():
            self.assertTrue(path.is_file())
            with Image.open(path) as opened:
                self.assertEqual(opened.size, size)
                self.assertEqual(opened.format, "PNG")
                self.assertEqual(opened.mode, "RGB")
                self.assertLess(path.stat().st_size, 200_000)

    def test_share_image_names_the_hourly_probe(self):
        image = ROOT / "web" / "og.png"
        self.assertTrue(image.is_file())
        try:
            from PIL import Image, ImageOps
        except ImportError:
            self.skipTest("Pillow is not installed")
        import shutil
        import subprocess

        tesseract = shutil.which("tesseract")
        if not tesseract:
            self.skipTest("tesseract is not installed")
        with Image.open(image) as opened:
            self.assertEqual(opened.size, (1200, 630))
            self.assertEqual(opened.format, "PNG")
            chip = opened.crop((60, 380, 620, 470))
            method = opened.crop((600, 380, 1140, 470))
        chip = ImageOps.grayscale(chip.resize((chip.width * 3, chip.height * 3)))
        chip = ImageOps.autocontrast(chip)
        with tempfile.NamedTemporaryFile(suffix=".png") as handle:
            chip.save(handle.name)
            completed = subprocess.run(
                [tesseract, handle.name, "stdout", "-l", "chi_sim+eng", "--psm", "7"],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("名义每小时，定时可能迟到", completed.stdout)
        self.assertNotIn("每 3 小时", completed.stdout)
        method = ImageOps.grayscale(method.resize((method.width * 3, method.height * 3)))
        method = ImageOps.autocontrast(method)
        with tempfile.NamedTemporaryFile(suffix=".png") as handle:
            method.save(handle.name)
            method_text = subprocess.run(
                [tesseract, handle.name, "stdout", "-l", "chi_sim", "--psm", "7"],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(method_text.returncode, 0, method_text.stderr)
        self.assertIn("一条WindowsPowerShell命令", method_text.stdout.replace(" ", ""))
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('property="og:image" content="https://happiness-j.github.io/muse-app-mirror/og.png"', page)
        self.assertIn('property="og:image:width" content="1200"', page)
        self.assertIn('property="og:image:height" content="630"', page)
        self.assertIn("非官方镜像。", page)

    def test_social_preview_is_1280x640_and_docs_name_the_upload(self):
        image = ROOT / "assets" / "social-preview.png"
        self.assertTrue(image.is_file())
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        with Image.open(image) as opened:
            self.assertEqual(opened.size, (1280, 640))
            self.assertEqual(opened.format, "PNG")
            self.assertEqual(opened.mode, "RGB")
        docs = (ROOT / "docs" / "distribution-channels.md").read_text(encoding="utf-8")
        upload = docs.split("## 仓库社交预览图", 1)[1].split("Dependabot", 1)[0]
        self.assertIn("`assets/social-preview.png`", upload)
        self.assertIn("https://github.com/Happiness-J/muse-app-mirror/settings", upload)
        self.assertIn("Social preview", upload)
        self.assertIn("Upload an image", upload)
        self.assertIn("`1280×640`", upload)
        self.assertIn("不要改用 `web/og.png`", upload)
        self.assertIn("General", upload)
        self.assertIn("本轮没有登录网页，也没有代为上传", upload)
        self.assertIn("Install-Muse.ps1 -Online", upload)
        ops = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        m234 = ops.split("## M234", 1)[1]
        self.assertIn("50733380481", m234)
        self.assertIn("038101c", m234)
        self.assertIn("event=push", m234)

        m235 = ops.split("## M235", 1)[1]
        self.assertIn("2026-12-21T05:26:32Z", m235)
        self.assertIn("ScriptVersion: 2026-12-19", m235)
        self.assertIn("05:47:00Z", m235)
        self.assertIn("50734916155", m235)
        self.assertIn("50737053707", m235)
        self.assertIn("50737664687", m235)
        self.assertIn("event=push", m235)

        m236 = ops.split("## M236", 1)[1]
        self.assertIn("2026-12-21T05:53:59Z", m236)
        self.assertIn("05:47:00Z", m236)
        self.assertIn("50738167117", m236)
        self.assertIn("mirror: passing", m236)
        self.assertIn("有新包才发布", m236)
        self.assertIn("event=push", m236)

        m237 = ops.split("## M237", 1)[1]
        self.assertIn("2026-12-21T06:23:52Z", m237)
        self.assertIn("05:47:00Z", m237)
        self.assertIn("50738167117", m237)
        self.assertIn("超过 6 小时", m237)
        self.assertIn("event=push", m237)
        self.assertIn("91ab181", m237)
        self.assertIn("50743110248", m237)
        self.assertIn("50743050102", m237)
        self.assertIn("#273", m237)
        self.assertIn("50743869601", m237)
        self.assertIn("c087605", m237)
        self.assertIn("重新打开", m237)
        m240 = ops.split("## M240", 1)[1]
        self.assertIn("2026-12-21T07:20:32Z", m240)
        self.assertIn("50743050102", m240)
        self.assertIn("50744503640", m240)
        self.assertIn("event=push", m240)
        self.assertIn("编号 273", m240)
        self.assertIn("6:30:51", m240)

    def test_future_release_title_names_windows_and_stays_unofficial(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        title = 'Muse for Windows $env:VERSION (unofficial mirror)'
        self.assertEqual(workflow.count(f'--title "{title}"'), 2)
        self.assertNotIn("Muse App Mirror $env:VERSION", workflow)


class ContributorEntryTests(unittest.TestCase):
    def test_contributing_and_templates_state_the_boundaries(self):
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        bug = (ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").read_text(encoding="utf-8")
        feature = (ROOT / ".github" / "ISSUE_TEMPLATE" / "feature_request.yml").read_text(encoding="utf-8")
        pull = (ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s tests -v", contributing)
        self.assertIn("scripts/prove-arm64-checksums.ps1", contributing)
        self.assertIn(
            "foreach ($script in @('scripts/install-windows.ps1', 'scripts/prove-arm64-checksums.ps1'))",
            contributing,
        )
        self.assertIn("不要提交会改写、重打包或绕过", contributing)
        self.assertIn("这些内容不能进入 Git、Issue、PR 或文档", contributing)
        self.assertIn("桌面约 1440 宽至少一张", contributing)
        self.assertIn("手机约 390 宽至少一张", contributing)
        self.assertIn("浅色和深色各看一次", contributing)
        self.assertIn("不要粘贴令牌、密钥、cookie、密码、账户", bug)
        self.assertIn("不要在这里要求破解、修改官方包、重打包，或绕过地区、账户、授权限制", bug)
        self.assertIn("本机路径", bug)
        self.assertIn("id: exit_code", bug)
        self.assertIn("id: architecture", bug)
        self.assertIn("商店打不开", bug)
        config = (ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml").read_text(encoding="utf-8")
        self.assertIn("blank_issues_enabled: false", config)
        self.assertIn("https://muse.ai/support", config)
        self.assertIn("登录、账户、订阅", config)
        self.assertIn("版本、Windows 版本、架构、退出码、报错原文", contributing)
        self.assertIn("不要贴令牌、路径或密码", contributing)
        self.assertIn("不要建议修改官方包、重打包或绕过", feature)
        self.assertIn("python3 -m unittest discover -s tests -v", pull)
        self.assertIn("没有改写、重打包或绕过官方安装包", pull)
        self.assertIn("没有改已发布的 Release 资产", pull)
        self.assertIn("桌面约 1440 宽", pull)
        self.assertIn("手机约 390 宽", pull)
        self.assertIn("浅色和深色都看过", pull)
        self.assertIn("没有账户、密码、地址、令牌、cookie", pull)

    def test_chinese_readme_separates_the_second_window_from_opening_start(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = readme.split("## 下载与安装", 1)[1].split("## 校验安装包", 1)[0]
        self.assertIn(
            "同一个文件夹第二扇会写 `Another install is already using this folder.`。打开开始菜单，搜索 `Muse`。",
            install,
        )
        self.assertNotIn(
            "`Another install is already using this folder.` 打开开始菜单",
            install,
        )
        self.assertNotIn(
            "`Another install is already using this folder.`打开开始菜单",
            install,
        )

    def test_english_readme_does_not_say_an_open_muse_skipped_the_download(self):
        readme = (ROOT / "README.en.md").read_text(encoding="utf-8")
        install = readme.split("## Download and install", 1)[1].split("## Verifying the packages", 1)[0]
        self.assertIn(
            "If Muse is open while the runtime or the main package is being installed, the script stops.",
            install,
        )
        self.assertIn("The copy already on this PC was left unchanged.", install)
        self.assertNotIn(
            "Nothing was downloaded and nothing was installed until the checks pass.",
            install,
        )

    def test_english_readme_reaches_the_rules_in_english(self):
        readme = (ROOT / "README.en.md").read_text(encoding="utf-8")
        english = (ROOT / "CONTRIBUTING.en.md").read_text(encoding="utf-8")
        chinese = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        section = readme.split("## Contributing", 1)[1].split("## ", 1)[0]
        self.assertIn("[CONTRIBUTING.en.md](CONTRIBUTING.en.md)", section)
        self.assertNotIn("CONTRIBUTING.md", section)
        self.assertIn("[中文](CONTRIBUTING.md)", english)
        self.assertIn("[English](CONTRIBUTING.en.md)", chinese)
        self.assertIn("python3 -m unittest discover -s tests -v", english)
        self.assertIn("scripts/prove-arm64-checksums.ps1", english)
        self.assertIn(
            "foreach ($script in @('scripts/install-windows.ps1', 'scripts/prove-arm64-checksums.ps1'))",
            english,
        )
        self.assertIn("CI 的 `test`、`test-arm64` 与 `test-linux`", chinese)
        self.assertIn("CI `test`, `test-arm64`, and `test-linux`", english)
        self.assertIn("Branch from the latest `main`.", english)
        self.assertIn("Do not push straight to `main`.", english)
        self.assertIn("Do not send a change that rewrites, repacks, or bypasses", english)
        self.assertIn("None of this may enter Git, an Issue, a PR, or docs", english)
        self.assertIn("The full disclaimer is [DISCLAIMER.md](DISCLAIMER.md). Do not edit that text.", english)
        self.assertIn("免责声明全文是 [DISCLAIMER.md](DISCLAIMER.md)。不要改那段原文。", chinese)
        self.assertIn("number 273", english)

    def test_security_report_route_matches_private_reporting_switch(self):
        policy = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        english = (ROOT / "CONTRIBUTING.en.md").read_text(encoding="utf-8")
        turned_off = {"enabled": False}
        self.assertFalse(turned_off["enabled"])
        for page in (policy, contributing, english):
            self.assertNotIn("https://github.com/Happiness-J/muse-app-mirror/security/advisories/new", page)
            self.assertIn("security@github.com", page)
            self.assertIn("Happiness-J/muse-app-mirror", page)
        self.assertIn("私密漏洞报告当前是关的", policy)
        self.assertIn("不要开公开 Issue", policy)
        self.assertIn("Private vulnerability reporting is off", english)
        self.assertIn("Do not open a public Issue", english)
        self.assertIn("私密漏洞报告当前是关的", contributing)

    def test_security_policy_names_a_private_channel(self):
        policy = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertNotIn("https://github.com/Happiness-J/muse-app-mirror/security/advisories/new", policy)
        self.assertIn("https://github.com/Happiness-J/muse-app-mirror/security", policy)
        self.assertIn("不要开公开 Issue", policy)
        self.assertIn("令牌", policy)
        self.assertIn("本机路径", policy)
        self.assertIn("找官方", policy)
        self.assertIn("不承诺回复时间", policy)
        self.assertIn("[SECURITY.md](SECURITY.md)", contributing)
        for name in ("README.md", "README.en.md"):
            self.assertIn("SECURITY.md", (ROOT / name).read_text(encoding="utf-8"))

    def test_mit_license_does_not_cover_official_packages(self):
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        disclaimer = (ROOT / "DISCLAIMER.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertTrue(license_text.startswith("MIT License\n"))
        self.assertIn("muse-app-mirror contributors", license_text)
        self.assertIn("does not cover the official Muse", license_text)
        self.assertIn("Microsoft Windows App Runtime", license_text)
        self.assertIn("trademarks of their respective owners", license_text)
        self.assertIn("not affiliated with", license_text)
        self.assertIn("Meta Platforms, Inc. or Microsoft Corporation", license_text)
        self.assertIn("are not covered by this repository's MIT", notices)
        self.assertIn("本仓库的 MIT License 仅适用于本仓库的源码与文档", disclaimer)
        self.assertIn("不适用本仓库的 MIT License", readme)
        self.assertIn("not covered by this repository's MIT License", readme_en)
        self.assertIn(
            "not affiliated with, partnered with, or endorsed by Meta Platforms, Inc. or Microsoft Corporation",
            readme_en,
        )
        self.assertIn("没有任何隶属、合作或背书关系", disclaimer)

        badge = (
            "[![License](https://img.shields.io/badge/license-MIT%20for%20this%20repository-blue)](LICENSE)"
        )
        self.assertEqual(readme.count(badge), 1)
        self.assertEqual(readme_en.count(badge), 1)
        self.assertNotIn("license-MIT-blue", readme)
        self.assertNotIn("license-MIT-blue", readme_en)
        self.assertIn("GitHub 仓库页的 License 显示 Other", readme)
        self.assertIn("The repository page shows License as Other", readme_en)
        self.assertIn("不覆盖镜像来的官方安装包", readme)
        self.assertIn("does not cover the mirrored official installers", readme_en)


    def test_operations_log_has_no_local_machine_traces(self):
        """Published ops notes must not keep a home directory or a LAN address."""
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"/home/[A-Za-z0-9._-]+")
        self.assertNotRegex(text, r"/Users/[A-Za-z0-9._-]+")
        self.assertNotRegex(text, r"[A-Za-z]:\\Users\\")
        self.assertNotRegex(text, r"\b192\.168\.\d{1,3}\.\d{1,3}\b")
        self.assertEqual(text.count("开机后仍拿到同一段内网地址"), 1)
        self.assertNotIn("DOTNET_EXE=", text)


class PagesPermissionTests(unittest.TestCase):
    def test_pages_build_cannot_deploy(self):
        workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        before_jobs, jobs = workflow.split("jobs:", 1)
        self.assertNotIn("permissions:", before_jobs)
        build, deploy = jobs.split("\n  deploy:", 1)
        self.assertIn("contents: read", build)
        self.assertNotIn("pages: write", build)
        self.assertNotIn("id-token: write", build)
        self.assertIn("persist-credentials: false", build)
        self.assertIn("pages: write", deploy)
        self.assertIn("id-token: write", deploy)
        self.assertNotIn("contents: write", deploy)
        self.assertNotIn("enablement:", workflow)
        self.assertEqual(workflow.count("timeout-minutes:"), 2)
        self.assertIn("runs-on: ubuntu-latest\n    timeout-minutes: 10\n    permissions:", build)
        self.assertLess(deploy.index("runs-on: ubuntu-latest"), deploy.index("timeout-minutes: 10"))
        self.assertLess(deploy.index("timeout-minutes: 10"), deploy.index("steps:"))


class ReleaseUploadGuardTests(unittest.TestCase):
    def test_release_upload_stays_on_https_uploads_host(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        publish = workflow.split("      - name: Publish GitHub Release\n", 1)[1]
        publish = publish.split("\n      - name:", 1)[0]
        curl_at = publish.index("curl.exe --fail-with-body")
        curl_line = publish[curl_at:publish.index("($uploadRoot", curl_at)]
        self.assertIn("--proto =https", curl_line)
        self.assertNotIn("--proto-default https", curl_line)
        self.assertIn("--proto-redir =https", curl_line)
        self.assertIn("--retry 5 --retry-all-errors --retry-delay 2", curl_line)
        self.assertNotIn("--location", curl_line)
        self.assertIn("--write-out '%{http_code}'", curl_line)
        self.assertLess(curl_line.index("--proto =https"), curl_line.index("--header"))
        self.assertLess(curl_line.index("--retry 5"), curl_line.index("--header"))
        self.assertIn("foreach ($uploadAttempt in 1..3)", publish)
        self.assertLess(
            publish.index("foreach ($uploadAttempt in 1..3)"),
            publish.index("curl.exe --fail-with-body"),
        )
        self.assertLess(
            publish.index("curl.exe --fail-with-body"),
            publish.index("if ($uploadExit -ne 0) { exit $uploadExit }"),
        )
        self.assertIn("^https://uploads\\.github\\.com/", publish)
        self.assertLess(publish.index("Release upload URL is not https://uploads.github.com."), curl_at)
        status_check = publish.index("Release upload returned HTTP $uploadStatus, not a stored asset.")
        self.assertLess(curl_at, status_check)
        self.assertLess(status_check, publish.index("publisher.uploaded_asset_matches"))

    def test_upload_curl_refuses_http_and_a_redirect_body(self):
        """The publish curl line must reject http and must not keep a 302 body."""
        curl = shutil.which("curl")
        if curl is None:
            self.skipTest("curl is not installed")
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        publish = workflow.split("      - name: Publish GitHub Release\n", 1)[1]
        publish = publish.split("\n      - name:", 1)[0]
        curl_at = publish.index("curl.exe --fail-with-body")
        command = publish[curl_at:publish.index("($uploadRoot", curl_at)]
        self.assertIn("--proto =https", command)
        self.assertIn("--output $createdFile", command)
        self.assertIn("--write-out '%{http_code}'", command)
        self.assertNotIn("--location", command)

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                self.send_response(302)
                self.send_header("Content-Length", "4")
                self.end_headers()
                self.wfile.write(b"away")

            def log_message(self, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as temp_dir:
            payload = Path(temp_dir) / "payload.bin"
            body = Path(temp_dir) / "body.json"
            payload.write_bytes(b"abc")
            completed = subprocess.run(
                [
                    curl,
                    "--fail-with-body",
                    "--silent",
                    "--show-error",
                    "--request",
                    "POST",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--output",
                    str(body),
                    "--write-out",
                    "%{http_code}",
                    "--data-binary",
                    f"@{payload}",
                    f"http://127.0.0.1:{port}/upload?name=asset",
                ],
                text=True,
                capture_output=True,
                timeout=20,
            )
            output = completed.stdout + completed.stderr
            self.assertNotEqual(completed.returncode, 0, output)
            self.assertRegex(output, r'Protocol "http"( is)? disabled')
            self.assertFalse(body.exists())
            self.assertNotIn("away", output)

    def test_release_upload_retries_a_dropped_connection_before_the_next_asset(self):
        """One HTTP 500 must not be the only try for an uploading- name.

        curl --retry-all-errors repeats that response. The workflow posts to
        https://uploads.github.com, so this stand-in is cleartext and does
        not send a package. A 3xx body is still not a stored asset, and an
        explicit http URL is still refused when --proto =https is set.
        """
        curl = shutil.which("curl")
        if curl is None:
            self.skipTest("curl is not installed")

        class RetryHandler(BaseHTTPRequestHandler):
            calls = 0

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                RetryHandler.calls += 1
                if RetryHandler.calls == 1:
                    self.send_response(500)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = b'{"state":"uploaded","size":3}'
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), RetryHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as temp_dir:
            payload = Path(temp_dir) / "payload.bin"
            body = Path(temp_dir) / "body.json"
            payload.write_bytes(b"abc")
            completed = subprocess.run(
                [
                    curl,
                    "--fail-with-body",
                    "--silent",
                    "--show-error",
                    "--request",
                    "POST",
                    "--retry",
                    "5",
                    "--retry-all-errors",
                    "--retry-delay",
                    "0",
                    "--output",
                    str(body),
                    "--write-out",
                    "%{http_code}",
                    "--data-binary",
                    f"@{payload}",
                    f"http://127.0.0.1:{port}/upload?name=uploading-1",
                ],
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertEqual(completed.stdout, "201")
            self.assertEqual(body.read_bytes(), b'{"state":"uploaded","size":3}')
            self.assertGreaterEqual(RetryHandler.calls, 2)

class ActionPinTests(unittest.TestCase):
    def test_actions_are_pinned_to_full_shas_with_version_comments(self):
        expected = {
            "actions/checkout": (
                "3d3c42e5aac5ba805825da76410c181273ba90b1",
                "v7.0.1",
            ),
            "actions/setup-dotnet": (
                "0f4a354dd5547a28c70b7853dbd95d5b67886e73",
                "v6.1.0",
            ),
            "actions/setup-python": (
                "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
                "v7.1.0",
            ),
            "actions/configure-pages": (
                "45bfe0192ca1faeb007ade9deae92b16b8254a0d",
                "v6.0.0",
            ),
            "actions/upload-pages-artifact": (
                "184611a949513b20f61dfa428290541c8711cfdf",
                "v5.0.1",
            ),
            "actions/deploy-pages": (
                "368f82528645a54fb793d4d04e342629a3f51346",
                "v5.0.1",
            ),
        }
        workflows = ROOT / ".github" / "workflows"
        seen = {name: 0 for name in expected}
        for path in sorted(workflows.glob("*.yml")):
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("- "):
                    stripped = stripped[2:].strip()
                if not stripped.startswith("uses:"):
                    continue
                value = stripped.split(":", 1)[1].strip()
                self.assertNotIn("@latest", value)
                action, ref = value.split("@", 1)
                self.assertIn(action, expected)
                sha, version = expected[action]
                self.assertEqual(ref, f"{sha} # {version}")
                self.assertRegex(sha, r"^[0-9a-f]{40}$")
                seen[action] += 1
        self.assertEqual(
            seen,
            {
                "actions/checkout": 5,
                "actions/setup-dotnet": 3,
                "actions/setup-python": 4,
                "actions/configure-pages": 1,
                "actions/upload-pages-artifact": 1,
                "actions/deploy-pages": 1,
            },
        )


class DependabotConfigTests(unittest.TestCase):
    def test_dependabot_covers_actions_and_pip(self):
        config = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertTrue(config.startswith("version: 2\n"))
        self.assertEqual(config.count("package-ecosystem: github-actions"), 1)
        self.assertEqual(config.count("package-ecosystem: pip"), 1)
        self.assertEqual(config.count("directory: /"), 2)
        self.assertEqual(config.count("interval: weekly"), 2)
        self.assertEqual(config.count("day: monday"), 2)
        self.assertEqual(config.count("open-pull-requests-limit: 5"), 2)
        self.assertEqual(config.count('prefix: "Bump"'), 2)
        self.assertEqual(config.count('include: "scope"'), 2)
        self.assertIn("github-actions:", config)
        self.assertIn("pip:", config)
        self.assertEqual(config.count('- "*"'), 2)
        self.assertNotIn("package-ecosystem: npm", config)
        self.assertNotIn("package-ecosystem: nuget", config)
        self.assertEqual(requirements, "jsonschema==4.26.0\n")
        workflows = ROOT / ".github" / "workflows"
        for name in ("ci.yml", "mirror.yml", "pages.yml", "arm64-install.yml"):
            text = (workflows / name).read_text(encoding="utf-8")
            self.assertNotIn("@latest", text)
            self.assertNotRegex(text, r"uses:\s+[^\s#]+@v\d+")


class RecoveryDocTests(unittest.TestCase):
    def test_operations_says_how_to_judge_and_retry(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        self.assertIn("## 故障时怎么判断、怎么重试", text)
        for phrase in (
            "迟到未触发，不是脚本跳过",
            "不要为了「这一档没出现」去手动 `workflow_dispatch`",
            "不要勾 `force_release` 去补一次本来只该探测的档",
            "下一轮不勾 `force_release` 会因为标签已存在而跳过",
            "不填 `release_tag`",
            "不要填旧标签",
            "不要 `gh release delete`",
            "状态都要是 `uploaded`",
            "还留着 `uploading-` 开头的名字",
            "7 份都在且已是 `uploaded` 时，不要重发",
            "不要对同一次失败反复重跑失败步骤",
            "本机不带 `GITHUB_TOKEN` 时",
            "`releaseExists=false`、`shouldRelease=true`",
            "不要因为本机这份 `shouldRelease=true` 去勾 `force_release`",
            "同版本换包",
            "windows.sha256",
            "只换 `updateId`",
            "不要为了重跑去登录、刷新 token",
        ):
            self.assertIn(phrase, text)

    def test_operations_retry_uses_the_current_schedule_and_next_release_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        retry = text.split("## 故障时怎么判断、怎么重试", 1)[1].split("## ", 1)[0]
        self.assertIn("cron 是 `17 * * * *` 和 `47 * * * *`", retry)
        self.assertNotIn("cron 是 `47 * * * *`（UTC，每小时第 47 分）", retry)
        self.assertNotIn("cron 是 `23 * * * *`", retry)
        self.assertIn("合并到 `main` 的 `push` 也会探测，但不算定时档", retry)
        drill = text.split("## 新版本发布演练", 1)[1].split("## ", 1)[0]
        for phrase in (
            "下一版（商店版本还没有对应标签时）",
            "不要加 force，这一步不下载包体",
            "版本号只用这次探测印出的那一串",
            "Authenticode 签名",
            "先中文，再写英文一节。",
            "第二行 `ScriptVersion` 也必须相同",
            "已经发出去的旧标签不在这次核对里",
            "virsh start muse-mirror-win",
            "装完版本必须等于这次探测到的版本",
            "不要卸系统运行库",
            "domstate` 为 shut off",
        ):
            self.assertIn(phrase, drill)

    def test_operations_can_point_latest_back_without_deleting_assets(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        rollback = text.split("回滚：", 1)[1].split("## ", 1)[0]
        for phrase in (
            "gh release edit <旧标签> --repo Happiness-J/muse-app-mirror --latest",
            "只把 GitHub 的 latest 标记改到该标签",
            "不上传、不替换、不删除任何资产",
            "也不需要新的授权",
            "不要 `gh release delete`",
            "不要 `gh release delete-asset`",
            "也不要为了回滚去勾 `force_release`",
            "muse-app-6.36.100.0` 是 `2026-12-19T01:42:59Z`",
            "再执行一次同样的 `gh release edit <标签> --latest`",
            "不要改 `target_commitish`",
        ):
            self.assertIn(phrase, rollback)
        self.assertNotIn("make_latest", rollback)
        self.assertNotIn("legacy", rollback.split("当前六个", 1)[0])

    def test_expired_leaf_install_is_one_build_not_a_promise(self):
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        for text in (operations, readme, readme_en):
            self.assertIn("6.27.0.0", text)
            self.assertIn("2026-12-19T17:18:58Z", text)
            self.assertIn("Valid", text)
            self.assertNotIn("过期之后没有再执行", text)
            self.assertNotIn("was not run again after that", text)
        self.assertIn("退出码 0", readme)
        self.assertIn("Status Ok", readme)
        self.assertIn("exit code 0", readme_en)
        self.assertIn("Status Ok", readme_en)
        self.assertIn("not a promise for later versions", readme_en)
        self.assertIn("这是这一版的结果，不是对以后版本的承诺。", readme)
        self.assertIn("主包 `Add-AppxPackage` 成功", operations)
        self.assertNotIn("所有未来版本", readme)
        self.assertNotIn("所有已发布", operations)


class RetryTests(unittest.TestCase):
    def test_store_link_retries_then_succeeds(self):
        calls = {"run": 0, "sleep": []}
        self._dotnet = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", self._dotnet))

        def run(*args, **kwargs):
            calls["run"] += 1
            self.assertEqual(kwargs["timeout"], 7)
            if calls["run"] == 1:
                return subprocess.CompletedProcess(args[0], 1, "", "fe3 down")
            return subprocess.CompletedProcess(args[0], 0, '{"main":{"version":"1"}}', "")

        data = probe_release.resolve_store_packages(
            "pid",
            "Facebook.Muse",
            attempts=3,
            timeout_seconds=7,
            sleep=calls["sleep"].append,
            run=run,
        )
        self.assertEqual(data["main"]["version"], "1")
        self.assertEqual(calls["run"], 2)
        self.assertEqual(calls["sleep"], [5])

    def test_store_link_stops_after_limit(self):
        calls = {"run": 0}
        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))

        def run(*args, **kwargs):
            calls["run"] += 1
            raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

        with self.assertRaises(RuntimeError):
            probe_release.resolve_store_packages(
                "pid",
                "Facebook.Muse",
                attempts=2,
                timeout_seconds=3,
                sleep=lambda _seconds: None,
                run=run,
            )
        self.assertEqual(calls["run"], 2)

    def test_store_link_faults_stop_without_a_package(self):
        cases = {
            "empty": subprocess.CompletedProcess(["store-link"], 0, "", ""),
            "bad-json": subprocess.CompletedProcess(["store-link"], 0, "{", ""),
            "not-object": subprocess.CompletedProcess(["store-link"], 0, "[]", ""),
            "missing-main": subprocess.CompletedProcess(["store-link"], 0, "{}", ""),
            "rate-limit": subprocess.CompletedProcess(["store-link"], 1, "", "HTTP 429"),
        }

        def attempt(completed, *, raises=None):
            calls = {"n": 0, "sleep": []}

            def run(*_args, **kwargs):
                calls["n"] += 1
                self.assertEqual(kwargs["timeout"], 4)
                if raises is not None:
                    raise raises
                return completed

            return calls, run

        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))
        for name, completed in cases.items():
            calls, run = attempt(completed)
            with self.subTest(name=name):
                with self.assertRaises(RuntimeError):
                    probe_release.resolve_store_packages(
                        "pid",
                        "Facebook.Muse",
                        attempts=3,
                        timeout_seconds=4,
                        sleep=calls["sleep"].append,
                        run=run,
                    )
                self.assertEqual(calls["n"], 3)
                self.assertEqual(calls["sleep"], [5, 10])

        calls, run = attempt(None, raises=FileNotFoundError("dotnet"))
        with self.assertRaisesRegex(RuntimeError, "resolver missing"):
            probe_release.resolve_store_packages(
                "pid",
                "Facebook.Muse",
                attempts=3,
                timeout_seconds=4,
                sleep=calls["sleep"].append,
                run=run,
            )
        self.assertEqual(calls["n"], 1)
        self.assertEqual(calls["sleep"], [])

    def test_missing_resolver_log_omits_local_path(self):
        """A missing dotnet path must not reach the runner log or the stop error."""
        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))
        home = "/home/runner/work/muse-app-mirror/dotnet"
        stderr_buffer = io.StringIO()

        def run(*_args, **_kwargs):
            raise FileNotFoundError(2, "No such file or directory", home)

        with mock.patch("sys.stderr", stderr_buffer):
            with self.assertRaises(RuntimeError) as caught:
                probe_release.resolve_store_packages(
                    "pid",
                    "Facebook.Muse",
                    attempts=3,
                    timeout_seconds=4,
                    sleep=lambda _seconds: None,
                    run=run,
                )
        logged = stderr_buffer.getvalue()
        self.assertIn("[store-link] failed: dependency-missing: resolver missing: dotnet", logged)
        self.assertNotIn(home, logged)
        self.assertNotIn("/home/", logged)
        self.assertNotIn(home, str(caught.exception))
        self.assertNotIn("/home/", str(caught.exception))

    def test_probe_faults_stop_before_should_release(self):
        def resolve_bad_version(*_args, **_kwargs):
            return {"main": {"version": "6.36.100.0-preview", "packageMoniker": "Facebook.Muse_6.36.100.0-preview_neutral_~_x", "bundle": True}}

        def resolve_non_bundle(*_args, **_kwargs):
            return {"main": {"version": "6.37.0.0", "packageMoniker": "Facebook.Muse_6.37.0.0_x64__x", "bundle": False}}

        def resolve_empty(*_args, **_kwargs):
            raise RuntimeError("StoreLink failed after 3 attempts: invalid JSON: Expecting value")

        lookups = {"release": 0}

        def release_lookup(*_args, **_kwargs):
            lookups["release"] += 1
            return False

        for resolve in (resolve_bad_version, resolve_non_bundle, resolve_empty):
            lookups["release"] = 0
            with self.assertRaises(RuntimeError):
                probe_release.probe_release(
                    product_id="pid",
                    package_identity="Facebook.Muse",
                    repo="Happiness-J/muse-app-mirror",
                    resolve=resolve,
                    release_lookup=release_lookup,
                )
            self.assertEqual(lookups["release"], 0)

        self.assertEqual(probe_release.classify_store_link_failure(subprocess.TimeoutExpired("store-link", 1)), "network-timeout")
        self.assertEqual(probe_release.classify_store_link_failure(FileNotFoundError("dotnet")), "dependency-missing")
        self.assertEqual(
            probe_release.classify_store_link_failure(RuntimeError("package version is not four dotted numbers: 6.36")),
            "version-invalid",
        )
        self.assertEqual(
            probe_release.classify_store_link_failure(RuntimeError("StoreLink response is missing 'main'.")),
            "format-changed",
        )
        self.assertEqual(
            probe_release.classify_store_link_failure(
                RuntimeError("StoreLink failed after 3 attempts: invalid JSON: Expecting value")
            ),
            "format-changed",
        )
        self.assertEqual(
            probe_release.classify_store_link_failure(
                RuntimeError("StoreLink failed after 3 attempts: exit=1: HTTP 429 Too Many Requests")
            ),
            "rate-limit",
        )
        self.assertEqual(
            probe_release.classify_store_link_failure(
                RuntimeError("StoreLink failed after 3 attempts: exit=1: HTTP 502 Bad Gateway")
            ),
            "gateway-error",
        )
        self.assertEqual(
            probe_release.classify_store_link_failure(
                RuntimeError("StoreLink failed after 3 attempts: exit=1: revision 4291 is not a status")
            ),
            "resolver-failed",
        )

    def test_store_link_exit_log_drops_the_stack_path(self):
        """A failed StoreLink exit must not put the checkout path in the log."""
        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))
        home = "/home/runner/work/muse-app-mirror/scripts/store-link/Program.cs"
        stderr = "\n".join(
            (
                "System.Net.Http.HttpRequestException: HTTP 500 Internal Server Error",
                f"   at StoreLink.Program.PostSoapAsync() in {home}:line 600",
                "--- End of stack trace from previous location ---",
                f"   at StoreLink.Program.Main() in {home}:line 198",
            )
        )

        def run(*_args, **_kwargs):
            return subprocess.CompletedProcess(["store-link"], 1, "", stderr)

        stderr_buffer = io.StringIO()
        with mock.patch("sys.stderr", stderr_buffer):
            with self.assertRaises(RuntimeError) as caught:
                probe_release.resolve_store_packages(
                    "pid",
                    "Facebook.Muse",
                    attempts=1,
                    timeout_seconds=4,
                    sleep=lambda _seconds: None,
                    run=run,
                )
        logged = stderr_buffer.getvalue()
        self.assertIn("HTTP 500 Internal Server Error", logged)
        self.assertIn("HTTP 500 Internal Server Error", str(caught.exception))
        self.assertNotIn(home, logged)
        self.assertNotIn("/home/", logged)
        self.assertNotIn(" at StoreLink", logged)
        self.assertNotIn(home, str(caught.exception))
        self.assertEqual(
            probe_release.classify_store_link_failure(caught.exception),
            "resolver-failed",
        )

    def test_store_link_retry_keeps_rate_limit_and_gateway_names(self):
        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))

        def run_with(stderr):
            calls = {"n": 0, "kinds": []}

            def run(*_args, **kwargs):
                calls["n"] += 1
                self.assertEqual(kwargs["timeout"], 4)
                return subprocess.CompletedProcess(["store-link"], 1, "", stderr)

            return calls, run

        for name, stderr, kind in (
            ("rate-limit", "HTTP 429 Too Many Requests", "rate-limit"),
            ("gateway", "HTTP 502 Bad Gateway", "gateway-error"),
            ("revision", "revision 4291 is not a status", "resolver-failed"),
        ):
            calls, run = run_with(stderr)
            with self.subTest(name=name):
                stderr_buffer = io.StringIO()
                with mock.patch("sys.stderr", stderr_buffer):
                    with self.assertRaises(RuntimeError) as caught:
                        probe_release.resolve_store_packages(
                            "pid",
                            "Facebook.Muse",
                            attempts=3,
                            timeout_seconds=4,
                            sleep=lambda _seconds: None,
                            run=run,
                        )
                self.assertEqual(calls["n"], 3)
                self.assertEqual(probe_release.classify_store_link_failure(caught.exception), kind)
                self.assertIn(f"[store-link] failed: {kind}:", stderr_buffer.getvalue())
                lookups = {"release": 0}

                def release_lookup(*_args, **_kwargs):
                    lookups["release"] += 1
                    return False

                def resolve(*_args, **_kwargs):
                    raise caught.exception

                with self.assertRaises(RuntimeError):
                    probe_release.probe_release(
                        product_id="pid",
                        package_identity="Facebook.Muse",
                        repo="Happiness-J/muse-app-mirror",
                        resolve=resolve,
                        release_lookup=release_lookup,
                    )
                self.assertEqual(lookups["release"], 0)

    def test_store_link_stops_when_stdout_is_over_one_mebibyte(self):
        """A StoreLink body past 1 MiB is not the package object."""
        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))
        huge = "{" + (" " * (1024 * 1024))

        def run(*_args, **_kwargs):
            return subprocess.CompletedProcess(["store-link"], 0, huge, "")

        stderr_buffer = io.StringIO()
        with mock.patch("sys.stderr", stderr_buffer):
            with self.assertRaises(RuntimeError) as caught:
                probe_release.resolve_store_packages(
                    "pid",
                    "Facebook.Muse",
                    attempts=1,
                    timeout_seconds=4,
                    sleep=lambda _seconds: None,
                    run=run,
                )
        self.assertIn("invalid JSON: more than 1048576 bytes", str(caught.exception))
        self.assertEqual(
            probe_release.classify_store_link_failure(caught.exception),
            "format-changed",
        )
        self.assertIn("format-changed", stderr_buffer.getvalue())

    def test_store_link_rejects_a_json_list(self):
        original = probe_release.resolve_dotnet
        probe_release.resolve_dotnet = lambda: "dotnet"
        self.addCleanup(lambda: setattr(probe_release, "resolve_dotnet", original))

        def run(*_args, **_kwargs):
            return subprocess.CompletedProcess(["store-link"], 0, "[]", "")

        with self.assertRaises(RuntimeError) as caught:
            probe_release.resolve_store_packages(
                "pid",
                "Facebook.Muse",
                attempts=1,
                timeout_seconds=4,
                sleep=lambda _seconds: None,
                run=run,
            )
        self.assertEqual(
            probe_release.classify_store_link_failure(caught.exception),
            "format-changed",
        )

    def test_download_retries_then_saves(self):
        calls = {"n": 0, "sleep": []}

        seen = {}

        def once(url, destination, partial, label, timeout):
            calls["n"] += 1
            self.assertEqual(timeout, 9)
            seen["partial"] = partial
            seen["url"] = url
            if calls["n"] == 1:
                raise TimeoutError("slow")
            destination.write_bytes(b"abc")
            return 3

        original = mirror_windows.download_once
        mirror_windows.download_once = once
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "package.bin"
                total = mirror_windows.download_to_file(
                    "https://example.test/file",
                    path,
                    "file",
                    attempts=3,
                    timeout=9,
                    sleep=calls["sleep"].append,
                )
                self.assertEqual(total, 3)
                self.assertEqual(path.read_bytes(), b"abc")
                self.assertEqual(seen["url"], "https://example.test/file")
                self.assertTrue(seen["partial"].name.startswith(".package.bin."))
                self.assertTrue(seen["partial"].name.endswith(".part"))
                self.assertNotEqual(seen["partial"], path.with_name(path.name + ".part"))
        finally:
            mirror_windows.download_once = original
        self.assertEqual(calls["n"], 2)
        self.assertEqual(calls["sleep"], [5])

    def test_download_rejects_non_https(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "package.bin"
            with self.assertRaises(ValueError):
                mirror_windows.download_to_file("http://example.test/file", path, "file", attempts=1)
            with self.assertRaises(ValueError):
                mirror_windows.download_to_file("http://github.com/file", path, "file", attempts=1)

    def test_download_url_rejects_userinfo_port_idn_and_off_host(self):
        # Prior fixture: a store http URL and an https stand-in were accepted,
        # and any other https host was accepted too. These are the rejected shapes.
        allowed = (
            "http://tlu.dl.delivery.mp.microsoft.com/filestreamingservice/files/abc",
            "https://tlu.dl.delivery.mp.microsoft.com/filestreamingservice/files/abc",
            "http://tlu.dl.delivery.mp.microsoft.com:80/files/abc",
            "https://DL.DELIVERY.MP.MICROSOFT.COM/files/abc",
            "https://example.test/file",
        )
        refused = (
            "https://user:pass@tlu.dl.delivery.mp.microsoft.com/files/abc",
            "http://tlu.dl.delivery.mp.microsoft.com:8080/files/abc",
            "https://tlu.dl.delivery.mp.microsoft.com:8443/files/abc",
            "https://evil.example/files/abc",
            "https://tlu.dl.delivery.mp.microsoft.com.evil.example/files/abc",
            "https://微软.dl.delivery.mp.microsoft.com/files/abc",
            "http://127.0.0.1.dl.delivery.mp.microsoft.com/files/abc",
            "https://xn--fsq.dl.delivery.mp.microsoft.com/files/abc",
            "http://evil.example/files/abc",
        )
        for url in allowed:
            if url.startswith("https://example.test/"):
                mirror_windows.require_package_download_url(url)
            else:
                self.assertTrue(mirror_windows.package_download_host(url).endswith("dl.delivery.mp.microsoft.com"))
        for url in refused:
            with self.assertRaises(ValueError):
                mirror_windows.package_download_host(url)
            with self.assertRaises(ValueError):
                mirror_windows.require_package_download_url(url)

    def test_download_allows_store_http_host(self):
        seen = {}

        def once(url, destination, partial, label, timeout):
            seen["url"] = url
            destination.write_bytes(b"abc")
            return 3

        original = mirror_windows.download_once
        mirror_windows.download_once = once
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "package.bin"
                total = mirror_windows.download_to_file(
                    "http://tlu.dl.delivery.mp.microsoft.com/filestreamingservice/files/abc",
                    path,
                    "file",
                    attempts=1,
                )
                self.assertEqual(total, 3)
                self.assertTrue(seen["url"].startswith("http://tlu.dl.delivery.mp.microsoft.com/"))
        finally:
            mirror_windows.download_once = original

    def test_download_stops_after_limit(self):
        calls = {"n": 0}

        def once(*_args, **_kwargs):
            calls["n"] += 1
            raise OSError("reset")

        original = mirror_windows.download_once
        mirror_windows.download_once = once
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "package.bin"
                with self.assertRaises(RuntimeError):
                    mirror_windows.download_to_file(
                        "https://example.test/file",
                        path,
                        "file",
                        attempts=2,
                        sleep=lambda _seconds: None,
                    )
                self.assertFalse(path.exists())
                self.assertFalse(list(Path(directory).glob(".package.bin.*.part")))
        finally:
            mirror_windows.download_once = original
        self.assertEqual(calls["n"], 2)

    def test_download_writes_under_a_path_with_spaces_and_chinese(self):
        class Response:
            headers = {"Content-Length": "3"}

            def read(self, _size):
                if not hasattr(self, "done"):
                    self.done = True
                    return b"abc"
                return b""

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        try:
            with tempfile.TemporaryDirectory() as directory:
                destination = Path(directory) / "下载 目录" / "包 名.bin"
                total = mirror_windows.download_to_file(
                    "https://example.test/file",
                    destination,
                    "包",
                    attempts=1,
                )
                self.assertEqual(total, 3)
                self.assertEqual(destination.read_bytes(), b"abc")
                self.assertEqual(list((Path(directory) / "下载 目录").glob(".*.part")), [])
        finally:
            mirror_windows.urllib.request.urlopen = original

    def test_slow_download_prints_before_the_first_quarter(self):
        class Response:
            headers = {"Content-Length": "40"}
            body = b"a" * 8 + b"b" * 8 + b"c" * 8 + b"d" * 8 + b"e" * 8
            offset = 0

            def read(self, size):
                # A slow link returns one small piece per read. The mirror asks
                # for 1 MiB, but this fixture only yields 8 bytes at a time.
                if self.offset >= len(self.body):
                    return b""
                piece = self.body[self.offset:self.offset + 8]
                self.offset += len(piece)
                return piece

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        stdout = io.StringIO()
        try:
            with mock.patch("sys.stdout", stdout):
                with tempfile.TemporaryDirectory() as directory:
                    destination = Path(directory) / "package.bin"
                    total = mirror_windows.download_to_file(
                        "https://example.test/file",
                        destination,
                        "package.bin",
                        attempts=1,
                    )
                    self.assertEqual(total, 40)
                    self.assertEqual(destination.read_bytes(), b"a" * 8 + b"b" * 8 + b"c" * 8 + b"d" * 8 + b"e" * 8)
        finally:
            mirror_windows.urllib.request.urlopen = original
        lines = [line for line in stdout.getvalue().splitlines() if line.startswith("[download] ")]
        self.assertEqual(
            lines,
            [
                "[download] package.bin: 0% (0/40 bytes)",
                "[download] package.bin: 20% (8/40 bytes)",
                "[download] package.bin: 40% (16/40 bytes)",
                "[download] package.bin: 60% (24/40 bytes)",
                "[download] package.bin: 80% (32/40 bytes)",
                "[download] package.bin: 100% (40/40 bytes)",
                "[download] saved package.bin (40 bytes)",
            ],
        )

    def test_download_progress_survives_a_legacy_console_encoding(self):
        class Charmap:
            encoding = "cp1252"

            def write(self, text):
                text.encode("cp1252")
                return len(text)

            def flush(self):
                return None

        class Response:
            headers = {"Content-Length": "3"}

            def read(self, _size):
                if getattr(self, "sent", False):
                    return b""
                self.sent = True
                return b"abc"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        stdout, stderr = sys.stdout, sys.stderr
        sys.stdout = Charmap()
        sys.stderr = Charmap()
        try:
            with tempfile.TemporaryDirectory() as directory:
                destination = Path(directory) / "下载 目录" / "包 名.bin"
                total = mirror_windows.download_to_file(
                    "https://example.test/file",
                    destination,
                    "包",
                    attempts=1,
                )
                self.assertEqual(total, 3)
                self.assertEqual(destination.read_bytes(), b"abc")
        finally:
            sys.stdout, sys.stderr = stdout, stderr
            mirror_windows.urllib.request.urlopen = original

    def test_redirect_off_the_store_stops_before_the_body_is_saved(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        hits = []

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, _format, *_args):
                hits.append(self.path)

            def do_GET(self):
                if self.path == "/start":
                    self.send_response(302)
                    self.send_header("Location", "http://evil.example/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/cleartext":
                    self.send_response(302)
                    self.send_header("Location", "http://tlu.dl.delivery.mp.microsoft.com/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/cross":
                    self.send_response(302)
                    self.send_header("Location", "http://other.dl.delivery.mp.microsoft.com/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/hop":
                    self.send_response(302)
                    self.send_header("Location", "/hop2")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/hop2":
                    self.send_response(302)
                    self.send_header("Location", "/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/once":
                    self.send_response(302)
                    self.send_header("Location", "/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/downgrade":
                    self.send_response(302)
                    self.send_header("Location", "http://tlu.dl.delivery.mp.microsoft.com.evil.example/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.path == "/userinfo":
                    self.send_response(302)
                    self.send_header("Location", "https://user:pass@tlu.dl.delivery.mp.microsoft.com/package.bin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = b"OFF-HOST-BODY"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        real_connection = mirror_windows.urllib.request.http.client.HTTPConnection

        class LocalStore(real_connection):
            def __init__(self, host, timeout=mirror_windows.urllib.request.socket._GLOBAL_DEFAULT_TIMEOUT, **kwargs):
                super().__init__("127.0.0.1", port, timeout=timeout)

        mirror_windows.urllib.request.http.client.HTTPConnection = LocalStore
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                refused = root / "refused.bin"
                partial = root / ".refused.bin.part"
                with self.assertRaisesRegex(ValueError, "evil.example"):
                    mirror_windows.download_once(
                        "http://tlu.dl.delivery.mp.microsoft.com/start",
                        refused,
                        partial,
                        "refused.bin",
                        5,
                    )
                with self.assertRaisesRegex(ValueError, "evil.example"):
                    mirror_windows.download_once(
                        "http://tlu.dl.delivery.mp.microsoft.com/downgrade",
                        refused,
                        partial,
                        "refused.bin",
                        5,
                    )
                with self.assertRaisesRegex(ValueError, "userinfo"):
                    mirror_windows._StorePackageRedirect().redirect_request(
                        None,
                        None,
                        302,
                        "Found",
                        {"location": "https://user:pass@tlu.dl.delivery.mp.microsoft.com/package.bin"},
                        "https://user:pass@tlu.dl.delivery.mp.microsoft.com/package.bin",
                    )
                # Prior fixture: an https URL that 302s to the same path on
                # cleartext. urllib follows that Location and would save the
                # body. The next URL is already joined when this runs.
                current = mirror_windows.urllib.request.Request(
                    "https://tlu.dl.delivery.mp.microsoft.com/cleartext"
                )
                with self.assertRaisesRegex(ValueError, "https to http"):
                    mirror_windows._StorePackageRedirect().redirect_request(
                        current,
                        None,
                        302,
                        "Found",
                        {"location": "http://tlu.dl.delivery.mp.microsoft.com/package.bin"},
                        "http://tlu.dl.delivery.mp.microsoft.com/package.bin",
                    )
                # Prior fixture: one store host that 302s to a different store
                # host. Both names match the package suffix, so the body used
                # to be saved.
                with self.assertRaisesRegex(ValueError, "different host"):
                    mirror_windows.download_once(
                        "http://tlu.dl.delivery.mp.microsoft.com/cross",
                        refused,
                        partial,
                        "refused.bin",
                        5,
                    )
                # Prior fixture: two relative Locations on the same host.
                # urllib follows ten. The second hop must stop before /body.
                with self.assertRaisesRegex(urllib.error.HTTPError, "infinite loop"):
                    mirror_windows.download_once(
                        "http://tlu.dl.delivery.mp.microsoft.com/hop",
                        refused,
                        partial,
                        "refused.bin",
                        5,
                    )
                # Prior fixture: one relative Location on the same http host.
                # That hop is the store's normal redirect and must still land.
                saved = root / "saved.bin"
                saved_partial = root / ".saved.bin.part"
                total = mirror_windows.download_once(
                    "http://tlu.dl.delivery.mp.microsoft.com/once",
                    saved,
                    saved_partial,
                    "saved.bin",
                    5,
                )
                self.assertEqual(total, len(b"OFF-HOST-BODY"))
                self.assertEqual(saved.read_bytes(), b"OFF-HOST-BODY")
                self.assertFalse(refused.exists())
                self.assertFalse(partial.exists())
                self.assertFalse(saved_partial.exists())
                self.assertEqual(hits.count("/package.bin"), 1)
                self.assertNotIn("/body", hits)
        finally:
            mirror_windows.urllib.request.http.client.HTTPConnection = real_connection
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_download_once_idle_timeout_keeps_a_slow_body(self):
        # Prior fixture: four body chunks. Each arrives after a pause longer
        # than a whole-response deadline of 0 would allow, and the socket
        # timeout is refreshed before the body is read. A deadline that is
        # not refreshed would abort while bytes were still arriving.
        class SlowSocket:
            def __init__(self):
                self.chunks = [b"ab", b"cd", b"ef", b""]
                self.index = 0
                self.timeouts = []

            def settimeout(self, value):
                self.timeouts.append(value)

            def read(self, _size=-1):
                time.sleep(0.03)
                chunk = self.chunks[self.index]
                self.index += 1
                return chunk

            def close(self):
                return None

        raw = SlowSocket()

        class Response:
            headers = {"Content-Length": "6"}
            fp = raw

            def read(self, size=-1):
                return self.fp.read(size)

            def geturl(self):
                return "https://example.test/package.bin"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                destination = root / "package.bin"
                partial = root / ".package.bin.part"
                total = mirror_windows.download_once(
                    "https://example.test/package.bin",
                    destination,
                    partial,
                    "package.bin",
                    1,
                )
                self.assertEqual(total, 6)
                self.assertEqual(destination.read_bytes(), b"abcdef")
                self.assertFalse(partial.exists())
                self.assertEqual(raw.timeouts, [1])
        finally:
            mirror_windows.urllib.request.urlopen = original

    def test_download_once_idle_timeout_stops_a_stalled_read(self):
        class StalledSocket:
            def settimeout(self, value):
                self.timeout = value

            def read(self, _size=-1):
                raise TimeoutError("timed out")

            def close(self):
                return None

        class Response:
            headers = {"Content-Length": "4"}
            fp = StalledSocket()

            def read(self, size=-1):
                return self.fp.read(size)

            def geturl(self):
                return "https://example.test/package.bin"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                destination = root / "package.bin"
                partial = root / ".package.bin.part"
                with self.assertRaises(TimeoutError):
                    mirror_windows.download_once(
                        "https://example.test/package.bin",
                        destination,
                        partial,
                        "package.bin",
                        1,
                    )
                self.assertFalse(destination.exists())
                self.assertFalse(partial.exists())
                self.assertEqual(list(root.iterdir()), [])
        finally:
            mirror_windows.urllib.request.urlopen = original

    def test_download_once_stops_when_the_body_exceeds_content_length(self):
        class Response:
            headers = {"Content-Length": "3"}

            def read(self, _size):
                if getattr(self, "sent", False):
                    return b""
                self.sent = True
                return b"abcd"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                destination = root / "package.bin"
                partial = root / ".package.bin.part"
                with self.assertRaisesRegex(RuntimeError, "got at least 4"):
                    mirror_windows.download_once(
                        "https://example.test/package.bin",
                        destination,
                        partial,
                        "package.bin",
                        5,
                    )
                self.assertFalse(destination.exists())
                self.assertFalse(partial.exists())
                self.assertEqual(list(root.iterdir()), [])
        finally:
            mirror_windows.urllib.request.urlopen = original

    def test_download_stops_when_the_partial_file_cannot_be_created(self):
        class Response:
            headers = {"Content-Length": "3"}

            def read(self, _size):
                return b"abc"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def refuse_open(self, mode="r", *args, **kwargs):
            raise PermissionError(13, "Permission denied", str(self))

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        original_open = Path.open
        Path.open = refuse_open
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaisesRegex(RuntimeError, "Permission denied"):
                    mirror_windows.download_to_file(
                        "https://example.test/file",
                        root / "package.bin",
                        "package.bin",
                        attempts=1,
                    )
                self.assertEqual(list(root.iterdir()), [])
        finally:
            Path.open = original_open
            mirror_windows.urllib.request.urlopen = original

    def test_download_stops_when_the_directory_is_read_only(self):
        class Response:
            headers = {"Content-Length": "3"}

            def read(self, _size):
                if getattr(self, "sent", False):
                    return b""
                self.sent = True
                return b"abc"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        try:
            with tempfile.TemporaryDirectory() as directory:
                locked = Path(directory) / "locked"
                locked.mkdir()
                locked.chmod(0o555)
                probe = locked / ".write-probe"
                try:
                    probe.write_bytes(b"x")
                except OSError:
                    pass
                else:
                    probe.unlink()
                    self.skipTest("this account can still write to a mode 0555 directory")
                try:
                    with self.assertRaises(RuntimeError) as caught:
                        mirror_windows.download_to_file(
                            "https://example.test/file",
                            locked / "package.bin",
                            "package.bin",
                            attempts=1,
                        )
                    self.assertIn("Permission denied", str(caught.exception))
                    self.assertEqual(list(locked.iterdir()), [])
                finally:
                    locked.chmod(0o755)
        finally:
            mirror_windows.urllib.request.urlopen = original

    def test_download_once_rejects_truncated_body(self):
        class Response:
            headers = {"Content-Length": "4"}

            def read(self, _size):
                if not hasattr(self, "done"):
                    self.done = True
                    return b"ab"
                return b""

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        original = mirror_windows.urllib.request.urlopen
        mirror_windows.urllib.request.urlopen = lambda *_args, **_kwargs: Response()
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                destination = root / "package.bin"
                partial = root / ".package.bin.part"
                with self.assertRaisesRegex(RuntimeError, "size mismatch"):
                    mirror_windows.download_once(
                        "https://example.test/package.bin",
                        destination,
                        partial,
                        "package.bin",
                        5,
                    )
                self.assertFalse(destination.exists())
                self.assertFalse(partial.exists())
                self.assertEqual(list(root.iterdir()), [])
        finally:
            mirror_windows.urllib.request.urlopen = original


class OfflinePipelineTests(unittest.TestCase):
    PRODUCT_ID = "9PPFK9B2FP5M"
    IDENTITY = "Facebook.Muse"
    VERSION = "6.28.0.0"
    PUBLISHER = "CN=00000000-0000-0000-0000-000000000000"
    DEPENDENCY = "Microsoft.WindowsAppRuntime.2"
    DEPENDENCY_VERSION = "2.7.2.0"

    def main_moniker(self, version=None):
        return f"{self.IDENTITY}_{version or self.VERSION}_neutral_~_8xx8rvfyw5nnt"

    def dependency_moniker(self, version=None, architecture="x64"):
        return f"{self.DEPENDENCY}_{version or self.DEPENDENCY_VERSION}_{architecture}__8wekyb3d8bbwe"

    def package_bytes(self, version=None, dependency_version=None, dependency_min_version=None):
        version = version or self.VERSION
        dependency_version = dependency_version or self.DEPENDENCY_VERSION
        dependency_min_version = dependency_min_version or "2.5.1.0"
        inner_manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">\n'
            f'  <Identity Name="{self.IDENTITY}" Publisher="{self.PUBLISHER}" Version="{version}" ProcessorArchitecture="x64" />\n'
            "  <Dependencies>\n"
            '    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />\n'
            f'    <PackageDependency Name="{self.DEPENDENCY}" MinVersion="{dependency_min_version}" Publisher="CN=Microsoft Corporation" />\n'
            "  </Dependencies>\n"
            "</Package>"
        )
        bundle_manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Bundle xmlns="http://schemas.microsoft.com/appx/2013/bundle" SchemaVersion="5.0">\n'
            f'  <Identity Name="{self.IDENTITY}" Publisher="{self.PUBLISHER}" Version="{version}" />\n'
            "  <Packages>\n"
            f'    <Package Type="application" Version="{version}" Architecture="x64" FileName="{self.IDENTITY}_{version}_x64.msix" Offset="0" Size="42" />\n'
            "  </Packages>\n"
            "</Bundle>"
        )
        inner_buffer = io.BytesIO()
        with zipfile.ZipFile(inner_buffer, "w") as inner_archive:
            inner_archive.writestr("AppxManifest.xml", inner_manifest)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("AppxMetadata/AppxBundleManifest.xml", bundle_manifest)
            archive.writestr(f"{self.IDENTITY}_{version}_x64.msix", inner_buffer.getvalue())
        return buffer.getvalue()

    def dependency_bytes(self, version=None, architecture="x64"):
        version = version or self.DEPENDENCY_VERSION
        manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">\n'
            f'  <Identity Name="{self.DEPENDENCY}" Publisher="{self.PUBLISHER}" Version="{version}" ProcessorArchitecture="{architecture}" />\n'
            "</Package>"
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("AppxManifest.xml", manifest)
        return buffer.getvalue()

    def fixtures(self, version=None, dependency_version=None, catalog_hash=None, catalog_moniker=None):
        version = version or self.VERSION
        main_bytes = self.package_bytes(version, dependency_version)
        dependency_bytes = self.dependency_bytes(dependency_version)
        main_moniker = self.main_moniker(version)
        dependency_moniker = self.dependency_moniker(dependency_version)
        files = {
            main_moniker: main_bytes,
            dependency_moniker: dependency_bytes,
        }
        resolution = {
            "wuCategoryId": "20729fd0-dc58-4125-b374-faf14ca9675a",
            "main": {
                "version": version,
                "packageMoniker": main_moniker,
                "architecture": "neutral",
                "bundle": True,
                "packageType": "UAP",
                "updateId": "c9476078-d074-49e1-82bb-19afb40ac108",
                "revisionNumber": "1",
                "url": f"fixture://{main_moniker}",
            },
            "dependencies": [
                {
                    "version": dependency_version or self.DEPENDENCY_VERSION,
                    "packageMoniker": dependency_moniker,
                    "architecture": "x64",
                    "bundle": False,
                    "url": f"fixture://{dependency_moniker}",
                }
            ],
        }
        digest = hashlib.sha256(main_bytes).digest()
        catalog = {
            "title": "Muse from Meta",
            "publisherName": "Meta",
            "productId": self.PRODUCT_ID,
            "catalogVersion": version,
            "catalogPackageMoniker": catalog_moniker or main_moniker,
            "packageFormat": "MsixBundle",
            "packageFamilyName": "Facebook.Muse_8xx8rvfyw5nnt",
            "architectures": ["x64"],
            "maxDownloadSizeInBytes": len(main_bytes),
            "hashAlgorithm": "SHA256",
            "hash": catalog_hash if catalog_hash is not None else base64.b64encode(digest).decode("ascii"),
        }
        return files, resolution, catalog

    def pipeline(self, files, resolution, catalog, release_exists=False, expected_version="", release_tag=""):
        def resolve(*_args, **_kwargs):
            return resolution

        def download(url, destination, _label, attempts=1):
            moniker = url.removeprefix("fixture://")
            destination.write_bytes(files[moniker])
            return len(files[moniker])

        def sign(_path):
            return {
                "status": "Pkcs7Verified",
                "signerSubject": self.PUBLISHER,
                "signerIssuer": "CN=Microsoft Marketplace CA",
                "signerThumbprint": None,
                "signerNotBefore": None,
                "signerNotAfter": None,
                "timeStamperSubject": None,
                "trust": "fixture",
            }

        def lookup(_repo, _tag, _token):
            return release_exists

        return resolve, download, sign, lambda _product_id: dict(catalog), lookup

    def test_new_version_is_published_from_local_fixtures(self):
        files, resolution, catalog = self.fixtures()
        resolve, download, sign, catalog_lookup, release_lookup = self.pipeline(files, resolution, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            probe = probe_release.probe_release(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve,
                release_lookup=release_lookup,
            )
            self.assertTrue(probe["shouldRelease"])
            self.assertFalse(probe["releaseExists"])
            self.assertEqual(probe["version"], self.VERSION)
            summary = mirror_windows.mirror_packages(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                out_dir=root / "dist",
                release_tag=probe["releaseTag"],
                expected_version=probe["version"],
                attempts=1,
                resolve=resolve,
                download=download,
                sign=sign,
                catalog=catalog_lookup,
                sleep=lambda _seconds: None,
            )
            manifest = json.loads((root / "dist" / "release-manifest.json").read_text(encoding="utf-8"))
            checksums = (root / "dist" / "SHA256SUMS-windows.txt").read_text(encoding="utf-8")
        self.assertEqual(summary["version"], self.VERSION)
        self.assertEqual(summary["releaseTag"], f"muse-app-{self.VERSION}")
        self.assertEqual(summary["manifest"], "release-manifest.json")
        self.assertNotIn(str(root), json.dumps(summary))
        self.assertEqual(manifest["windows"]["version"], self.VERSION)
        self.assertTrue(manifest["storeCatalog"]["hashMatchesResolved"])
        self.assertIn(summary["bundleSha256"], checksums)
        self.assertEqual(manifest["windows"]["dependencies"][0]["version"], self.DEPENDENCY_VERSION)

    def test_failed_runtime_signature_does_not_publish(self):
        """A runtime whose signature did not pass must not become a release.

        The main package already stops on a status other than Valid or
        Pkcs7Verified. The runtime used to keep NotSigned and still write
        release-manifest.json.
        """
        files, resolution, catalog = self.fixtures()
        arm_moniker = self.dependency_moniker(architecture="arm64")
        files[arm_moniker] = self.dependency_bytes(architecture="arm64")
        resolution["dependencies"].append(
            {
                "version": self.DEPENDENCY_VERSION,
                "packageMoniker": arm_moniker,
                "architecture": "arm64",
                "bundle": False,
                "url": f"fixture://{arm_moniker}",
            }
        )
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(files, resolution, catalog)

        def sign_runtime_failed(path):
            record = sign(path)
            if "arm64" in Path(path).name:
                record["status"] = "NotSigned"
            return record

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir) / "dist"
            with self.assertRaisesRegex(RuntimeError, "arm64.*is not valid: NotSigned"):
                mirror_windows.mirror_packages(
                    product_id=self.PRODUCT_ID,
                    package_identity=self.IDENTITY,
                    out_dir=out_dir,
                    expected_version=self.VERSION,
                    attempts=1,
                    resolve=resolve,
                    download=download,
                    sign=sign_runtime_failed,
                    catalog=catalog_lookup,
                    sleep=lambda _seconds: None,
                )
            self.assertFalse((out_dir / "release-manifest.json").exists())

    def test_same_version_hash_change_is_published(self):
        files, resolution, catalog = self.fixtures()
        resolve, _download, _sign, catalog_lookup, release_lookup = self.pipeline(
            files, resolution, catalog, release_exists=True
        )
        published_digest = "a" * 64
        catalog_digest = hashlib.sha256(files[self.main_moniker()]).hexdigest()
        published = {"windows": {"sha256": published_digest, "source": {"updateId": resolution["main"]["updateId"]}}}

        def manifest_lookup(_repo, _tag, _token):
            return published

        probe = probe_release.probe_release(
            product_id=self.PRODUCT_ID,
            package_identity=self.IDENTITY,
            repo="Happiness-J/muse-app-mirror",
            resolve=resolve,
            release_lookup=release_lookup,
            manifest_lookup=manifest_lookup,
            catalog=catalog_lookup,
        )
        self.assertTrue(probe["shouldRelease"])
        self.assertTrue(probe["releaseExists"])
        self.assertEqual(probe["skipReason"], "")
        self.assertNotEqual(catalog_digest, published_digest)
        self.assertTrue(
            probe_release.same_version_package_changed(
                {"sha256": catalog_digest},
                {"windows": {"sha256": published_digest.upper(), "source": {"updateId": "same"}}},
            )
        )

    def test_same_version_update_id_rotation_with_same_hash_is_not_republished(self):
        files, resolution, catalog = self.fixtures()
        resolve, _download, _sign, catalog_lookup, release_lookup = self.pipeline(
            files, resolution, catalog, release_exists=True
        )
        digest = hashlib.sha256(files[self.main_moniker()]).hexdigest()
        published = {
            "windows": {
                "sha256": digest.upper(),
                "source": {"updateId": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"},
            }
        }

        def manifest_lookup(_repo, _tag, _token):
            return published

        probe = probe_release.probe_release(
            product_id=self.PRODUCT_ID,
            package_identity=self.IDENTITY,
            repo="Happiness-J/muse-app-mirror",
            resolve=resolve,
            release_lookup=release_lookup,
            manifest_lookup=manifest_lookup,
            catalog=catalog_lookup,
        )
        self.assertFalse(probe["shouldRelease"])
        self.assertEqual(probe["skipReason"], f"release muse-app-{self.VERSION} already exists")
        self.assertNotEqual(resolution["main"]["updateId"], published["windows"]["source"]["updateId"])
        self.assertIn("Microsoft.WindowsAppRuntime.2/x64", probe["runtimeVersions"])
        self.assertFalse(probe["runtimeChanged"])
        self.assertEqual(probe["runtimeChanges"], [])

    def test_same_version_without_recorded_hash_is_not_republished(self):
        files, resolution, catalog = self.fixtures()
        resolve, _download, _sign, catalog_lookup, release_lookup = self.pipeline(
            files, resolution, catalog, release_exists=True
        )

        def manifest_lookup(_repo, _tag, _token):
            return {"windows": {"source": {"updateId": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"}}}

        probe = probe_release.probe_release(
            product_id=self.PRODUCT_ID,
            package_identity=self.IDENTITY,
            repo="Happiness-J/muse-app-mirror",
            resolve=resolve,
            release_lookup=release_lookup,
            manifest_lookup=manifest_lookup,
            catalog=catalog_lookup,
        )
        self.assertFalse(probe["shouldRelease"])
        self.assertEqual(probe["skipReason"], f"release muse-app-{self.VERSION} already exists")
        digest = hashlib.sha256(files[self.main_moniker()]).hexdigest()
        self.assertFalse(
            probe_release.same_version_package_changed(
                {"sha256": digest, "updateId": "new-id"},
                {"windows": {"source": {"updateId": "old-id"}}},
            )
        )
        self.assertFalse(probe_release.same_version_package_changed({"sha256": digest}, None))
        self.assertFalse(probe_release.same_version_package_changed({}, {"windows": {"sha256": digest}}))
        self.assertFalse(probe_release.same_version_package_changed({"sha256": "not-a-digest"}, {"windows": {"sha256": digest}}))

        def broken_lookup(_repo, _tag, _token):
            return None

        skipped = probe_release.probe_release(
            product_id=self.PRODUCT_ID,
            package_identity=self.IDENTITY,
            repo="Happiness-J/muse-app-mirror",
            resolve=resolve,
            release_lookup=release_lookup,
            manifest_lookup=broken_lookup,
        )
        self.assertFalse(skipped["shouldRelease"])
        self.assertEqual(skipped["skipReason"], f"release muse-app-{self.VERSION} already exists")

    def test_probe_stops_when_release_assets_are_not_listed(self):
        """A release that does not list assets stops. It is not treated as unchanged."""
        files, resolution, catalog = self.fixtures()
        resolve, _download, _sign, _catalog_lookup, release_lookup = self.pipeline(
            files, resolution, catalog, release_exists=True
        )

        def manifest_lookup(_repo, _tag, _token):
            raise RuntimeError("GitHub release muse-app did not list its assets")

        with self.assertRaisesRegex(RuntimeError, "did not list its assets"):
            probe_release.probe_release(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve,
                release_lookup=release_lookup,
                manifest_lookup=manifest_lookup,
            )

    def test_published_version_is_skipped(self):
        """A published tag is skipped from fixtures. This must not call GitHub."""
        files, resolution, catalog = self.fixtures()
        resolve, _download, _sign, catalog_lookup, release_lookup = self.pipeline(
            files, resolution, catalog, release_exists=True
        )
        published_digest = hashlib.sha256(files[self.main_moniker()]).hexdigest()

        def manifest_lookup(_repo, _tag, _token):
            return {"windows": {"sha256": published_digest}}

        def refuse_network(*_args, **_kwargs):
            raise AssertionError("published-version skip must not open a network connection")

        with mock.patch.object(probe_release.urllib.request, "urlopen", refuse_network):
            probe = probe_release.probe_release(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve,
                release_lookup=release_lookup,
                manifest_lookup=manifest_lookup,
                catalog=catalog_lookup,
            )
        self.assertFalse(probe["shouldRelease"])
        self.assertTrue(probe["releaseExists"])
        self.assertEqual(probe["skipReason"], f"release muse-app-{self.VERSION} already exists")

    def test_release_api_fixtures_cover_published_missing_and_rate_limit(self):
        """Canned GitHub bodies cover skip, 404, and 403. None of them dial out."""
        seen = []
        published = {
            "assets": [
                {
                    "name": "release-manifest.json",
                    "state": "uploaded",
                    "browser_download_url": "https://example.test/release-manifest.json",
                }
            ]
        }
        manifest = {"windows": {"sha256": "ab" * 32}}

        def canned(request, timeout=30):
            seen.append(request.full_url)
            self.assertEqual(timeout, 30)
            self.assertEqual(request.get_method(), "GET")
            if request.full_url.startswith("https://example.test/"):
                code, payload = 200, manifest
            else:
                code, payload = canned.response
            raw = json.dumps(payload).encode("utf-8")
            if code != 200:
                error = urllib.error.HTTPError(
                    request.full_url, code, "error", hdrs=None, fp=io.BytesIO(raw)
                )
                original_read = error.read

                def read_and_close():
                    try:
                        return original_read()
                    finally:
                        error.close()

                error.read = read_and_close
                raise error

            class Response:
                status = 200

                def read(self_response):
                    return raw

                def __enter__(self_response):
                    return self_response

                def __exit__(self_response, *_args):
                    return False

            return Response()

        with mock.patch.object(probe_release.urllib.request, "urlopen", canned):
            canned.response = (200, published)
            self.assertTrue(probe_release.release_exists("example/mirror", "muse-app-1", None))
            canned.response = (200, {"assets": []})
            with self.assertRaisesRegex(RuntimeError, "has no assets"):
                probe_release.release_exists("example/mirror", "muse-app-1", None)
            canned.response = (
                200,
                {"assets": [{"name": "uploading-deadbeef-SHA256SUMS-windows.txt"}]},
            )
            with self.assertRaisesRegex(RuntimeError, "still uploading"):
                probe_release.release_exists("example/mirror", "muse-app-1", None)
            canned.response = (200, {"assets": ["release-manifest.json"]})
            with self.assertRaisesRegex(RuntimeError, "still uploading"):
                probe_release.release_exists("example/mirror", "muse-app-1", None)
            canned.response = (200, published)
            self.assertEqual(
                probe_release.release_manifest_asset("example/mirror", "muse-app-1", None),
                manifest,
            )
            canned.response = (404, {"message": "Not Found"})
            self.assertFalse(probe_release.release_exists("example/mirror", "muse-app-1", None))
            self.assertIsNone(probe_release.release_manifest_asset("example/mirror", "muse-app-1", None))
            canned.response = (403, {"message": "API rate limit exceeded"})
            with self.assertRaisesRegex(RuntimeError, "HTTP 403 API rate limit exceeded"):
                probe_release.release_exists("example/mirror", "muse-app-1", None)
            with self.assertRaisesRegex(RuntimeError, "HTTP 403 API rate limit exceeded"):
                probe_release.release_manifest_asset("example/mirror", "muse-app-1", None)
        self.assertTrue(seen)
        self.assertTrue(
            all(
                url.startswith("https://api.github.com/repos/example/") or url.startswith("https://example.test/")
                for url in seen
            )
        )
        self.assertFalse(any("Happiness-J" in url or "muse-app-mirror" in url for url in seen))

    def test_published_manifest_stops_when_content_length_is_short(self):
        """Content-Length is the body size. Extra bytes are not the manifest.

        The stand-in declares 2 bytes and then returns a longer JSON object
        from one read. Those extra bytes used to be kept and parsed.
        """
        published = {
            "assets": [
                {
                    "name": "release-manifest.json",
                    "browser_download_url": "https://example.test/release-manifest.json",
                }
            ]
        }
        extra = json.dumps({"windows": {"sha256": "ab" * 32}}).encode("utf-8")
        self.assertGreater(len(extra), 2)

        class ShortLength:
            status = 200
            headers = {"Content-Length": "2"}

            def __init__(self):
                self.sent = False

            def read(self, size=-1):
                if self.sent:
                    return b""
                self.sent = True
                return extra

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def canned(request, timeout=30):
            self.assertEqual(timeout, 30)
            if request.full_url.startswith("https://example.test/"):
                return ShortLength()

            raw_release = json.dumps(published).encode("utf-8")

            class Release:
                status = 200
                headers = {"Content-Length": str(len(raw_release))}
                sent = False

                def read(self, size=-1):
                    if self.sent:
                        return b""
                    self.sent = True
                    if size is None or size < 0:
                        return raw_release
                    return raw_release[:size]

                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    return False

            return Release()

        with mock.patch.object(probe_release.urllib.request, "urlopen", canned):
            self.assertIsNone(probe_release.release_manifest_asset("example/mirror", "muse-app-1", None))

        class Zero:
            headers = {"Content-Length": "0"}

            def read(self, size=-1):
                return b"x"

        self.assertEqual(probe_release.response_content_length(Zero()), 0)
        with self.assertRaisesRegex(RuntimeError, "expected 0 bytes"):
            probe_release.read_bounded(Zero(), 16)

        class NoLength:
            headers = {}

        self.assertIsNone(probe_release.response_content_length(NoLength()))

    def test_published_manifest_stops_after_one_oversized_chunk(self):
        """A published manifest larger than the cap is not a JSON object.

        The stand-in yields one byte past the cap and then fails if anything
        else is read. The lookup treats that as no readable manifest.
        """
        published = {
            "assets": [
                {
                    "name": "release-manifest.json",
                    "browser_download_url": "https://example.test/release-manifest.json",
                }
            ]
        }
        seen = {"manifest_reads": 0}

        class Bounded:
            status = 200

            def __init__(self):
                self.sent = 0

            def read(self, size=-1):
                if size is None or size < 0:
                    size = probe_release.MANIFEST_JSON_MAX_BYTES + 2
                if self.sent > probe_release.MANIFEST_JSON_MAX_BYTES:
                    raise AssertionError("oversized manifest was read past the cap")
                if self.sent == probe_release.MANIFEST_JSON_MAX_BYTES + 1:
                    return b""
                take = min(size, probe_release.MANIFEST_JSON_MAX_BYTES + 1 - self.sent)
                self.sent += take
                return b"{" * take

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def canned(request, timeout=30):
            self.assertEqual(timeout, 30)
            if request.full_url.startswith("https://example.test/"):
                seen["manifest_reads"] += 1
                return Bounded()

            raw_release = json.dumps(published).encode("utf-8")

            class Release:
                status = 200
                headers = {"Content-Length": str(len(raw_release))}
                sent = False

                def read(self, size=-1):
                    if self.sent:
                        return b""
                    self.sent = True
                    if size is None or size < 0:
                        return raw_release
                    return raw_release[:size]

                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    return False

            return Release()

        with mock.patch.object(probe_release.urllib.request, "urlopen", canned):
            self.assertIsNone(probe_release.release_manifest_asset("example/mirror", "muse-app-1", None))
        self.assertEqual(seen["manifest_reads"], 1)

    def test_probe_and_package_version_mismatch_stops(self):
        files, resolution, catalog = self.fixtures()
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(files, resolution, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(RuntimeError, "probe version 6.27.0.0"):
                mirror_windows.mirror_packages(
                    product_id=self.PRODUCT_ID,
                    package_identity=self.IDENTITY,
                    out_dir=Path(temp_dir) / "dist",
                    expected_version="6.27.0.0",
                    attempts=1,
                    resolve=resolve,
                    download=download,
                    sign=sign,
                    catalog=catalog_lookup,
                    sleep=lambda _seconds: None,
                )
            self.assertFalse((Path(temp_dir) / "dist" / "release-manifest.json").exists())

    def test_display_catalog_stops_when_the_body_is_over_one_mebibyte(self):
        """A catalog body past 1 MiB is not the Details document."""
        class Huge:
            headers = {}

            def read(self, size=-1):
                return b"{" + (b" " * (1024 * 1024))

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_huge(_request, timeout=30):
            return Huge()

        with mock.patch.object(mirror_windows.urllib.request, "urlopen", open_huge):
            with self.assertRaisesRegex(RuntimeError, "larger than 1048576 bytes"):
                mirror_windows.fetch_display_catalog("9PPFK9B2FP5M", attempts=1, sleep=lambda _seconds: None)

    def test_display_catalog_rejects_a_json_list(self):
        class Listed:
            headers = {"Content-Length": "2"}

            def read(self, size=-1):
                if getattr(self, "done", False):
                    return b""
                self.done = True
                return b"[]"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with mock.patch.object(mirror_windows.urllib.request, "urlopen", lambda *_args, **_kwargs: Listed()):
            with self.assertRaisesRegex(RuntimeError, "not a JSON object"):
                mirror_windows.fetch_display_catalog("9PPFK9B2FP5M", attempts=1, sleep=lambda _seconds: None)

    def test_lagging_catalog_still_publishes_without_hash_check(self):
        older = "6.27.0.0"
        files, resolution, catalog = self.fixtures(
            catalog_hash=base64.b64encode(b"!" * 32).decode("ascii"),
            catalog_moniker=self.main_moniker(older),
        )
        catalog["catalogVersion"] = older
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(files, resolution, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            summary = mirror_windows.mirror_packages(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                out_dir=root / "dist",
                expected_version=self.VERSION,
                attempts=1,
                resolve=resolve,
                download=download,
                sign=sign,
                catalog=catalog_lookup,
                sleep=lambda _seconds: None,
            )
            manifest = json.loads((root / "dist" / "release-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["version"], self.VERSION)
        self.assertEqual(manifest["windows"]["version"], self.VERSION)
        self.assertEqual(manifest["storeCatalog"]["catalogVersion"], older)
        self.assertFalse(manifest["storeCatalog"]["hashChecked"])
        self.assertIsNone(manifest["storeCatalog"]["hashMatchesResolved"])
        self.assertNotIn("hash", manifest["storeCatalog"])

    def test_failed_signature_is_downloaded_again(self):
        files, resolution, catalog = self.fixtures()
        calls = {"download": 0, "sign": 0}

        def resolve(*_args, **_kwargs):
            return json.loads(json.dumps(resolution))

        def download(url, destination, label, attempts=1):
            calls["download"] += 1
            payload = files[url.removeprefix("fixture://")]
            destination.write_bytes(payload)
            return len(payload)

        def sign(_path):
            calls["sign"] += 1
            if calls["sign"] == 1:
                raise RuntimeError("authenticode signature is not valid")
            return {
                "status": "Valid",
                "signerSubject": self.PUBLISHER,
                "signerIssuer": "CN=Microsoft Marketplace",
                "signerThumbprint": None,
                "signerNotBefore": None,
                "signerNotAfter": None,
                "timeStamperSubject": None,
                "trust": "fixture",
            }

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir) / "dist"
            summary = mirror_windows.mirror_packages(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                out_dir=out_dir,
                expected_version=self.VERSION,
                attempts=2,
                resolve=resolve,
                download=download,
                sign=sign,
                catalog=lambda _product_id: dict(catalog),
                sleep=lambda _seconds: None,
            )
            self.assertEqual(summary["version"], self.VERSION)
            self.assertFalse(list(out_dir.glob("*.part")))
        self.assertGreaterEqual(calls["download"], 2)
        self.assertGreaterEqual(calls["sign"], 2)

    def test_success_summary_does_not_print_a_local_absolute_path(self):
        """The printed mirror summary is a workflow log line, not a local path."""
        files, resolution, catalog = self.fixtures()
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(files, resolution, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            out_dir = root / "dist" / "windows"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                summary = mirror_windows.mirror_packages(
                    product_id=self.PRODUCT_ID,
                    package_identity=self.IDENTITY,
                    out_dir=out_dir,
                    expected_version=self.VERSION,
                    attempts=1,
                    resolve=resolve,
                    download=download,
                    sign=sign,
                    catalog=catalog_lookup,
                    sleep=lambda _seconds: None,
                )
            printed = stdout.getvalue()
        self.assertEqual(summary["manifest"], "release-manifest.json")
        self.assertNotIn(str(out_dir.resolve()), printed)
        self.assertNotIn(str(root.resolve()), printed)
        self.assertNotRegex(printed, r"[A-Za-z]:\\|/(?:home|Users|tmp|var)/")

    def test_catalog_hash_mismatch_stops(self):
        files, resolution, catalog = self.fixtures(catalog_hash=base64.b64encode(b"\x11" * 32).decode("ascii"))
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(files, resolution, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(RuntimeError, "does not match DisplayCatalog hash"):
                mirror_windows.mirror_packages(
                    product_id=self.PRODUCT_ID,
                    package_identity=self.IDENTITY,
                    out_dir=Path(temp_dir) / "dist",
                    expected_version=self.VERSION,
                    attempts=1,
                    resolve=resolve,
                    download=download,
                    sign=sign,
                    catalog=catalog_lookup,
                    sleep=lambda _seconds: None,
                )
            self.assertFalse((Path(temp_dir) / "dist" / "release-manifest.json").exists())

    def test_runtime_2_8_with_short_version_is_published(self):
        files, resolution, catalog = self.fixtures(dependency_version="2.8.0.0")
        main_bytes = self.package_bytes(dependency_version="2.8.0.0", dependency_min_version="2.8")
        files[self.main_moniker()] = main_bytes
        catalog["hash"] = base64.b64encode(hashlib.sha256(main_bytes).digest()).decode("ascii")
        catalog["maxDownloadSizeInBytes"] = len(main_bytes)
        resolve, download, sign, catalog_lookup, release_lookup = self.pipeline(files, resolution, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            probe = probe_release.probe_release(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                repo="Happiness-J/muse-app-mirror",
                resolve=resolve,
                release_lookup=release_lookup,
            )
            summary = mirror_windows.mirror_packages(
                product_id=self.PRODUCT_ID,
                package_identity=self.IDENTITY,
                out_dir=root / "dist",
                release_tag=probe["releaseTag"],
                expected_version=probe["version"],
                attempts=1,
                resolve=resolve,
                download=download,
                sign=sign,
                catalog=catalog_lookup,
                sleep=lambda _seconds: None,
            )
            manifest = json.loads((root / "dist" / "release-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["version"], self.VERSION)
        self.assertEqual(manifest["windows"]["dependencies"][0]["version"], "2.8.0.0")
        declared = manifest["windows"]["declaredDependencies"][0]
        self.assertEqual(declared["minVersion"], "2.8")
        self.assertEqual(declared["name"], self.DEPENDENCY)

    def test_missing_and_older_dependency_stop(self):
        files, resolution, catalog = self.fixtures()
        missing = json.loads(json.dumps(resolution))
        missing["dependencies"] = []
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(files, missing, catalog)
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(RuntimeError, "missing required dependency"):
                mirror_windows.mirror_packages(
                    product_id=self.PRODUCT_ID,
                    package_identity=self.IDENTITY,
                    out_dir=Path(temp_dir) / "dist",
                    expected_version=self.VERSION,
                    attempts=1,
                    resolve=resolve,
                    download=download,
                    sign=sign,
                    catalog=catalog_lookup,
                    sleep=lambda _seconds: None,
                )

        older_files, older_resolution, older_catalog = self.fixtures(dependency_version="2.4.0.0")
        resolve, download, sign, catalog_lookup, _lookup = self.pipeline(
            older_files, older_resolution, older_catalog
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(RuntimeError, "missing required dependency"):
                mirror_windows.mirror_packages(
                    product_id=self.PRODUCT_ID,
                    package_identity=self.IDENTITY,
                    out_dir=Path(temp_dir) / "dist",
                    expected_version=self.VERSION,
                    attempts=1,
                    resolve=resolve,
                    download=download,
                    sign=sign,
                    catalog=catalog_lookup,
                    sleep=lambda _seconds: None,
                )


class LandingPageStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        cls.script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")

    def test_structured_data_names_the_unofficial_mirror(self):
        block = self.page.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
        data = json.loads(block)
        self.assertEqual(data["@context"], "https://schema.org")
        self.assertEqual(data["@type"], "SoftwareApplication")
        self.assertEqual(data["name"], "Muse App Mirror")
        self.assertEqual(data["operatingSystem"], "Windows")
        self.assertEqual(data["url"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(
            data["downloadUrl"],
            "https://github.com/Happiness-J/muse-app-mirror/releases/latest",
        )
        self.assertEqual(data["fileFormat"], ".msixbundle")
        self.assertIn("Not affiliated with Meta or Microsoft", data["description"])
        self.assertIn("Muse Windows 下载与安装", data["description"])
        self.assertIn("不是微软商店入口", data["description"])
        self.assertNotIn("官方下载", data["description"])
        self.assertIn("非官方镜像", data["description"])
        self.assertIn("One Windows PowerShell command installs it.", data["description"])
        self.assertIn("一条 Windows PowerShell 命令安装官方包。", data["description"])
        self.assertEqual(data["inLanguage"], ["zh-CN", "en"])
        self.assertEqual(data["image"], "https://happiness-j.github.io/muse-app-mirror/og.png")
        self.assertNotIn("softwareVersion", data)
        self.assertNotIn("fileSize", data)
        self.assertNotIn("6.39.200.0", block)
        self.assertNotIn("222738263", block)
        self.assertEqual(data["publisher"]["@type"], "Organization")
        self.assertEqual(data["publisher"]["name"], "muse-app-mirror (unofficial)")
        self.assertEqual(data["publisher"]["url"], "https://github.com/Happiness-J/muse-app-mirror")
        self.assertNotIn("Meta", data["publisher"]["name"])
        self.assertTrue(data["isAccessibleForFree"])
        self.assertEqual(data["offers"]["price"], "0")
        self.assertLess(self.page.index("application/ld+json"), self.page.index("<body"))
        canonical = self.page.split('rel="canonical" href="', 1)[1].split('"', 1)[0]
        self.assertIn('hreflang="zh-CN" href="' + canonical + '"', self.page)
        self.assertIn('hreflang="en" href="' + canonical + '?lang=en"', self.page)
        self.assertIn('hreflang="x-default" href="' + canonical + '"', self.page)
        self.assertIn("function languageFromLocation()", self.script)
        self.assertIn('(?:^|[?&])lang=(en|zh)(?:&|$)', self.script)
        bind = self.script.split("function bindLanguage()", 1)[1].split("function showLoadError", 1)[0]
        self.assertLess(bind.index("languageFromLocation()"), bind.index('getItem("muse-mirror-lang")'))
        self.assertIn("lang = fromLink", bind)
        self.assertIn('hourCycle: "h23"', self.script.split("function formatDate", 1)[1].split("function createAssetLink", 1)[0])
        structured = self.script.split("function setStructuredVersion", 1)[1].split("function fillList", 1)[0]
        self.assertIn('script[type="application/ld+json"]', structured)
        self.assertIn('data["@type"] !== "SoftwareApplication"', structured)
        self.assertIn("data.softwareVersion = version", structured)
        self.assertIn("data.fileSize = String(byteSize)", structured)
        self.assertIn('data.inLanguage = ["zh-CN", "en"]', structured)
        self.assertIn('data.image = "https://happiness-j.github.io/muse-app-mirror/og.png"', structured)
        self.assertLess(structured.index("data.inLanguage"), structured.index("data.image"))
        self.assertIn("delete data.fileSize", structured)
        self.assertIn("delete data.softwareVersion", structured)
        self.assertIn("if (downloadUrl(packageUrl)) data.downloadUrl = packageUrl", structured)
        self.assertLess(structured.index("data.softwareVersion = version"), structured.index("data.downloadUrl = packageUrl"))
        self.assertLess(structured.index('version === "unknown"'), structured.index("delete data.softwareVersion"))
        self.assertLess(structured.index("delete data.softwareVersion"), structured.index("delete data.fileSize"))
        self.assertIn("setStructuredVersion(version, mainAsset && positiveSize(mainAsset.size) ? mainAsset.size : 0)", self.script.split("function renderRelease", 1)[1].split("function setStructuredVersion", 1)[0])
        failed = self.script.split("function showLoadError", 1)[1].split("function load()", 1)[0]
        self.assertIn('setStructuredVersion("")', failed)
        self.assertLess(failed.index("loadingFailed"), failed.index('setStructuredVersion("")'))
        self.assertLess(failed.index("if (!showedAgain)"), failed.index('setStructuredVersion("")'))
        bundled = self.script.split("function showBundledRelease", 1)[1].split("function showLoadError", 1)[0]
        self.assertIn("setStructuredVersion(version, release.size, url)", bundled)


    def test_sitemap_names_the_download_page_and_its_last_change(self):
        sitemap = (ROOT / "web" / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("<loc>https://happiness-j.github.io/muse-app-mirror/</loc>", sitemap)
        self.assertIn("<lastmod>2026-12-31</lastmod>", sitemap)
        self.assertNotIn("<lastmod>2026-12-30</lastmod>", sitemap)
        self.assertIn("先二选一：点下面的下载钮直接下安装包，或复制那一行 PowerShell 命令，贴进 Windows PowerShell 回车。", self.page)
        robots = (ROOT / "web" / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Sitemap: https://happiness-j.github.io/muse-app-mirror/sitemap.xml", robots)
        self.assertIn('name="robots" content="index, follow, max-image-preview:large"', self.page)
        self.assertNotIn("noindex", (self.page + robots).lower())
        missing = (ROOT / "web" / "404.html").read_text(encoding="utf-8")
        self.assertIn("<title>找不到这一页 · Muse App Mirror</title>", missing)
        self.assertIn('name="description" content="这个地址不在 Muse Windows 下载页上。回到非官方镜像首页再安装。手机和平板不能装。"', missing)
        self.assertIn("document.querySelector('meta[name=\"description\"]')", missing)
        self.assertIn("This address is not on the Muse Windows download page. Go back to the unofficial mirror to install. A phone or tablet cannot.", missing)
        self.assertIn('name="robots" content="noindex"', missing)
        self.assertIn('href="./"', missing)
        self.assertIn("回到下载页", missing)
        self.assertIn("This address is not on the download page.", missing)
        self.assertIn("手机和平板不能装", missing)
        self.assertNotIn("app.js", missing)
        self.assertIn('id="back-to-download"', missing)
        self.assertIn("theme=(dark|light)", missing)
        self.assertIn("lang=(en|zh)", missing)
        css_hash = hashlib.sha256((ROOT / "web" / "styles.css").read_bytes()).hexdigest()[:12]
        self.assertIn(f"./styles.css?v={css_hash}", missing)
        self.assertIn(f"./styles.css?v={css_hash}", self.page)
        self.assertNotIn("noindex", self.page.lower())

    def test_version_digits_keep_the_version_in_the_accessible_name(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = self.script
        start = page.rfind("  bindTheme();")
        page = page[:start] + (
            "  window.__renderRelease = renderRelease;\n"
            "  bindTheme();\n"
            "  bindHashCopy();\n"
            "  bindLanguage();\n"
            "})();\n"
        )
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M606_PAGE, "utf8");
function element(id) {
  const node = {
    id: id,
    nodeType: 1,
    hidden: false,
    _text: "",
    childNodes: [],
    attributes: {},
    className: "",
    dataset: {},
    listeners: {},
    set textContent(value) {
      this._text = String(value);
      this.childNodes = [{ nodeType: 3, textContent: this._text }];
    },
    get textContent() {
      if (this.childNodes.length) return this.childNodes.map((child) => child.textContent || "").join("");
      return this._text || "";
    },
    appendChild(child) {
      this.childNodes.push(child);
      this._text = "";
      return child;
    },
    removeChild(child) {
      this.childNodes = this.childNodes.filter((item) => item !== child);
      return child;
    },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    addEventListener() {},
    classList: {
      add() {},
      remove() {},
      contains() { return false; }
    }
  };
  Object.defineProperty(node, "id", {
    get() { return this._id || ""; },
    set(value) { this._id = String(value); elements[this._id] = this; }
  });
  Object.defineProperty(node, "firstChild", { get() { return node.childNodes[0] || null; } });
  Object.defineProperty(node, "children", {
    get() {
      const kids = this.childNodes.filter((child) => child && child.nodeType === 1);
      kids.item = (index) => kids[index] || null;
      return kids;
    }
  });
  return node;
}
const elements = {};
function make(id) {
  elements[id] = element(id);
  return elements[id];
}
["release-meta","status","main-download","main-download-label","main-download-meta","dependencies","verification-links","release-page-link","hash-value","verify-command","copy-hash","lang-zh","lang-en","probe-time","theme-toggle","hero-title","hero-lead","phone-note","command-label","command-note","copy-command","steps-title","step-1-body","step-2-body","step-3-body","fail-line","verify-title","verify-line"].forEach(make);
const document = {
  getElementById(id) { return elements[id] || null; },
  createElement(tag) {
    const node = element("");
    node.tagName = String(tag);
    node.nodeName = String(tag);
    const original = node.setAttribute.bind(node);
    node.setAttribute = function (name, value) {
      original(name, value);
      if (name === "id") elements[value] = node;
    };
    return node;
  },
  createTextNode(text) { return { nodeType: 3, textContent: String(text) }; },
  createDocumentFragment() { return element("fragment"); },
  documentElement: { lang: "zh-CN", setAttribute() {}, getAttribute() { return null; }, hasAttribute() { return false; }, removeAttribute() {} },
  querySelector() { return { setAttribute() {}, getAttribute() { return ""; } }; },
  querySelectorAll() { return []; }
};
const windowObject = {
  MUSE_MIRROR_CONFIG: { repo: "fixture/mirror" },
  location: { hostname: "example.test", pathname: "/", search: "", hash: "" },
  localStorage: { getItem() { return ""; }, setItem() {} },
  navigator: { language: "zh-CN" },
  matchMedia() { return { matches: false }; },
  setTimeout() { return 0; },
  addEventListener() {}
};
windowObject.window = windowObject;
const context = vm.createContext({ window: windowObject, document: document, console: console });
vm.runInContext(pageSource, context, { filename: "app.js" });
windowObject.__renderRelease("fixture/mirror", {
  tag_name: "muse-app-7.19.0.0",
  published_at: "2026-12-25T03:05:00Z",
  assets: [{ name: "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", size: 227714195, browser_download_url: "https://example.test/muse.msixbundle" }]
});
const meta = elements["release-meta"];
const host = elements["version-digits"];
process.stdout.write(JSON.stringify({
  label: meta.getAttribute("aria-label"),
  hidden: host.hidden,
  ariaHidden: host.getAttribute("aria-hidden"),
  digits: host.textContent
}));
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M606_PAGE"] = str(page_path)
            completed = subprocess.run(
                [node, str(harness_path)],
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        painted = json.loads(completed.stdout)
        self.assertEqual(painted["digits"], "7.19.0.0")
        self.assertFalse(painted["hidden"])
        self.assertIsNone(painted["ariaHidden"])
        self.assertIn("7.19.0.0", painted["label"])
        self.assertIn("版本", painted["label"])

    def test_version_line_reads_number_flow_values_when_text_is_empty(self):
        naming = self.script.split("function versionLineName", 1)[1].split("function writeVersionLine", 1)[0]
        self.assertIn("shadowRoot", naming)
        self.assertIn(".digit__num", naming)
        self.assertIn("node.value", naming)
        self.assertIn('!== "number-flow"', naming)
        self.assertIn("Array.prototype.forEach.call(host.children || []", naming)
        self.assertLess(naming.index("host.textContent"), naming.index("node.value"))
        paint = self.script.split("function paintVersionDigits", 1)[1].split("function inferRepo", 1)[0]
        replay = self.script.split("function replayVersionDigits", 1)[1].split("if (window.MuseMotion)", 1)[0]
        self.assertIn("Array.prototype.forEach.call(host.children || []", paint)
        self.assertIn("Array.prototype.forEach.call(host.children || []", replay)
        self.assertNotIn("(host.children || []).forEach", paint)
        self.assertNotIn("(host.children || []).forEach", replay)
        reduced = "prefersReducedMotion && window.MuseNumberFlow.prefersReducedMotion.matches"
        self.assertEqual(paint.count(reduced), 2)
        replay_path = paint.split("if (existing.length === 4)", 1)[1].split("while (host.firstChild)", 1)[0]
        self.assertIn(reduced, replay_path)
        self.assertLess(replay_path.index(reduced), replay_path.index("typeof node.update"))
        create_path = paint.split("while (host.firstChild)", 1)[1]
        self.assertIn(reduced, create_path)
        self.assertLess(create_path.index(reduced), create_path.index("typeof node.update"))
        motion = self.script.split("function bootLandingMotion", 1)[1].split("function replayVersionDigits", 1)[0]
        self.assertIn('matchMedia("(prefers-reduced-motion: reduce)")', motion)
        self.assertIn("prefersReducedMotion.matches) return", motion)
        self.assertLess(motion.index("prefers-reduced-motion: reduce"), motion.index("motion.animate(hero"))
        self.assertLess(motion.index("prefersReducedMotion.matches) return"), motion.index("motion.animate(hero"))

    def test_replay_reads_number_flow_value_before_clearing_digits(self):
        replay = self.script.split("function replayVersionDigits", 1)[1].split("if (window.MuseMotion)", 1)[0]
        reader = self.script.split("function numberFlowPart", 1)[1].split("function replayVersionDigits", 1)[0]
        self.assertIn("shadowRoot", reader)
        self.assertIn(".digit__num", reader)
        self.assertIn("node.value", reader)
        self.assertLess(reader.index("shadowRoot"), reader.index("node.value"))
        self.assertIn("numberFlowPart(node)", replay)
        self.assertNotIn("node.textContent || node.value", replay)
        self.assertLess(replay.index('/^(\\d+)\\.(\\d+)\\.(\\d+)\\.(\\d+)$/'), replay.index('host.textContent = ""'))

    def test_faq_is_readable_without_javascript(self):
        self.assertLess(self.page.index('id="faq"'), self.page.index("app.js?"))
        self.assertEqual(self.page.count("<details"), 6)
        self.assertIn('id="faq-uninstall"', self.page)
        self.assertIn("怎么卸载", self.page)
        self.assertIn("Get-AppxPackage Facebook.Muse | Remove-AppxPackage", self.page)
        self.assertIn("不要卸 Windows App Runtime", self.page)
        self.assertIn("卸完要再装，把上面那一整行再贴一次。脚本发现这个账户没有 Muse，会写出 Installing，退出码是 0。", self.page)
        self.assertIn("To install it again after that, paste the same whole line again. The script sees that this account has no Muse, prints Installing, and the exit code is 0.", self.script)
        app_digest = hashlib.sha256((ROOT / "web" / "app.js").read_bytes()).hexdigest()[:12]
        self.assertIn(f'src="./app.js?v={app_digest}"', self.page)
        boot_at = self.page.index('src="./vendor/boot.mjs?')
        boot = self.page[self.page.rfind("<script", 0, boot_at):self.page.index(">", boot_at)]
        self.assertIn(" defer", boot)
        self.assertLess(self.page.index('src="./vendor/boot.mjs?'), self.page.index('src="./config.js?'))
        self.assertLess(self.page.index('src="./config.js?'), self.page.index('src="./app.js?'))
        self.assertIn("本项目与 Meta、Microsoft 无关联", self.page)
        self.assertNotIn("Not enough free disk space", self.page)
        self.assertNotIn("拒绝写入", self.page)
        self.assertNotIn("This PC is 32-bit (x86)", self.page)
        self.assertNotIn("feature-icon", self.page)
        self.assertNotIn('id="guide-errors"', self.page)
        self.assertIn("失败时脚本会打印原因和下一步。", self.page)
        self.assertNotIn("第一次安装，照着做", self.page)

    def test_download_and_command_work_before_javascript(self):
        hero = self.page.split('id="main-download"', 1)[1].split("</a>", 1)[0]
        self.assertIn('href="https://github.com/Happiness-J/muse-app-mirror/releases/latest"', hero)
        self.assertNotIn('href="#"', hero)
        self.assertIn("is-pending", hero)
        self.assertIn('aria-busy="true"', hero)
        self.assertIn("正在读取这一版", hero)
        version_line = self.page.split('id="release-meta"', 1)[1].split("</p>", 1)[0]
        self.assertIn("没有脚本时，下面这一钮打开最新 Release。", version_line)
        self.assertNotIn("正在读取版本", version_line)
        self.assertIn('id="version-digits"', version_line)
        self.assertIn("aria-hidden", version_line)
        paint = self.script.split("function paintVersionDigits", 1)[1].split("function inferRepo", 1)[0]
        self.assertIn('host.removeAttribute("aria-hidden")', paint)
        self.assertIn('meta.setAttribute("aria-label", name)', paint)
        self.assertNotIn('setAttribute("aria-hidden", parts ? "true" : "true")', paint)
        for asset_name in ("styles.css", "app.js", "config.js"):
            digest = hashlib.sha256((ROOT / "web" / asset_name).read_bytes()).hexdigest()[:12]
            self.assertIn(f"{asset_name}?v={digest}", self.page)
        release = self.page.split('id="release-page-link"', 1)[1].split(">", 1)[0]
        self.assertIn('href="https://github.com/Happiness-J/muse-app-mirror/releases/latest"', release)
        self.assertIn('href="https://github.com/Happiness-J/muse-app-mirror"', self.page.split('id="repo-link"', 1)[1].split(">", 1)[0])
        self.assertIn('href="https://github.com/Happiness-J/muse-app-mirror"', self.page.split('id="repo-link-footer"', 1)[1].split(">", 1)[0])
        sitemap_link = self.page.split('id="sitemap-link"', 1)[1].split("</a>", 1)[0]
        self.assertIn('href="./sitemap.xml"', sitemap_link)
        self.assertIn(">站点地图</a>", sitemap_link + "</a>")
        self.assertLess(self.page.index('id="sitemap-link"'), self.page.index('id="official-link"'))
        self.assertIn('textOf("sitemap-link", strings.sitemap)', self.script)
        self.assertIn('sitemap: "Sitemap"', self.script)
        command = self.page.split('id="install-command"', 1)[1].split("</code>", 1)[0]
        self.assertIn("releases/<wbr>latest/<wbr>download/<wbr>Install-Muse.ps1", command)
        self.assertIn("-Online", command)
        self.assertIn("Without a script, this button opens the latest Release.", self.script)
        self.assertIn("读到版本后，这一钮换成这一版主包。", self.page)
        self.assertEqual(self.script.count("Reading this version"), 1)
        render = self.script.split("function renderRelease", 1)[1].split("function setStructuredVersion", 1)[0]
        self.assertIn("missingBundleMeta", render)
        self.assertIn("function clearPackageIdentity()", self.script)
        show = self.script.split("function showLoadError", 1)[1].split("function loadProbeTime", 1)[0]
        self.assertIn("loadingFailed", show)
        self.assertIn("The download button uses the last version saved in this page.", self.script)
        self.assertIn("下载钮改用页面记下的最近一版。", self.script)
        failed_status = self.script.split("function showLoadError", 1)[1].split("function loadProbeTime", 1)[0]
        self.assertLess(failed_status.index("var showedAgain = showBundledRelease(failure.repo)"), failed_status.index("if (showedAgain)"))
        self.assertLess(failed_status.index("bundledRelease.version"), failed_status.index("fetchFail"))
        self.assertIn("status.appendChild(document.createTextNode(t().loadingFailed))", failed_status)
        self.assertNotIn("The download button still opens the latest Release.", self.script)
        self.assertNotIn("下载钮仍打开最新 Release", self.script)
        self.assertIn('status.removeAttribute("hidden")', show)
        self.assertIn("clearPackageIdentity()", show)
        self.assertIn("/releases/latest", show)
        verify = self.page.split('id="verify-command"', 1)[1].split("</code>", 1)[0]
        self.assertIn("(Get-FileHash -Algorithm SHA256", verify)
        self.assertIn(".Hash.ToLowerInvariant()", verify)
        self.assertIn("'.\\<主包文件名>.msixbundle'", verify)
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        self.assertIn('id="lang-en-static" class="no-js-choice" href="./?lang=en"', self.page)
        self.assertIn('id="lang-zh-static" class="no-js-choice" href="./?lang=zh"', self.page)
        self.assertIn('id="theme-dark-static" class="no-js-choice" href="#theme-dark"', self.page)
        self.assertIn('id="theme-light-static" class="no-js-choice" href="#theme-light"', self.page)
        self.assertIn('id="theme-dark" hidden', self.page)
        self.assertIn('id="theme-light" hidden', self.page)
        self.assertIn('html:has(#theme-dark:target)', css)
        self.assertIn('html:has(#theme-light:target)', css)
        self.assertLess(self.page.index('id="lang-en-static"'), self.page.index('src="./app.js?'))
        self.assertIn("html.js .no-js-choice { display: none; }", css)
        self.assertIn("html:not(.js) #theme-toggle { display: none; }", css)
        self.assertIn('document.documentElement.classList.add("js")', self.script)
        self.assertIn("页首的中文、English、深色、浅色是普通链接，不用脚本。", self.page)
        self.assertIn("At the top, 中文, English, 深色, and 浅色 are ordinary links and need no script.", self.script)
        verify_css = css.split(".verify pre code", 1)[1].split("}", 1)[0]
        self.assertIn("white-space: pre-wrap", verify_css)
        self.assertIn("overflow-wrap: anywhere", verify_css)
        self.assertNotIn("pre-line", verify_css)
        command_css = css.split("pre code {", 1)[1].split("}", 1)[0]
        self.assertIn("white-space: pre-wrap", command_css)
        self.assertIn("overflow-wrap: anywhere", command_css)
        self.assertEqual(verify.count("Get-AuthenticodeSignature"), 1)
        self.assertIn("| Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate", verify)
        self.assertIn("第二行用 Format-List，Status 应为 Valid，StatusMessage 应为 Signature verified.，签发者 CN 是 Microsoft Marketplace CA（后面是结尾、逗号或空格，CAB 不算）。", self.page)
        self.assertIn("不要关掉证书检查。对不上就不要安装。", self.page)
        self.assertIn("叶子的 Not After 早于今天，有时间戳且 Status 仍是 Valid 时，签名仍然有效", self.page)
        self.assertNotIn("签名状态应为 Valid", self.page)
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("| Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate", script)
        self.assertIn("The second line uses Format-List. Status should be Valid, StatusMessage should be Signature verified., and the issuer CN is Microsoft Marketplace CA (then the end, a comma, or a space; CAB does not count).", script)
        self.assertIn("Do not turn certificate checking off. If it does not match, do not install.", script)
        self.assertIn("A leaf Not After before today, with a timestamp and Status still Valid, means the signature is still good.", script)
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("叶子的 `[Not After]` 早于今天，有时间戳且 `Status` 仍是 Valid 时，签名仍然有效。", readme_zh)
        self.assertIn("A leaf `[Not After]` before today, with a timestamp and `Status` still Valid, means the signature is still good.", readme_en)
        self.assertNotIn("第一次安装，照着做", self.page)
        self.assertNotIn('id="more-guide"', self.page)
        self.assertNotIn("常见报错", self.page)

    def test_scripted_faq_names_disk_permission_and_architecture(self):
        for question in ("怎么更新", "怎么卸载", "手机能装吗", "这是微软商店吗", "没有 JavaScript 呢"):
            self.assertEqual(self.page.count(question), 1)
        self.assertLessEqual(self.page.count("<details"), 6)
        self.assertIn('id="faq-update"', self.page)
        self.assertIn("已经装过时，再贴上面同一条命令", self.page)
        self.assertIn("How to update", self.script)
        self.assertIn("It follows the latest release.", self.script)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("已经装过时，再贴上面同一条命令，回车。它跟最新版。", readme)
        self.assertIn("If Muse is already installed, paste the same command above and press Enter. It follows the latest release.", readme_en)
        self.assertEqual(readme.count("下一行和刚装完相同：普通窗口是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`"), 1)
        self.assertEqual(readme_en.count("The next line is the same as a fresh install: a normal window says `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`"), 1)
        self.assertEqual(readme.count("普通窗口成功时有 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`"), 1)
        self.assertEqual(readme_en.count("A normal window includes `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`"), 1)
        self.assertIn("卸完要再装，把上面那一整行再贴一次。脚本发现这个账户没有 Muse，会写出 `Installing`，退出码是 0。", readme)
        self.assertIn("To install it again after that, paste the same whole line again. The script sees that this account has no Muse, prints `Installing`, and the exit code is 0.", readme_en)
        self.assertIn("失败时脚本会打印原因和下一步。", self.page)
        self.assertIn("On failure the script prints the reason and the next step.", self.script)
        self.assertNotIn("Not enough free disk space", self.page + self.script)
        self.assertNotIn("This PC is 32-bit", self.page + self.script)
        self.assertIn("Get-AppxPackage Facebook.Muse | Remove-AppxPackage", self.page)
        self.assertIn("Do not remove Windows App Runtime", self.script)
        self.assertIn("不是微软商店入口", self.page)
        store = self.page.split('id="faq-3-a"', 1)[1].split("</p>", 1)[0]
        self.assertIn('id="nav-store"', store)
        self.assertIn("https://apps.microsoft.com/detail/9PPFK9B2FP5M", store)
        self.assertIn("faq3aBefore", self.script)
        self.assertIn('store.id = "nav-store"', self.script)
        self.assertNotIn('textOf("faq-3-a", strings.faq3a)', self.script)
        store_render = self.script.split('var faqStore = byId("faq-3-a");', 1)[1].split('textOf("faq-4-q"', 1)[0]
        self.assertIn("document.activeElement === storeLink", store_render)
        self.assertLess(store_render.index("faqStore.appendChild(store)"), store_render.index("store.focus()"))

    def test_print_keeps_the_install_command_and_hides_screen_controls(self):
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        self.assertEqual(css.count("@media print"), 2)
        printed = css.split("@media print", 1)[1]
        self.assertIn("#copy-command", printed)
        self.assertIn("display: none", printed)
        command = self.page.split('id="install-command"', 1)[1].split("</code>", 1)[0]
        self.assertIn("releases/<wbr>latest/<wbr>download/<wbr>Install-Muse.ps1", command)
        self.assertTrue(command.strip().endswith("-Online"))
        self.assertIn("function fillWrapped(", self.script)
        copy_fn = self.script.split("function copyText", 1)[1].split("function bindHashCopy", 1)[0]
        self.assertIn('area.style.left = "0"', copy_fn)
        self.assertNotIn("area.focus()", copy_fn)

    def test_manual_download_summary_meets_the_tap_target(self):
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        marker = ".fold summary {\n  font-weight: 650;\n  display: flex;"
        self.assertIn(marker, css)
        summary = css.split(marker, 1)[1].split("}", 1)[0]
        self.assertIn("min-height: 44px", summary)
        self.assertIn("display: flex", marker)
        self.assertIn('id="manual-summary"', self.page)
        closed = "details:not([open]) > :not(summary) { display: none; }"
        self.assertEqual(css.count(closed), 1)
        self.assertLess(css.index(marker), css.index(closed))

    def test_operations_records_the_normal_window_success_line(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M771（2027-01-01，普通用户成功句补上按 Windows 键打开）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("2026-12-31T22:17:09Z", section)
        self.assertIn("Press the Windows key, type Muse, and press Enter.", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        full = "Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter."
        admin = "Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter."
        self.assertEqual(readme.count(full), 2)
        self.assertEqual(readme_en.count(full), 2)
        self.assertEqual(readme.count(admin), 2)
        self.assertEqual(readme_en.count(admin), 2)

    def test_operations_records_the_closed_details_focus(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M690（2026-12-31，合上的详情不再露出里面的链接）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-30T20:47:06Z", section)
        self.assertIn("details:not([open]) > :not(summary)", section)
        self.assertIn("#manual-release", section)
        self.assertIn("#nav-store", section)
        self.assertIn("display: flex", section)
        self.assertIn("免责声明原文", section)
        self.assertIn("`number-flow`", section)
        self.assertIn("`motion`", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_version_digit_collection(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M703（2026-12-31，版本数字不再因为 HTMLCollection 画不出来）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T02:36:11Z", section)
        self.assertIn("HTMLCollection", section)
        self.assertIn("Array.prototype.forEach.call", section)
        self.assertIn("免责声明原文", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_visible_version_name(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M719（2026-12-31，版本行的无障碍名称读到可见数字）", 1)[1]
        self.assertIn("2026-12-31T04:53:19Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("digit__num", section)
        self.assertIn("9e9ebb81a234", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_system_theme_label(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M720（2026-12-31，未手动选主题时系统切换会改按钮）", 1)[1]
        self.assertIn("API rate limit exceeded", section)
        self.assertIn("1798695111", section)
        self.assertIn("prefers-color-scheme", section)
        self.assertIn("aria-pressed", section)
        self.assertIn("ac5f5cd25004", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_large_text_remeasures_the_sticky_header_before_anchor_scroll(self):
        """200% text on a phone wraps the header; scroll padding must follow that height."""
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        self.assertIn("scroll-padding-top: var(--header-offset)", css)
        self.assertIn("--header-offset: 68px", css)
        place = self.script.split("var placeSkipLink = placeHeaderOffset = function () {", 1)[1].split("skipLink.addEventListener", 1)[0]
        self.assertIn('setProperty("--header-offset"', place)
        self.assertIn("header.getBoundingClientRect().height", place)
        self.assertIn('addEventListener("resize", placeSkipLink)', place)
        self.assertIn('document.fonts.addEventListener("loadingdone", placeSkipLink)', place)
        self.assertIn("new ResizeObserver(placeSkipLink)", place)
        self.assertIn('headerWatch.observe(document.querySelector(".site-header"))', place)
        self.assertNotIn("headerWatch.observe(header)", place)
        self.assertLess(place.index("placeSkipLink();"), place.index("ResizeObserver"))

    def test_copy_button_meets_the_same_tap_target_as_the_header(self):
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        button = css.split(".command-head button {", 1)[1].split("}", 1)[0]
        self.assertIn("min-height: 44px", button)
        self.assertIn("min-width: 44px", button)
        self.assertNotIn("min-height: 36px", css)
        header = css.split(".lang-switch button, #theme-toggle, .no-js-choice {", 1)[1].split("}", 1)[0]
        self.assertIn("min-height: 44px", header)
        narrow = css.split("@media (max-width: 720px)", 1)[1].split("@media print", 1)[0]
        tools = narrow.split(".header-tools {", 1)[1].split("}", 1)[0]
        self.assertIn("flex-wrap: wrap", narrow.split(".header-inner {", 1)[1].split("}", 1)[0])
        self.assertIn("flex-wrap: wrap", tools)
        self.assertIn("min-width: 0", tools)
        self.assertIn('id="copy-command"', self.page)
        self.assertIn('aria-label="复制安装命令"', self.page)

    def test_new_tab_links_name_the_new_tab(self):
        """A target=_blank link keeps its visible name and adds a new-tab note."""
        for link_id in ("release-page-link", "repo-link-footer", "official-link"):
            link = self.page.split(f'id="{link_id}"', 1)[1].split("</a>", 1)[0]
            self.assertIn('target="_blank"', link)
            self.assertIn('class="visually-hidden"', link)
            self.assertIn("（新标签页）", link)
        self.assertIn('newTab: "（新标签页）"', self.script)
        self.assertIn('newTab: " (new tab)"', self.script)
        marker = self.script.split("function markNewTab", 1)[1].split("function textOf", 1)[0]
        self.assertIn('className = "visually-hidden new-tab-note"', marker)
        self.assertIn('getAttribute("target") !== "_blank"', marker)
        self.assertIn("link.textContent = visible", marker)
        self.assertIn("t().newTab", marker)
        apply = self.script.split("function applyLanguage", 1)[1].split("function bundledDownloadUrl", 1)[0]
        self.assertIn('markNewTab(byId("release-page-link"))', apply)
        self.assertIn('markNewTab(byId("repo-link-footer"))', apply)
        self.assertIn('markNewTab(byId("official-link"))', apply)
        assets = self.script.split("function createAssetLink", 1)[1].split("function positiveSize", 1)[0]
        self.assertIn("markNewTab(link)", assets)

    def test_phone_cannot_install_and_share_preview_says_so(self):
        self.assertIn('id="phone-note"', self.page)
        self.assertLess(self.page.index('id="phone-note"'), self.page.index('id="hero-title"'))
        self.assertLess(self.page.index('id="hero-title"'), self.page.index('id="install"'))
        self.assertIn("只在 Windows 电脑上安装。手机和平板不能装。", self.page)
        self.assertIn("Installs on a Windows PC only. Phones and tablets cannot.", self.script)
        self.assertIn("不用微软商店，装 Muse", self.page)
        self.assertIn("贴进 Windows PowerShell，回车。", self.page)
        self.assertIn("手机和平板打得开这一页，但不能安装", self.page)
        self.assertIn("A phone or tablet can open this page, but cannot install it.", self.script)
        self.assertIn('textOf("phone-note", strings.eyebrow)', self.script)
        self.assertEqual(self.page.count('content="Muse for Windows 电脑，直链下载（手机不能装）"'), 2)
        self.assertIn("<title>Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）</title>", self.page)
        self.assertIn("Muse for Windows PCs, direct download (a phone cannot install it)", self.script)
        self.assertIn(".eyebrow", (ROOT / "web" / "styles.css").read_text(encoding="utf-8"))
        self.assertNotIn("官方下载", self.page.split("<title>", 1)[1].split("</title>", 1)[0])

    def test_column_status_and_title_share_one_centered_frame(self):
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        frame = css.split(".container {", 1)[1].split("}", 1)[0]
        self.assertIn("min(1040px, calc(100% - 48px))", frame)
        self.assertIn("max-width: 1040px", frame)
        self.assertIn("margin-inline: auto", frame)
        narrow = css.split("@media (max-width: 720px)", 1)[1].split("@media print", 1)[0]
        self.assertIn("width: min(1040px, calc(100% - 32px))", narrow)
        self.assertIn("max-width: 1040px", narrow)
        title = css.split("h1 {", 1)[1].split("}", 1)[0]
        self.assertIn("clamp(1.75rem, 4.6vw, 3.25rem)", title)
        self.assertIn("max-width: 100%", title)
        self.assertNotIn("18ch", title)
        self.assertIn("overflow-wrap: anywhere", title)
        phone_title = narrow.split("h1 {", 1)[1].split("}", 1)[0]
        self.assertIn("clamp(1.7rem, 7.2vw, 2.15rem)", phone_title)
        self.assertIn(".status:empty", css)
        self.assertIn("display: none", css.split(".status:empty", 1)[1].split("}", 1)[0])
        self.assertNotIn("安装包与", self.page)
        self.assertNotIn("release files are ready", self.script)
        self.assertIn('else setStatus("", "")', self.script)
        self.assertIn('id="probe-time"', self.page)
        self.assertNotIn("radial-gradient", css)
        self.assertNotIn("backdrop-filter", css)

    def test_clipped_copy_button_shows_its_keyboard_focus(self):
        button = self.page.split('id="copy-hash"', 1)[1].split("</button>", 1)[0]
        self.assertIn('class="visually-hidden"', button)
        self.assertIn('aria-describedby="copy-name-status"', button)
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        hidden = css.split(".visually-hidden {", 1)[1].split("}", 1)[0]
        self.assertIn("clip: rect(0, 0, 0, 0)", hidden)
        self.assertIn("overflow: hidden", hidden)
        revealed = css.split(".visually-hidden:focus,", 1)[1].split("}", 1)[0]
        self.assertIn(".visually-hidden:focus-visible", css)
        self.assertIn("clip: auto", revealed)
        self.assertIn("overflow: visible", revealed)
        self.assertIn("width: auto", revealed)
        self.assertIn("height: auto", revealed)
        self.assertLess(css.index(".visually-hidden:focus,"), css.index(".visually-hidden:focus-visible"))

    def test_primary_focus_ring_clears_the_cinnabar_button(self):
        """An ink ring on the cinnabar button is about 3.07:1; use the label color inside focus blue."""
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        ring = css.split(".button.primary:focus-visible,", 1)[1].split("}", 1)[0]
        self.assertIn("outline: 3px solid var(--focus)", ring)
        self.assertIn("outline-offset: 6px", ring)
        self.assertIn("box-shadow: 0 0 0 3px var(--accent-ink)", ring)
        self.assertNotIn("outline: 3px solid var(--ink)", ring)
        self.assertNotIn("outline-color: var(--bg)", ring)
        self.assertLess(css.index("box-shadow: 0 0 0 3px var(--accent-ink)"), css.index("@media (forced-colors: active)"))
        forced = css.split("@media (forced-colors: active)", 1)[1].split("@media print", 1)[0]
        forced_ring = forced.split(".button.primary:focus-visible,", 1)[1].split("}", 1)[0]
        self.assertIn("outline: 3px solid Highlight", forced_ring)
        self.assertIn("box-shadow: none", forced_ring)
        self.assertIn("forced-color-adjust: auto", forced_ring)

    def test_copied_focus_ring_clears_the_green_button(self):
        """Focus blue on the copied green is about 1.30:1; use the label color outside the green."""
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        ring = css.split(".command-head button.is-copied:focus-visible {", 1)[1].split("}", 1)[0]
        self.assertIn("outline: 3px solid var(--accent-ink)", ring)
        self.assertIn("outline-offset: 6px", ring)
        self.assertIn("box-shadow: 0 0 0 3px var(--ok)", ring)
        self.assertNotIn("outline: 3px solid var(--focus)", ring)
        shared = css.split(".button.primary:focus-visible,", 1)[1].split("}", 1)[0]
        self.assertNotIn(".command-head button.is-copied:focus-visible", shared)
        forced = css.split("@media (forced-colors: active)", 1)[1].split("@media print", 1)[0]
        forced_ring = forced.split(".command-head button.is-copied:focus-visible,", 1)[1].split("}", 1)[0]
        self.assertIn("outline: 3px solid Highlight", forced_ring)
        self.assertIn("box-shadow: none", forced_ring)

    def test_forced_colors_and_print_keep_controls_readable(self):
        """High contrast keeps buttons and states apart; dark theme still prints black on white."""
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        forced = css.split("@media (forced-colors: active)", 1)[1].split("@media print", 1)[0]
        self.assertIn("border: 1px solid ButtonText", forced)
        self.assertIn(".button.primary", forced)
        self.assertIn("background: Highlight", forced)
        self.assertIn("color: HighlightText", forced)
        self.assertIn(".status.error { border-left: 6px solid ButtonText; }", forced)
        self.assertIn(".status.ok { border-left: 6px solid Highlight; }", forced)
        self.assertIn("border-style: dashed", forced)
        printed = css.split("@media print", 2)[2]
        self.assertIn("--code-bg: #fff", printed)
        self.assertIn("--ink: #000", printed)
        self.assertIn("color: #000", printed)
        self.assertIn('a[href^="http"]::after', printed)
        self.assertIn('content: " (" attr(href) ")"', printed)
        self.assertLess(css.index("@media (max-width: 720px)"), css.index("@media (forced-colors: active)"))


class RuntimeRegistrationFixtureTests(unittest.TestCase):
    """Offline packages plus stand-in Get-AppxPackage results. Nothing is installed."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.names = [
            "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
            "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx",
        ]
        lines = []
        for name in self.names:
            path = self.root / name
            path.write_text("fixture-not-a-package " + name, encoding="utf-8")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
        (self.root / "SHA256SUMS-windows.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        manifest = {
            "product": {"packageIdentity": "Facebook.Muse"},
            "windows": {
                "packageMoniker": "Facebook.Muse_9.9.9.9_neutral_~_fixture",
                "minWindowsVersion": "10.0.19041.0",
            },
        }
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def windows_env(self, env=None):
        """Give the fixture a known PC. An empty architecture is a real stop, not x64.

        Windows PowerShell keeps its own PROCESSOR_* values, so assigning them
        on the child environment does not change the process. The wrapper
        copies M344_PROCESSOR and M344_WOW into the process with Set-Item
        before it calls the install script.
        """
        copied = os.environ.copy() if env is None else env
        copied["M344_PROCESSOR"] = copied.get("PROCESSOR_ARCHITECTURE") or "AMD64"
        copied["M344_WOW"] = copied.get("PROCESSOR_ARCHITEW6432") or ""
        return copied

    def run_case(self, packages, accept_names=None, release_tag="", string_versions=False):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        encoded = base64.b64encode(json.dumps(packages).encode("utf-8")).decode("ascii")
        accepted = base64.b64encode(json.dumps(accept_names or []).encode("utf-8")).decode("ascii")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
$native = if ($env:PROCESSOR_ARCHITECTURE -match '^(?i)ARM64$' -or $env:PROCESSOR_ARCHITEW6432 -match '^(?i)ARM64$') { 'arm64' } else { 'x64' }
$payload = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:M129_PACKAGES))
$packages = ConvertFrom-Json -InputObject $payload
$accepted = @([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:M130_ACCEPT)) | ConvertFrom-Json)
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    foreach ($package in @($packages)) {
        if ($package.name -eq $Name) {
            [pscustomobject]@{
                Name = $package.name
                Version = $(if ($env:M480_STRING_VERSION -eq '1') { [string]$package.version } else { [version]$package.version })
                Architecture = $package.architecture
                Status = $package.status
            }
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    $fileName = Split-Path -Leaf $Path
    foreach ($acceptedName in @($accepted)) {
        if ($fileName -like $acceptedName) {
            Write-Output "fixture accepted $fileName"
            return
        }
    }
    throw "fixture refused $Path"
}
if ($env:M160_TAG) {
    & $env:M129_SCRIPT -Destination $env:M129_ROOT -Architecture $native -ReleaseTag $env:M160_TAG
} else {
    & $env:M129_SCRIPT -Destination $env:M129_ROOT -Architecture $native
}
"""
        env = self.windows_env()
        env["M129_PACKAGES"] = encoded
        env["M130_ACCEPT"] = accepted
        env["M129_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M129_ROOT"] = str(self.root)
        if release_tag:
            env["M160_TAG"] = release_tag
        if string_versions:
            env["M480_STRING_VERSION"] = "1"
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        if "fixture refused" in output:
            refused = output.split("fixture refused", 1)[1]
            self.assertTrue(
                any(name in refused for name in self.names),
                refused,
            )
        elif completed.returncode != 0 and completed.returncode not in (43, 44, 45, 51):
            self.assertIn("fixture accepted", output)
        return completed.returncode, output

    def target_label(self):
        machine = (os.environ.get("PROCESSOR_ARCHITECTURE") or "").upper()
        wow = (os.environ.get("PROCESSOR_ARCHITEW6432") or "").upper()
        if machine == "ARM64" or wow == "ARM64":
            return "arm64"
        return "x64"

    def package_architecture(self, label):
        return "Arm64" if label == "arm64" else "X64"

    def muse(self, version="6.33.100.0", status="Ok", name="Facebook.Muse"):
        label = self.target_label()
        return {"name": name, "version": version, "architecture": self.package_architecture(label), "status": status}

    def runtime(self, version, architecture=None, status="Ok"):
        if architecture is None:
            architecture = self.package_architecture(self.target_label())
        return {
            "name": "Microsoft.WindowsAppRuntime.2",
            "version": version,
            "architecture": architecture,
            "status": status,
        }

    def expect_arch(self, output, phrase):
        label = self.target_label()
        self.assertIn(phrase.format(label=label), output)
        other = "arm64" if label == "x64" else "x64"
        self.assertNotIn(f"({other}) is already installed", output)


    def test_second_window_stops_while_the_folder_lock_is_held(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function Get-LockPath {
    param([string]$Folder)
    $full = [System.IO.Path]::GetFullPath($Folder)
    $digest = [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($full.TrimEnd('\', '/').ToLowerInvariant())
    )
    $name = ([System.BitConverter]::ToString($digest)).Replace('-', '').ToLowerInvariant().Substring(0, 32)
    return (Join-Path ([System.IO.Path]::GetTempPath()) ("muse-app-mirror-" + $name + ".lock"))
}
$lockPath = Get-LockPath -Folder $env:M131_ROOT
$held = [System.IO.File]::Open(
    $lockPath,
    [System.IO.FileMode]::OpenOrCreate,
    [System.IO.FileAccess]::ReadWrite,
    [System.IO.FileShare]::None
)
function Invoke-Install {
    # A failed install exits the script process. Run it in its own process so
    # this window can try again after the lock is released. That process keeps
    # its own PROCESSOR_* values, so it copies M344_* before the script.
    $child = '$ErrorActionPreference = ''Stop''' + "`n" + 'Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR' + "`n" + 'Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW' + "`n" + '& $env:M131_SCRIPT -Destination $env:M131_ROOT -Architecture $env:M131_ARCH -VerifyOnly'
    $output = & pwsh -NoProfile -Command $child *>&1 | Out-String
    return $output
}
$blocked = Invoke-Install
$held.Dispose()
$after = Invoke-Install
$again = Invoke-Install
Write-Output 'BLOCKED-BEGIN'
Write-Output $blocked
Write-Output 'BLOCKED-END'
Write-Output 'AFTER-BEGIN'
Write-Output $after
Write-Output 'AFTER-END'
Write-Output 'AGAIN-BEGIN'
Write-Output $again
Write-Output 'AGAIN-END'
"""
        env = self.windows_env()
        env["M131_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M131_ROOT"] = str(self.root)
        machine = (os.environ.get("PROCESSOR_ARCHITECTURE") or "").upper()
        wow = (os.environ.get("PROCESSOR_ARCHITEW6432") or "").upper()
        env["M131_ARCH"] = "arm64" if machine == "ARM64" or wow == "ARM64" else "x64"
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        blocked = output.split("BLOCKED-BEGIN", 1)[1].split("BLOCKED-END", 1)[0]
        after = output.split("AFTER-BEGIN", 1)[1].split("AFTER-END", 1)[0]
        again = output.split("AGAIN-BEGIN", 1)[1].split("AGAIN-END", 1)[0]
        self.assertIn("Another install is already using this folder.", blocked)
        self.assertIn("This window did not download or", blocked)
        self.assertIn("install anything.", blocked)
        self.assertNotIn("Verified", blocked)
        self.assertNotIn("fixture refused", blocked)
        for followed in (after, again):
            self.assertIn("Verified", followed)
            self.assertIn("Nothing was installed.", followed)
            self.assertNotIn("Another install is already using this folder.", followed)
            self.assertNotIn("fixture refused", followed)

    def renamed_release(self, identity="Meta.Muse"):
        old_bundle = self.root / self.names[0]
        new_name = f"{identity}_9.9.9.9_neutral_._fixture.msixbundle"
        new_bundle = self.root / new_name
        old_bundle.rename(new_bundle)
        self.names[0] = new_name
        lines = []
        for name in self.names:
            digest = hashlib.sha256((self.root / name).read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
        (self.root / "SHA256SUMS-windows.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        manifest = {
            "product": {"packageIdentity": identity},
            "windows": {
                "packageMoniker": f"{identity}_9.9.9.9_neutral_~_fixture",
                "minWindowsVersion": "10.0.19041.0",
            },
        }
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return new_name

    def test_renamed_package_installs_the_bundle_named_by_the_manifest(self):
        bundle_name = self.renamed_release()
        code, output = self.run_case(
            [self.runtime("2.8.0.0"), self.muse(name="Meta.Muse", version="1.0.0.0")],
            accept_names=[bundle_name],
        )
        self.assertNotEqual(code, 0)
        self.assertIn(f"Installing {bundle_name}", output)
        self.assertIn("fixture accepted", output)
        self.assertIn("not 9.9.9.9", output)
        self.assertNotIn("does not name a", output)
        self.assertNotIn("Nothing changed.", output)

    def test_renamed_package_same_version_changes_nothing(self):
        self.renamed_release()
        code, output = self.run_case([
            self.runtime("2.8.0.0"),
            self.muse(name="Meta.Muse", version="9.9.9.9", status="Ok"),
        ])
        self.assertEqual(code, 0)
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", output)
        self.assertNotIn("Installing Meta.Muse_", output)
        self.assertNotIn("does not name a", output)

    def test_replaced_checksum_stops_when_the_manifest_hash_differs(self):
        """A checksum rewritten for a tampered package must not install.

        The file matches the replaced checksum list. The manifest still names
        the release hash. The script stops before Add-AppxPackage.
        """
        manifest = json.loads((self.root / "release-manifest.json").read_text(encoding="utf-8"))
        manifest["windows"]["fileName"] = self.names[0]
        manifest["windows"]["sha256"] = "a" * 64
        manifest["windows"]["contentLength"] = (self.root / self.names[0]).stat().st_size
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse()])
        self.assertEqual(code, 43, output)
        self.assertIn(f"SHA256SUMS-windows.txt lists ", output)
        self.assertIn(f"for {self.names[0]}", output)
        self.assertIn("release-manifest.json lists " + ("a" * 64), output)
        self.assertIn("Those two records are not the same file", output)
        self.assertIn("Nothing was installed.", output)
        self.assertIn("Do not add -Online.", output)
        self.assertNotIn("Installing ", output)
        self.assertNotIn("fixture refused", output)
        self.assertNotIn("fixture accepted", output)

        listed = (self.root / "SHA256SUMS-windows.txt").read_text(encoding="utf-8").split("  ", 1)[0]
        manifest["windows"]["sha256"] = listed
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse()])
        self.assertNotEqual(code, 43, output)
        self.assertIn(f"Installing {self.names[0]}", output)
        self.assertIn("fixture refused", output)

    def test_manifest_without_a_sha256_does_not_pass_checksums(self):
        """A package named by the manifest with no SHA-256 is not verified.

        The files still match SHA256SUMS-windows.txt. An empty hash, a blank
        hash, or a dependency that has a file name and no hash used to skip
        the comparison and print Success. The folder must stop before install.
        """
        manifest = json.loads((self.root / "release-manifest.json").read_text(encoding="utf-8"))
        manifest["windows"]["fileName"] = self.names[0]
        manifest["windows"]["sha256"] = ""
        manifest["windows"]["dependencies"] = [
            {"fileName": self.names[1]},
            {"fileName": self.names[2], "sha256": "   "},
        ]
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse()], accept_names=self.names)
        self.assertEqual(code, 43, output)
        self.assertIn(f"release-manifest.json names {self.names[0]} but does not list a SHA-256", output)
        self.assertIn("Nothing was installed.", output)
        self.assertIn("Do not add -Online.", output)
        self.assertNotIn("Success:", output)
        self.assertNotIn("Installing ", output)
        self.assertNotIn("fixture accepted", output)
        self.assertNotIn("fixture refused", output)

    def test_checksum_without_the_manifest_identity_stops(self):
        self.renamed_release("Meta.Muse")
        manifest = {
            "product": {"packageIdentity": "Facebook.Muse"},
            "windows": {"minWindowsVersion": "10.0.19041.0"},
        }
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        code, output = self.run_case([self.runtime("2.8.0.0")])
        self.assertEqual(code, 44, output)
        self.assertIn("does not name a Facebook.Muse msixbundle.", output)
        self.assertIn("No package was installed.", output)
        self.assertNotIn("Installing ", output)
        self.assertNotIn("fixture refused", output)

    def test_manual_folder_without_manifest_names_that_file(self):
        # The manual steps say not to add -Online. A folder that has the
        # packages and checksums, but not release-manifest.json, must stop
        # before Add-AppxPackage and name that file.
        (self.root / "release-manifest.json").unlink()
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse()])
        self.assertEqual(code, 45, output)
        self.assertIn("release-manifest.json was not found next to the packages", output)
        self.assertIn("Download release-manifest.json from the Release page into this same folder", output)
        self.assertIn("Do not add -Online.", output)
        self.assertNotIn("Installing ", output)
        self.assertNotIn("fixture refused", output)
        self.assertNotIn("fixture accepted", output)

    def test_missing_package_identity_stops_before_install(self):
        manifest = {"windows": {"minWindowsVersion": "10.0.19041.0"}}
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        code, output = self.run_case([self.runtime("2.8.0.0")])
        self.assertEqual(code, 45, output)
        self.assertIn("no usable package identity", output)
        self.assertIn("Nothing was installed.", output)
        self.assertNotIn("fixture refused", output)
        self.assertNotIn("Installing Facebook.Muse_", output)


    def test_unrecognized_architecture_does_not_select_the_x64_runtime(self):
        """An architecture other than x64 or arm64 stops before any runtime is chosen.

        Empty, IA64, and 32-bit ARM reports used to fall through to x64 and
        preview the x64 dependency. They now stop at exit 18. An x64 process
        on ARM64 still selects the arm64 runtime.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        cases = (
            ("", "", 18, ""),
            ("IA64", "", 18, ""),
            ("ARM", "", 18, ""),
            ("AMD64", "ARM64", 0, "arm64"),
            ("AMD64", "", 0, "x64"),
            ("amd64", "", 0, "x64"),
            ("x86", "amd64", 0, "x64"),
        )
        for processor, wow, expected, selected in cases:
            runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M344_SCRIPT -Destination $env:M344_ROOT -WhatIf
"""
            env = os.environ.copy()
            env["M344_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M344_ROOT"] = str(self.root)
            env["M344_PROCESSOR"] = processor
            env["M344_WOW"] = wow
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            output = completed.stdout + completed.stderr
            self.assertEqual(completed.returncode, expected, output)
            if expected == 18:
                self.assertIn("processor architecture was not recognized", output)
                self.assertIn("Nothing was downloaded and nothing was installed.", output)
                self.assertNotIn("Detected architecture:", output)
                self.assertNotIn("WhatIf: would install", output)
                self.assertNotIn("fixture refused", output)
            else:
                self.assertIn(f"Detected architecture: {selected}", output)
                self.assertIn(f"WhatIf: would install dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_{selected}__", output)
                other = "x64" if selected == "arm64" else "arm64"
                self.assertNotIn(f"_{other}__", output.split("WhatIf: would install dependency", 1)[1])
                self.assertIn("Run the same command again without -WhatIf.", output)
                self.assertNotIn("without -WhatIf, and keep", output)

    def test_whatif_keeps_online_and_release_tag(self):
        """A preview must not tell the next run to drop -Online or -ReleaseTag.

        Removing only -WhatIf installs the same release. Dropping -ReleaseTag
        installs latest, and dropping -Online installs the folder instead.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M521_SCRIPT -Destination $env:M521_ROOT -WhatIf -Online -ReleaseTag 'muse-app-9.9.9.9'
"""
        env = os.environ.copy()
        env["M521_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M521_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 25, output)
        self.assertIn("-WhatIf only previews an install, so it does not download.", output)
        self.assertIn("Run the same command again without -Online to preview", output)
        self.assertIn("or without -WhatIf to download and install.", output)
        self.assertIn("Nothing was downloaded and nothing was installed.", output)
        self.assertNotIn("Downloading release files", output)
        self.assertNotIn("WhatIf: would install", output)
        self.assertNotIn("fixture refused", output)

        offline = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M521_SCRIPT -Destination $env:M521_ROOT -WhatIf -ReleaseTag 'muse-app-9.9.9.9'
"""
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", offline],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        self.assertIn("WhatIf: would install Facebook.Muse_9.9.9.9_", output)
        self.assertIn(
            "Nothing was installed. Run the same command again without -WhatIf, and keep -ReleaseTag muse-app-9.9.9.9.",
            output,
        )
        self.assertNotIn("Downloading release files", output)
        self.assertNotIn("fixture refused", output)

    def test_missing_arm64_runtime_names_the_double_underscore(self):
        """A manual file with one underscore after arm64 is not the runtime.

        The selector keeps a name only when it contains _arm64__. The warning
        used to say _arm64_, so a download with that shorter token looked right
        and was still left unused. The yellow line now names _arm64__.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        kept = [self.names[0], self.names[1]]
        lines = []
        for name in kept:
            path = self.root / name
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
        newline = chr(10)
        (self.root / "SHA256SUMS-windows.txt").write_text(newline.join(lines) + newline, encoding="utf-8")
        (self.root / self.names[2]).unlink()
        decoy = self.root / "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64_8wekyb3d8bbwe.appx"
        decoy.write_text("not-the-runtime", encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'ARM64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M367_SCRIPT -Destination $env:M367_ROOT -Architecture arm64
"""
        env = os.environ.copy()
        env["M367_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M367_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 52, output)
        self.assertIn("Detected architecture: arm64", output)
        self.assertIn("No dependency packages for architecture arm64", output)
        self.assertIn("whose name contains _arm64__", output)
        self.assertNotIn("whose name contains _arm64_ into", output)
        self.assertIn("OK  " + self.names[1], output)
        self.assertIn("Installing " + self.names[0], output)
        self.assertNotIn("Installing dependency", output)
        self.assertNotIn(decoy.name, output)
        self.assertIn("fixture refused", output)
        self.assertIn(self.names[0], output.split("fixture refused", 1)[1])
        self.assertTrue(decoy.exists())

    def test_higher_same_architecture_skips_the_runtime(self):
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse()])
        self.assertNotEqual(code, 0)
        self.expect_arch(output, "Microsoft.WindowsAppRuntime.2 2.8.0.0 ({label}) is already installed. Skipping that runtime.")
        self.assertNotIn("Installing dependency", output)
        self.assertIn("Facebook.Muse_9.9.9.9", output)

    def test_same_version_skips_the_runtime(self):
        code, output = self.run_case([self.runtime("2.7.2.0"), self.muse()])
        self.assertNotEqual(code, 0)
        self.expect_arch(output, "2.7.2.0 ({label}) is already installed. Skipping that runtime.")
        self.assertNotIn("Installing dependency", output)

    def test_lower_version_installs_the_runtime_again(self):
        code, output = self.run_case([self.runtime("2.6.0.0"), self.muse()])
        self.assertNotEqual(code, 0)
        self.expect_arch(output, "Installing dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_{label}__")
        self.assertNotIn("Skipping that runtime.", output)
        self.assertIn("The runtime was not installed, so Muse was not installed either.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_other_architecture_does_not_count(self):
        label = self.target_label()
        other = "x64" if label == "arm64" else "arm64"
        code, output = self.run_case([
            self.runtime("2.9.0.0", architecture=self.package_architecture(other)),
            self.muse(),
        ])
        self.assertNotEqual(code, 0)
        self.expect_arch(output, "Installing dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_{label}__")
        self.assertNotIn(f"({other}) is already installed", output)
        self.assertNotIn("Skipping that runtime.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_status_other_than_ok_installs_again(self):
        code, output = self.run_case([self.runtime("2.8.0.0", status="Modified"), self.muse()])
        self.assertNotEqual(code, 0)
        self.expect_arch(output, "Installing dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_{label}__")
        self.assertNotIn("Skipping that runtime.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_other_architecture_plus_bad_status_installs_again(self):
        label = self.target_label()
        other = "x64" if label == "arm64" else "arm64"
        code, output = self.run_case([
            self.runtime("2.9.0.0", architecture=self.package_architecture(other)),
            self.runtime("2.8.0.0", status="Modified"),
            self.muse(),
        ])
        self.assertNotEqual(code, 0)
        self.expect_arch(output, "Installing dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_{label}__")
        self.assertNotIn("Skipping that runtime.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_older_windows_build_stops_before_install(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        manifest = {
            "product": {"packageIdentity": "Facebook.Muse"},
            "windows": {"minWindowsVersion": "10.0.22000.0"},
        }
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-ItemProperty {
    [CmdletBinding()]
    param($Path)
    if ($Path -eq 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion') {
        return [pscustomobject]@{ CurrentBuildNumber = '19041' }
    }
    throw "fixture refused $Path"
}
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M146_SCRIPT -Destination $env:M146_ROOT
"""
        env = self.windows_env()
        env["M146_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M146_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 16, output)
        self.assertIn("This PC is Windows build 19041.", output)
        self.assertIn("needs Windows build 22000 or newer.", output)
        self.assertIn("Use a PC on Windows build 22000 or newer, then run the same command again.", output)
        self.assertIn("Do not change -Architecture.", output)
        self.assertIn("Nothing was installed.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)
        self.assertNotIn("fixture refused", output)

    def test_unreadable_windows_requirement_stops_before_install(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        (self.root / "release-manifest.json").write_text("{", encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-ItemProperty {
    [CmdletBinding()]
    param($Path)
    if ($Path -eq 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion') {
        return [pscustomobject]@{ CurrentBuildNumber = '26100' }
    }
    throw "fixture refused $Path"
}
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M146_SCRIPT -Destination $env:M146_ROOT
"""
        env = self.windows_env()
        env["M146_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M146_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 45, output)
        self.assertIn("Could not read release-manifest.json", output)
        self.assertIn("which .msixbundle is Muse", output)
        self.assertIn("Nothing was installed.", output)
        self.assertNotIn("fixture refused", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_manifest_read_error_does_not_share_a_local_path(self):
        """A manifest that cannot be opened names its path. That path stays off exit 45.

        Get-Content includes the file it was asked to read. Exit 45 still says
        the script cannot tell which bundle is Muse and nothing was installed.
        The red text does not repeat the path or the account name inside it.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        (self.root / "release-manifest.json").write_text("{}", encoding="utf-8")
        leaked = r"C:\Users\alice\AppData\Local\MuseAppMirror\release-manifest.json"
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Content {
    [CmdletBinding()]
    param(
        $LiteralPath,
        [switch]$Raw
    )
    if ($Raw -and [string]$LiteralPath -like '*release-manifest.json') {
        throw ("Could not open " + $env:M582_LEAK)
    }
    if ($Raw) {
        return Microsoft.PowerShell.Management\Get-Content -LiteralPath $LiteralPath -Raw
    }
    return Microsoft.PowerShell.Management\Get-Content -LiteralPath $LiteralPath
}
function global:Get-ItemProperty {
    [CmdletBinding()]
    param($Path)
    throw "fixture refused $Path"
}
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M582_SCRIPT -Destination $env:M582_ROOT
"""
        env = self.windows_env()
        env["M582_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M582_ROOT"] = str(self.root)
        env["M582_LEAK"] = leaked
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 45, output)
        self.assertIn("Could not read release-manifest.json", output)
        self.assertIn("which .msixbundle is Muse", output)
        self.assertIn("[local path]", output)
        self.assertIn("Nothing was installed.", output)
        self.assertNotIn(leaked, output)
        self.assertNotIn("alice", output)
        self.assertNotIn("AppData", output)
        self.assertNotIn("fixture refused", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_matching_windows_build_still_reaches_install(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        manifest = {
            "product": {"packageIdentity": "Facebook.Muse"},
            "windows": {"minWindowsVersion": "10.0.19041.0"},
        }
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-ItemProperty {
    [CmdletBinding()]
    param($Path)
    if ($Path -eq 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion') {
        return [pscustomobject]@{ CurrentBuildNumber = '19041' }
    }
    throw "fixture refused $Path"
}
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }
& $env:M146_SCRIPT -Destination $env:M146_ROOT
"""
        env = self.windows_env()
        env["M146_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M146_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, output)
        self.assertNotEqual(completed.returncode, 16, output)
        self.assertIn("fixture refused", output)
        self.assertIn("Muse was not installed", output)
        self.assertNotIn("needs Windows build", output)

    def test_execution_policy_and_downloaded_script_mark_name_different_next_steps(self):
        """A blocked .ps1 and a browser mark on that file are different stops.

        Restricted and AllSigned refuse the file before the body runs, so the
        window used to show only Windows' sentence. The next step is the
        one-line command, or one powershell -File with Bypass. A ZoneId=3
        mark is the [R] Run once prompt, not that block. Press R. Neither
        path calls Set-ExecutionPolicy or turns security software off.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        script = ROOT / "scripts" / "install-windows.ps1"
        loader = r"""
$ErrorActionPreference = 'Stop'
$text = Get-Content -Raw -LiteralPath $env:M382_SCRIPT
$start = $text.IndexOf('function Get-ScriptBlockedNextStep')
$end = $text.IndexOf('function Test-DownloadedScriptMark')
Invoke-Expression $text.Substring($start, $end - $start)
$policy = Get-ScriptBlockedNextStep -Reason 'File C:\Users\Public\Install-Muse.ps1 cannot be loaded because running scripts is disabled on this system. For more information, see about_Execution_Policies at https:/go.microsoft.com/fwlink/?LinkID=135170.'
$unsigned = Get-ScriptBlockedNextStep -Reason 'File C:\Users\Public\Install-Muse.ps1 cannot be loaded. The file C:\Users\Public\Install-Muse.ps1 is not digitally signed. You cannot run this script on the current system.'
$other = Get-ScriptBlockedNextStep -Reason 'AuthorizationManager check failed.'
Write-Output ('POLICY ' + $policy)
Write-Output ('UNSIGNED ' + $unsigned)
Write-Output ('OTHER ' + $other)
"""
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", loader],
            env={**os.environ, "M382_SCRIPT": str(script), "PROCESSOR_ARCHITECTURE": "AMD64"},
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        policy = output.split("POLICY ", 1)[1].split("UNSIGNED ", 1)[0]
        unsigned = output.split("UNSIGNED ", 1)[1].split("OTHER ", 1)[0]
        other = output.split("OTHER ", 1)[1]
        self.assertIn("execution policy blocked it", policy)
        self.assertIn("Paste the one-line command into this window", policy)
        self.assertIn("powershell -ExecutionPolicy Bypass -File .\\Install-Muse.ps1", policy)
        self.assertIn("Do not run Set-ExecutionPolicy", policy)
        self.assertIn("do not turn security software off", policy)
        self.assertIn("running scripts is disabled", policy)
        self.assertIn("not digitally signed", unsigned)
        self.assertIn("execution policy blocked it", unsigned)
        self.assertNotIn("press R and Enter", unsigned)
        self.assertNotIn("execution policy blocked it", other)
        self.assertIn("Paste the one-line command into this window", other)
        self.assertNotIn("Set-ExecutionPolicy -", output)

        marked = self.root / "marked"
        marked.mkdir()
        (marked / "Install-Muse.ps1").write_bytes(script.read_bytes())
        for name in ("SHA256SUMS-windows.txt", "release-manifest.json", *self.names):
            (marked / name).write_bytes((self.root / name).read_bytes())
        zone = marked / "Install-Muse.ps1:Zone.Identifier"
        zone.write_text("[ZoneTransfer]\r\nZoneId=3\r\n", encoding="utf-8")
        mark_runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Content {
    [CmdletBinding()]
    param(
        [Parameter(Position = 0)]
        [string]$Path,
        [string]$LiteralPath,
        [string]$Stream,
        [switch]$Raw
    )
    $target = if ($LiteralPath) { $LiteralPath } else { $Path }
    if ($Stream -eq 'Zone.Identifier') {
        return @('[ZoneTransfer]', 'ZoneId=3')
    }
    if ($Raw) {
        return Microsoft.PowerShell.Management\Get-Content -LiteralPath $target -Raw
    }
    return Microsoft.PowerShell.Management\Get-Content -LiteralPath $target
}
& $env:M382_MARKED -VerifyOnly
"""
        mark_env = os.environ.copy()
        mark_env["M382_MARKED"] = str(marked / "Install-Muse.ps1")
        marked_run = subprocess.run(
            [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", mark_runner],
            env=mark_env,
            text=True,
            capture_output=True,
            timeout=60,
            cwd=marked,
        )
        marked_text = marked_run.stdout + marked_run.stderr
        self.assertEqual(marked_run.returncode, 0, marked_text)
        self.assertIn("Windows marked the downloaded Install-Muse.ps1.", marked_text)
        self.assertIn("press R and Enter", marked_text)
        self.assertIn("Do not change the execution policy", marked_text)
        self.assertIn("Success: the files in this folder match this release.", marked_text)
        self.assertNotIn("execution policy blocked it", marked_text)
        self.assertNotIn("Set-ExecutionPolicy", marked_text)
        self.assertTrue(zone.exists())

        plain = subprocess.run(
            [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'; Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''; & $env:M382_SCRIPT -VerifyOnly -Destination $env:M382_ROOT"],
            env={**os.environ, "M382_SCRIPT": str(script), "M382_ROOT": str(self.root), "PROCESSOR_ARCHITECTURE": "AMD64"},
            text=True,
            capture_output=True,
            timeout=60,
        )
        plain_text = plain.stdout + plain.stderr
        self.assertEqual(plain.returncode, 0, plain_text)
        self.assertNotIn("Windows marked the downloaded Install-Muse.ps1.", plain_text)
        self.assertIn("Success: the files in this folder match this release.", plain_text)

    def test_published_script_exit_26_matches_the_execution_policy_next_step(self):
        """Latest Install-Muse.ps1 already stops on an execution-policy block.

        README and the operations table used to say the published script does
        not have exit code 26. The one-line command downloads that published
        script, so the next step has to name this code. A browser mark is still
        press R, not code 26. Code 19 is a different line.
        """
        published = ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1"
        published_text = published.read_text(encoding="utf-8")
        self.assertIn("# ScriptVersion: 2026-12-24", published_text)
        self.assertIn("SetShouldExit(26)", published_text)
        self.assertIn("exit 26", published_text)
        self.assertIn("Paste the one-line command into this window", published_text)
        self.assertIn("powershell -ExecutionPolicy Bypass -File .\\Install-Muse.ps1", published_text)
        self.assertIn("Do not run Set-ExecutionPolicy", published_text)
        self.assertIn("do not turn security software off", published_text)
        self.assertNotIn("Set-ExecutionPolicy -", published_text)
        self.assertIn("press R and Enter", published_text)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        current = "26 是执行策略拦住了下载的 `Install-Muse.ps1`，脚本还没开始。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。"
        current_en = "26 is the execution policy blocking the downloaded `Install-Muse.ps1` before the script starts. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed."
        self.assertEqual(readme.count(current), 1)
        self.assertEqual(readme_en.count(current_en), 1)
        self.assertIn("浏览器标记了脚本时按 `R`，那不是这一码。", readme)
        self.assertIn("A browser mark on the script is press `R`, not this code.", readme_en)
        policy_line = [line for line in readme.splitlines() if line.startswith("- 26 是执行策略")]
        policy_line_en = [line for line in readme_en.splitlines() if line.startswith("- 26 is the execution policy")]
        self.assertEqual(len(policy_line), 1)
        self.assertEqual(len(policy_line_en), 1)
        self.assertNotIn("没有这一码", policy_line[0])
        self.assertNotIn("does not have this code", policy_line_en[0])
        self.assertEqual(readme.count("已发布的 Install-Muse.ps1 没有这一码。"), 0)
        self.assertEqual(readme_en.count("The published Install-Muse.ps1 does not have this code."), 0)

        table = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8").split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("| 26 | 执行策略拦住了这个脚本文件，脚本还没开始。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装 |", table)
        self.assertNotIn("不会走到这一码", table)
        self.assertIn("下载脚本只是带了标记时按 `R`，那不是这一码", table)

    def test_older_installed_muse_continues_into_install(self):
        """An older Status Ok copy is upgraded in place, not removed first.

        The folder holds a newer bundle. The script reads the registered
        version, prints Installing, and does not ask to close Muse or remove
        the app before that. Closing Muse is only the next step when Windows
        still shows the older copy after install.
        """
        code, output = self.run_case(
            [self.runtime("2.8.0.0"), self.muse(version="6.33.100.0", status="Ok")],
            accept_names=["Facebook.Muse_*.msixbundle"],
        )
        self.assertEqual(code, 54, output)
        self.assertIn("Installing Facebook.Muse_9.9.9.9", output)
        self.assertLess(output.index("Installing Facebook.Muse_9.9.9.9"), output.index("Windows did not replace the older copy."))
        self.assertNotIn("remove Muse for this account first", output)
        self.assertNotIn("Nothing changed.", output)

    def test_string_versions_pick_the_numeric_highest_and_block_downgrade(self):
        """A dotted string is not sorted as text.

        "9.9.9.9" is greater than "10.0.0.0" as text. The registered packages
        are strings here, and the higher numeric copy is 10.0.0.0. Downgrade
        protection has to see that copy and leave it, not the lower one.
        """
        code, output = self.run_case(
            [self.runtime("2.8.0.0"), self.muse(version="10.0.0.0"), self.muse(version="9.9.9.9")],
            string_versions=True,
        )
        self.assertEqual(code, 51, output)
        self.assertIn("Muse 10.0.0.0 is already installed.", output)
        self.assertIn("Windows will not replace it with older version 9.9.9.9.", output)
        self.assertNotIn("Nothing changed.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_newer_muse_without_a_tag_stops_and_leaves_it(self):
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse(version="9.9.10.0", status="Ok")])
        self.assertEqual(code, 51)
        self.assertIn("Windows will not replace it with older version 9.9.9.9.", output)
        self.assertIn("run this command again without -ReleaseTag.", output)
        self.assertNotIn("from -ReleaseTag", output)
        self.assertNotIn("remove Muse for this account first", output)
        self.assertIn("The installed copy was left unchanged.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_newer_muse_with_a_tag_names_that_tag_before_removal(self):
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse(version="9.9.10.0", status="Ok")], release_tag="muse-app-9.9.9.9")
        self.assertEqual(code, 51)
        self.assertIn("from -ReleaseTag muse-app-9.9.9.9.", output)
        self.assertIn("remove Muse for this account first", output)
        self.assertIn("then run the same command again with -ReleaseTag muse-app-9.9.9.9.", output)
        self.assertIn("The installed copy was left unchanged.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_same_muse_version_with_status_ok_changes_nothing(self):
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse(version="9.9.9.9", status="Ok")])
        self.assertEqual(code, 0)
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", output)
        self.assertTrue(
            "Success: this account can now open Muse." in output
            or "Success: every account on this PC can now open Muse." in output
        )
        self.assertNotIn("Installing Facebook.Muse_", output)
        self.assertNotIn("fixture refused", output)

    def test_confirm_lines_are_one_success_at_a_time(self):
        """A rerun and a reinstall after removal each print one green line.

        The download page used to say all three confirmation checks had to be
        true together, including both green lines. Those lines are different
        runs: the same Status Ok version changes nothing, and a missing
        registration installs again. The Windows CI runner is an administrator,
        so this fixture forces the normal-window lines before it starts.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
$native = if ($env:PROCESSOR_ARCHITECTURE -match '^(?i)ARM64$' -or $env:PROCESSOR_ARCHITEW6432 -match '^(?i)ARM64$') { 'arm64' } else { 'x64' }
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($Name -eq 'Microsoft.WindowsAppRuntime.2') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.8.0.0'
            Architecture = $(if ($native -eq 'arm64') { 'Arm64' } else { 'X64' })
            Status = 'Ok'
        }
        return
    }
    if ($Name -eq 'Facebook.Muse' -and $env:M352_REGISTERED -eq '1') {
        [pscustomobject]@{
            Name = 'Facebook.Muse'
            Version = [version]'9.9.9.9'
            Architecture = $(if ($native -eq 'arm64') { 'Arm64' } else { 'X64' })
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    $fileName = Split-Path -Leaf $Path
    if ($fileName -like '*.appx') { return }
    $env:M352_REGISTERED = '1'
    Write-Output ('fixture accepted ' + $fileName)
}
$source = $env:M352_SCRIPT
$needle = 'return $elevated'
$replacement = 'return $false'
$body = (Get-Content -LiteralPath $source -Raw).Replace($needle, $replacement)
if ($body -eq (Get-Content -LiteralPath $source -Raw)) { throw 'scope check was not replaced' }
$copy = Join-Path ([System.IO.Path]::GetTempPath()) ('Install-Muse-m376-confirm-' + [guid]::NewGuid().ToString() + '.ps1')
Set-Content -LiteralPath $copy -Value $body -Encoding utf8
try {
    & $copy -Destination $env:M352_ROOT -Architecture $native
} finally {
    Remove-Item -LiteralPath $copy -Force -ErrorAction SilentlyContinue
}
"""
        def run(registered):
            env = self.windows_env()
            env["M352_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M352_ROOT"] = str(self.root)
            env["M352_REGISTERED"] = registered
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            return completed.stdout + completed.stderr

        again = run("1")
        removed = run("0")
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", again)
        self.assertIn("Muse 9.9.9.9 is installed for this account (Status Ok). Launch it from the Start menu.", again)
        self.assertIn("Success: this account can now open Muse. Other accounts on this PC were not installed.", again)
        self.assertNotIn("every account", again)
        self.assertNotIn("Installing Facebook.Muse_", again)
        self.assertNotIn("fixture accepted", again)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", removed)
        self.assertIn("Muse 9.9.9.9 is installed for this account (Status Ok). Launch it from the Start menu.", removed)
        self.assertIn("Success: this account can now open Muse. Other accounts on this PC were not installed.", removed)
        self.assertNotIn("every account", removed)
        self.assertNotIn("Nothing changed.", removed)
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        static_page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("三条都满足", page)
        self.assertNotIn("All three mean it installed", page)
        self.assertNotIn("这两句不会同时出现", page)
        self.assertNotIn("Those two lines do not appear together", page)
        self.assertNotIn("这两句不会同时出现", static_page)
        self.assertIn("失败时脚本会打印原因和下一步", static_page)

    def test_same_muse_version_with_other_status_installs_again(self):
        code, output = self.run_case([self.runtime("2.8.0.0"), self.muse(version="9.9.9.9", status="Modified")])
        self.assertNotEqual(code, 0)
        self.assertIn("Installing Facebook.Muse_9.9.9.9", output)
        self.assertIn("Muse was not installed, and the copy already on this PC was left", output)
        self.assertIn("unchanged.", output)
        self.assertNotIn("Nothing changed.", output)
        self.assertNotIn("Success: this account can now open Muse.", output)

    def test_older_installed_muse_that_stays_registered_says_upgrade(self):
        """An older Status Ok copy that Windows leaves in place is not a wrong package.

        The folder holds a newer bundle. Add-AppxPackage accepts it, but the
        account still shows the older version. Exit 54 has to say the older
        copy was not replaced, not that this folder is the wrong release.
        """
        code, output = self.run_case(
            [self.runtime("2.8.0.0"), self.muse(version="6.33.100.0", status="Ok")],
            accept_names=["Facebook.Muse_*.msixbundle"],
        )
        self.assertEqual(code, 54, output)
        self.assertIn("Installing Facebook.Muse_9.9.9.9", output)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", output)
        self.assertIn("Muse 6.33.100.0 is still registered for this account, not", output)
        self.assertIn("9.9.9.9 from this folder.", output)
        self.assertIn("Windows did not replace the older copy.", output)
        self.assertIn("Close Muse, then run the same command again.", output)
        self.assertIn("The registered copy was left unchanged.", output)
        self.assertNotIn("was not the one Windows registered", output)
        self.assertNotIn("without -ReleaseTag", output)
        self.assertNotIn("Nothing changed.", output)
        self.assertNotIn("Status Ok). Launch it from the Start menu.", output)

    def test_registered_muse_version_other_than_the_bundle_stops(self):
        """A newer Status Ok copy that appears only after install is not an upgrade.

        Nothing is installed before Add-AppxPackage. Windows then reports a
        newer Muse than the file in this folder, so exit 54 still says this
        package was not the one registered.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
$native = if ($env:PROCESSOR_ARCHITECTURE -match '^(?i)ARM64$' -or $env:PROCESSOR_ARCHITEW6432 -match '^(?i)ARM64$') { 'arm64' } else { 'x64' }
$script:installed = $false
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($Name -eq 'Microsoft.WindowsAppRuntime.2') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.8.0.0'
            Architecture = $(if ($native -eq 'arm64') { 'Arm64' } else { 'X64' })
            Status = 'Ok'
        }
        return
    }
    if ($Name -eq 'Facebook.Muse' -and $script:installed) {
        [pscustomobject]@{
            Name = 'Facebook.Muse'
            Version = [version]'9.9.9.10'
            Architecture = 'neutral'
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    $fileName = Split-Path -Leaf $Path
    if ($fileName -like '*.appx') { return }
    $script:installed = $true
    Write-Output "fixture accepted $fileName"
}
& $env:M374_SCRIPT -Destination $env:M374_ROOT -Architecture $native
exit $LASTEXITCODE
"""
        env = self.windows_env()
        env["M374_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M374_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 54, output)
        self.assertIn("Installing Facebook.Muse_9.9.9.9", output)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", output)
        self.assertIn("Muse 9.9.9.10 is registered for this account, not", output)
        self.assertIn("9.9.9.9.", output)
        self.assertIn("from this folder was not the one", output)
        self.assertIn("Windows registered.", output)
        self.assertNotIn("did not replace the older copy", output)
        self.assertNotIn("Nothing changed.", output)
        self.assertNotIn("Status Ok). Launch it from the Start menu.", output)

    def test_install_that_leaves_a_status_other_than_ok_stops(self):
        code, output = self.run_case(
            [self.runtime("2.8.0.0"), self.muse(version="9.9.9.9", status="Modified")],
            accept_names=["Facebook.Muse_*.msixbundle"],
        )
        self.assertNotEqual(code, 0)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", output)
        self.assertIn("Windows reported Status", output)
        self.assertIn("Modified.", output)
        self.assertNotIn("Nothing changed.", output)
        self.assertNotIn("Status Ok). Launch it from the Start menu.", output)

    def test_runtime_that_stays_unregistered_does_not_install_muse(self):
        """A runtime Add-AppxPackage that leaves no Status Ok copy stops before Muse.

        Uninstall then reinstall can accept the runtime file and still leave this
        account with no registration, or with a status other than Ok. That is
        not a finished runtime install, so the Muse package is not started.
        """
        code, output = self.run_case(
            [self.runtime("2.6.0.0", status="Modified")],
            accept_names=["Microsoft.WindowsAppRuntime.2_*.appx"],
        )
        self.assertEqual(code, 50, output)
        self.expect_arch(output, "Installing dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_{label}__")
        self.assertIn("fixture accepted Microsoft.WindowsAppRuntime.2_2.7.2.0_", output)
        self.assertIn("The runtime was not registered for this account (Status Modified)", output)
        self.assertIn("so Muse was not installed either.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)
        self.assertNotIn("Nothing changed.", output)

    def test_runtime_that_leaves_no_registration_stops_before_muse(self):
        """Accepting the runtime file without any registration is still exit 50."""
        code, output = self.run_case(
            [],
            accept_names=["Microsoft.WindowsAppRuntime.2_*.appx"],
        )
        self.assertEqual(code, 50, output)
        self.assertIn("fixture accepted Microsoft.WindowsAppRuntime.2_2.7.2.0_", output)
        self.assertIn("The runtime was not registered for this account (Status not registered)", output)
        self.assertIn("so Muse was not installed either.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)

    def test_normal_window_and_administrator_window_name_different_scopes(self):
        """A normal install stays on this account. An elevated window is every account.

        Add-AppxPackage from a normal window registers the current account only.
        The same call from an administrator window registers every account on
        the PC. The success lines have to say which one happened. A copy that
        was already Status Ok did not install again, and the success line still names every account.
        The role check runs in a child process because a finished install exits.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($Name -eq 'Microsoft.WindowsAppRuntime.2') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.8.0.0'
            Architecture = 'X64'
            Status = 'Ok'
        }
        return
    }
    if ($Name -eq 'Facebook.Muse' -and $env:M376_REGISTERED -eq '1') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'9.9.9.9'
            Architecture = 'X64'
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    $env:M376_REGISTERED = '1'
    Write-Output ('fixture accepted ' + (Split-Path -Leaf $Path))
}
$source = $env:M376_SCRIPT
$needle = 'return $elevated'
$replacement = 'return $env:M376_SCOPE -eq ''all-users'''
$body = (Get-Content -LiteralPath $source -Raw).Replace($needle, $replacement)
if ($body -eq (Get-Content -LiteralPath $source -Raw)) { throw 'scope check was not replaced' }
$copy = Join-Path ([System.IO.Path]::GetTempPath()) ('Install-Muse-m376-' + [guid]::NewGuid().ToString() + '.ps1')
Set-Content -LiteralPath $copy -Value $body -Encoding utf8
try {
    & $copy -Destination $env:M376_ROOT -Architecture x64
} finally {
    Remove-Item -LiteralPath $copy -Force -ErrorAction SilentlyContinue
}
"""
        def run(scope, registered):
            env = self.windows_env()
            env["M376_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M376_ROOT"] = str(self.root)
            env["M376_SCOPE"] = scope
            env["M376_REGISTERED"] = registered
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            return completed.returncode, completed.stdout + completed.stderr

        code, installed = run("this-account", "0")
        self.assertEqual(code, 0, installed)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", installed)
        self.assertIn("Muse 9.9.9.9 is installed for this account (Status Ok). Launch it from the Start menu.", installed)
        self.assertIn("Success: this account can now open Muse. Other accounts on this PC were not installed.", installed)
        self.assertNotIn("every account", installed)

        code, again = run("this-account", "1")
        self.assertEqual(code, 0, again)
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", again)
        self.assertIn("Muse 9.9.9.9 is installed for this account (Status Ok). Launch it from the Start menu.", again)
        self.assertIn("Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.", again)
        self.assertNotIn("every account", again)
        self.assertNotIn("fixture accepted", again)

        code, installed = run("all-users", "0")
        self.assertEqual(code, 0, installed)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", installed)
        self.assertIn("Muse 9.9.9.9 is installed for every account on this PC (Status Ok). Launch it from the Start menu.", installed)
        self.assertIn("Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.", installed)
        self.assertNotIn("for this account", installed)
        self.assertNotIn("Other accounts", installed)

        code, again = run("all-users", "1")
        self.assertEqual(code, 0, again)
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", again)
        self.assertIn("Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.", again)
        self.assertNotIn("for this account", again)
        self.assertNotIn("fixture accepted", again)

    def test_same_version_in_an_administrator_window_names_every_account(self):
        """A Status Ok copy of this version is not installed again.

        The prior stand-in starts with nothing registered, so the first
        elevated call installs. This stand-in already has Status Ok before
        the script starts. An administrator window must not say the success
        is only this account, and it must not call Add-AppxPackage.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($Name -eq 'Microsoft.WindowsAppRuntime.2' -or $Name -eq 'Facebook.Muse') {
        [pscustomobject]@{
            Name = $Name
            Version = $(if ($Name -eq 'Facebook.Muse') { [version]'9.9.9.9' } else { [version]'2.8.0.0' })
            Architecture = 'X64'
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    Write-Output ('fixture accepted ' + (Split-Path -Leaf $Path))
}
$source = $env:M448_SCRIPT
$needle = 'return $elevated'
$replacement = 'return $true'
$body = (Get-Content -LiteralPath $source -Raw).Replace($needle, $replacement)
if ($body -eq (Get-Content -LiteralPath $source -Raw)) { throw 'scope check was not replaced' }
$copy = Join-Path ([System.IO.Path]::GetTempPath()) ('Install-Muse-m448-' + [guid]::NewGuid().ToString() + '.ps1')
Set-Content -LiteralPath $copy -Value $body -Encoding utf8
try {
    & $copy -Destination $env:M448_ROOT -Architecture x64
} finally {
    Remove-Item -LiteralPath $copy -Force -ErrorAction SilentlyContinue
}
"""
        env = self.windows_env()
        env["M448_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M448_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", output)
        self.assertIn(
            "Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.",
            output,
        )
        self.assertNotIn("for this account", output)
        self.assertNotIn("fixture accepted", output)

    def test_install_that_leaves_no_registration_stops(self):
        code, output = self.run_case(
            [self.runtime("2.8.0.0")],
            accept_names=["Facebook.Muse_*.msixbundle"],
        )
        self.assertNotEqual(code, 0)
        self.assertIn("fixture accepted Facebook.Muse_9.9.9.9", output)
        self.assertIn("Muse was not registered for this account. Windows reported Status not", output)
        self.assertIn("registered.", output)
        self.assertNotIn("Nothing changed.", output)
        self.assertNotIn("Status Ok). Launch it from the Start menu.", output)

    def test_packages_in_use_on_the_main_package_says_close_muse(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($Name -eq 'Microsoft.WindowsAppRuntime.2' -and $script:runtimeReady -eq '1') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.7.2.0'
            Architecture = $(if ($env:PROCESSOR_ARCHITECTURE -match '^(?i)ARM64$' -or $env:PROCESSOR_ARCHITEW6432 -match '^(?i)ARM64$') { 'Arm64' } else { 'X64' })
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    $fileName = Split-Path -Leaf $Path
    if ($fileName -like '*.appx') {
        $script:runtimeReady = '1'
        return
    }
    throw "Deployment failed with HRESULT: 0x80070005. Failed to reach state PackagesInUseClosed."
}
& $env:M153_SCRIPT -Destination $env:M153_ROOT
"""
        env = self.windows_env()
        env["M153_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M153_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 52, output)
        self.assertIn("Installing Facebook.Muse_", output)
        self.assertIn("Muse was not installed, and the copy already on this PC was left unchanged.", output)
        self.assertIn("Muse is still open, or the deployment service is busy", output)
        self.assertIn("HRESULT 0x80070005, PackagesInUseClosed", output)
        self.assertIn("Close Muse, wait a moment, and run the same command again.", output)
        self.assertIn("restart this PC and run the same command again.", output)
        self.assertIn("Do not turn security software off, and do not turn certificate checking off.", output)
        self.assertIn("Windows reported: Deployment failed with HRESULT: 0x80070005.", output)
        self.assertIn("Failed to reach state PackagesInUseClosed.", output)
        self.assertNotIn("install the matching runtime .appx first", output)
        self.assertNotIn(str(self.root), output)

    def test_packages_in_use_on_the_runtime_keeps_exit_50(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) }
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    throw "Deployment failed with HRESULT: 0x80070005. Failed to reach state PackagesInUseClosed."
}
& $env:M153_SCRIPT -Destination $env:M153_ROOT
"""
        env = self.windows_env()
        env["M153_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M153_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 50, output)
        self.assertIn("Installing dependency", output)
        self.assertIn("The runtime was not installed, so Muse was not installed either.", output)
        self.assertIn("Muse is still open, or the deployment service is busy", output)
        self.assertIn("HRESULT 0x80070005, PackagesInUseClosed", output)
        self.assertIn("Close Muse, wait a moment, and run the same command again.", output)
        self.assertIn("restart this PC and run the same command again.", output)
        self.assertIn("Do not turn security software off, and do not turn certificate checking off.", output)
        self.assertIn("Windows reported: Deployment failed with HRESULT: 0x80070005.", output)
        self.assertNotIn("Installing Facebook.Muse_", output)
        self.assertNotIn("an administrator has to allow", output)
        self.assertNotIn(str(self.root), output)

    def test_other_add_appx_failure_keeps_the_generic_next_step(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($Name -eq 'Microsoft.WindowsAppRuntime.2' -and $script:runtimeReady -eq '1') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.7.2.0'
            Architecture = $(if ($env:PROCESSOR_ARCHITECTURE -match '^(?i)ARM64$' -or $env:PROCESSOR_ARCHITEW6432 -match '^(?i)ARM64$') { 'Arm64' } else { 'X64' })
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    $fileName = Split-Path -Leaf $Path
    if ($fileName -like '*.appx') {
        $script:runtimeReady = '1'
        return
    }
    throw "fixture refused $Path"
}
& $env:M153_SCRIPT -Destination $env:M153_ROOT
"""
        env = self.windows_env()
        env["M153_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M153_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 52, output)
        self.assertIn("install the matching runtime .appx first", output)
        self.assertNotIn("deployment service is busy", output)
        self.assertNotIn("Close Muse", output)



    def test_add_appx_error_does_not_share_a_local_path(self):
        """An install failure names the package path. That path stays off exits 50 and 52.

        Add-AppxPackage includes the file it was asked to install. Exit 50
        still says the runtime was not installed. Exit 52 still says Muse was
        not installed. The red text does not repeat the path or the account
        name inside it.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        leaked = r"C:\Users\alice\AppData\Local\MuseAppMirror\Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle"
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($env:M584_RUNTIME -eq 'ready' -and $Name -eq 'Microsoft.WindowsAppRuntime.2') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.7.2.0'
            Architecture = 'X64'
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    throw ("Could not open " + $env:M584_LEAK)
}
& $env:M584_SCRIPT -Destination $env:M584_ROOT
"""
        for stage, code, marker in (
            ("runtime", 50, "The runtime was not installed"),
            ("muse", 52, "Muse was not installed"),
        ):
            env = self.windows_env()
            env["M584_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M584_ROOT"] = str(self.root)
            env["M584_LEAK"] = leaked
            env["M584_RUNTIME"] = "ready" if stage == "muse" else ""
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            output = completed.stdout + completed.stderr
            self.assertEqual(completed.returncode, code, output)
            self.assertIn(marker, output)
            self.assertIn("[local path]", output)
            self.assertIn("Windows reported:", output)
            self.assertNotIn(leaked, output)
            self.assertNotIn("alice", output)
            self.assertNotIn("AppData", output)


    def test_canceled_confirmation_and_denied_install_name_different_next_steps(self):
        """Canceling the prompt is not a missing runtime, and denial is not a busy service.

        A normal window and an administrator window both stop when Windows
        reports that the confirmation was canceled, or that this account cannot
        install. Those two reports used to share the blocked-app sentence, and
        Access is denied used to share the PackagesInUseClosed sentence because
        both contain 0x80070005. The next step now says which one happened.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AppxPackage {
    [CmdletBinding()]
    param([string]$Name)
    if ($env:M377_RUNTIME -eq 'ready' -and $Name -eq 'Microsoft.WindowsAppRuntime.2') {
        [pscustomobject]@{
            Name = $Name
            Version = [version]'2.8.0.0'
            Architecture = 'X64'
            Status = 'Ok'
        }
    }
}
function global:Add-AppxPackage {
    [CmdletBinding()]
    param([string]$Path)
    throw $env:M377_REASON
}
& $env:M377_SCRIPT -Destination $env:M377_ROOT -Architecture x64
"""
        cases = (
            ("runtime", "The operation was canceled by the user.", 50),
            ("runtime", "Error 0x800704C7: The operation was cancelled by the user.", 50),
            ("runtime", "Access is denied.", 50),
            ("muse", "The operation was canceled by the user.", 52),
            ("muse", "Access is denied. (Exception from HRESULT: 0x80070005)", 52),
        )

        def run(stage, reason):
            env = self.windows_env()
            env["M377_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M377_ROOT"] = str(self.root)
            env["M377_REASON"] = reason
            env["M377_RUNTIME"] = "ready" if stage == "muse" else ""
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            return completed.returncode, completed.stdout + completed.stderr

        code, runtime_cancel = run(*cases[0][:2])
        self.assertEqual(code, 50, runtime_cancel)
        self.assertIn("Installing dependency", runtime_cancel)
        self.assertIn("The confirmation was canceled, so nothing was installed.", runtime_cancel)
        self.assertIn("Run the same command again and confirm that prompt.", runtime_cancel)
        self.assertIn("Do not open another window with Run as administrator.", runtime_cancel)
        self.assertIn("Windows reported: The operation was canceled by the user.", runtime_cancel)
        self.assertNotIn("an administrator has to allow", runtime_cancel)
        self.assertNotIn("PackagesInUseClosed", runtime_cancel)
        self.assertNotIn("Installing Facebook.Muse_", runtime_cancel)

        code, runtime_hresult = run(*cases[1][:2])
        self.assertEqual(code, 50, runtime_hresult)
        self.assertIn("The confirmation was canceled, so nothing was installed.", runtime_hresult)
        self.assertIn("0x800704C7", runtime_hresult)
        self.assertNotIn("does not have permission", runtime_hresult)

        code, runtime_denied = run(*cases[2][:2])
        self.assertEqual(code, 50, runtime_denied)
        self.assertIn("This account does not have permission to install it.", runtime_denied)
        self.assertIn("then run the same command again in this window.", runtime_denied)
        self.assertIn("Do not open another window with Run as administrator.", runtime_denied)
        self.assertNotIn("deployment service is busy", runtime_denied)
        self.assertNotIn("Close Muse", runtime_denied)
        self.assertNotIn("confirmation was canceled", runtime_denied)
        self.assertNotIn("Installing Facebook.Muse_", runtime_denied)

        code, muse_cancel = run(*cases[3][:2])
        self.assertEqual(code, 52, muse_cancel)
        self.assertIn("already installed. Skipping that runtime.", muse_cancel)
        self.assertIn("Installing Facebook.Muse_", muse_cancel)
        self.assertIn("The confirmation was canceled, so nothing was installed.", muse_cancel)
        self.assertNotIn("install the matching runtime .appx first", muse_cancel)
        self.assertNotIn("an administrator has to allow", muse_cancel)

        code, muse_denied = run(*cases[4][:2])
        self.assertEqual(code, 52, muse_denied)
        self.assertIn("This account does not have permission to install it.", muse_denied)
        self.assertIn("Windows reported: Access is denied.", muse_denied)
        self.assertNotIn("deployment service is busy", muse_denied)
        self.assertNotIn("install the matching runtime .appx first", muse_denied)
        self.assertNotIn("confirmation was canceled", muse_denied)


    def test_manual_hash_command_prints_lowercase_that_matches_the_checksum_line(self):
        """A manual check must print the same lowercase hash the checksum file lists.

        Get-FileHash prints uppercase. SHA256SUMS-windows.txt is lowercase.
        Comparing those two strings character by character does not match,
        even when the bytes are this release. The download page command
        prints .Hash.ToLowerInvariant(), and that value is the checksum line.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        bundle = self.root / self.names[0]
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        self.assertEqual(digest, digest.lower())
        self.assertNotEqual(digest, digest.upper())
        sums = (self.root / "SHA256SUMS-windows.txt").read_text(encoding="utf-8")
        self.assertIn(f"{digest}  {bundle.name}", sums)
        self.assertNotIn(digest.upper(), sums)
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn(".Hash.ToLowerInvariant()", page)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(".Hash.ToLowerInvariant()", readme)
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $env:M366_ROOT
$name = $env:M366_NAME
$printed = (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash
$lowered = (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash.ToLowerInvariant()
$line = (Get-Content -LiteralPath .\SHA256SUMS-windows.txt | Where-Object { $_.TrimEnd().EndsWith($name) } | Select-Object -First 1)
$listed = ($line -split '  ', 2)[0]
Write-Output ("PRINTED " + $printed)
Write-Output ("LOWERED " + $lowered)
Write-Output ("LISTED " + $listed)
Write-Output ("ORDINAL " + [string]::Equals($printed, $listed, [StringComparison]::Ordinal))
Write-Output ("LOWER-MATCH " + [string]::Equals($lowered, $listed, [StringComparison]::Ordinal))
"""
        env = os.environ.copy()
        env["M366_ROOT"] = str(self.root)
        env["M366_NAME"] = bundle.name
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        self.assertIn(f"PRINTED {digest.upper()}", output)
        self.assertIn(f"LOWERED {digest}", output)
        self.assertIn(f"LISTED {digest}", output)
        self.assertIn("ORDINAL False", output)
        self.assertIn("LOWER-MATCH True", output)
        verify_runner = """
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
& $env:M366_SCRIPT -VerifyOnly -Destination $env:M366_ROOT
"""
        verify_env = os.environ.copy()
        verify_env["M366_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        verify_env["M366_ROOT"] = str(self.root)
        verify = subprocess.run(
            [pwsh, "-NoProfile", "-Command", verify_runner],
            env=verify_env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        verify_text = verify.stdout + verify.stderr
        self.assertEqual(verify.returncode, 0, verify_text)
        self.assertIn(f"OK  {bundle.name}", verify_text)
        self.assertIn("Nothing was installed.", verify_text)

    def test_exit_codes_distinguish_offline_failures(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        script = ROOT / "scripts" / "install-windows.ps1"

        def invoke(args, proc="AMD64", packages=None, native=""):
            folder = Path(tempfile.mkdtemp())
            self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
            lines = [
                "$ErrorActionPreference = 'Stop'",
                "Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR",
                "Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW",
            ]
            if packages is not None:
                encoded = base64.b64encode(json.dumps(packages).encode("utf-8")).decode("ascii")
                lines.append("$packages = ConvertFrom-Json -InputObject ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s')))" % encoded)
                lines.append("function global:Get-AppxPackage { [CmdletBinding()] param([string]$Name) foreach ($package in @($packages)) { if ($package.name -eq $Name) { [pscustomobject]@{ Name = $package.name; Version = [version]$package.version; Architecture = $package.architecture; Status = $package.status } } } }")
                lines.append('function global:Add-AppxPackage { [CmdletBinding()] param([string]$Path) throw "fixture refused $Path" }')
            lines.append("& '%s' %s" % (script, args))
            runner_path = folder / "runner.ps1"
            runner_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            env = os.environ.copy()
            env["M344_PROCESSOR"] = proc
            env["M344_WOW"] = ""
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(runner_path)],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            return completed.returncode, completed.stdout + completed.stderr, runner_path

        code, output, runner = invoke(f"-VerifyOnly -Destination '{self.root}'")
        self.assertEqual(code, 0, output)
        self.assertIn("Success: the files in this folder match this release.", output)

        empty = self.root / "empty-checksum"
        empty.mkdir()
        code, output, runner = invoke(f"-VerifyOnly -Destination '{empty}'")
        self.assertEqual(code, 15, output)
        self.assertIn("SHA256SUMS-windows.txt was not found", output)
        one_line = subprocess.run(
            [pwsh, "-NoProfile", "-Command", "& ([scriptblock]::Create((Get-Content -Raw $env:M143_RUNNER)))"],
            env={
                **os.environ,
                "M143_RUNNER": str(runner),
                "M344_PROCESSOR": "AMD64",
                "M344_WOW": "",
            },
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(one_line.returncode, 15, one_line.stdout + one_line.stderr)

        code, output, _runner = invoke(f"-VerifyOnly -Destination '{self.root}'", proc="x86")
        self.assertEqual(code, 10, output)
        self.assertIn("This PC is 32-bit (x86).", output)
        self.assertIn("Use a 64-bit PC.", output)
        self.assertIn("Do not add -Architecture x64", output)
        self.assertNotIn("Verifying package checksums", output)

        code, output, _runner = invoke(f"-VerifyOnly -Destination '{self.root}'", proc="UNKNOWN")
        self.assertEqual(code, 18, output)
        self.assertIn("processor architecture was not recognized", output)
        self.assertIn("Nothing was downloaded and nothing was installed.", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertNotIn("Detected architecture: x64", output)
        self.assertNotIn("would install dependency", output)

        code, output, _runner = invoke(f"-WhatIf -Destination '{self.root}'", proc="UNKNOWN")
        self.assertEqual(code, 18, output)
        self.assertIn("processor architecture was not recognized", output)
        self.assertNotIn("WhatIf: would install", output)
        self.assertNotIn("Detected architecture: x64", output)

        other = "arm64" if self.target_label() == "x64" else "x64"
        code, output, _runner = invoke(
            f"-Architecture {other} -VerifyOnly -Destination '{self.root}'",
            proc="ARM64" if self.target_label() == "arm64" else "AMD64",
        )
        self.assertEqual(code, 11, output)
        self.assertIn(f"so -Architecture {other} cannot be installed.", output)

        bad_line = self.root / "bad-line"
        bad_line.mkdir()
        (bad_line / "SHA256SUMS-windows.txt").write_text("not a checksum\n", encoding="utf-8")
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{bad_line}'")
        self.assertEqual(code, 40, output)
        self.assertIn("Invalid checksum line", output)

        checksum_dir = self.root / "checksum-is-a-folder"
        checksum_dir.mkdir()
        planted = checksum_dir / "SHA256SUMS-windows.txt"
        planted.mkdir()
        marker = planted / "keep.txt"
        marker.write_text("CHECKSUM-FOLDER-KEEP\n", encoding="utf-8")
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{checksum_dir}'")
        self.assertEqual(code, 40, output)
        self.assertIn("SHA256SUMS-windows.txt in this folder is a folder, not the checksum file.", output)
        self.assertIn("Move that folder aside", output)
        self.assertIn("Do not add -Online unless you meant to download a new copy.", output)
        self.assertIn("Nothing was installed.", output)
        self.assertNotIn("Invalid checksum line", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertNotIn("Unable to get content because it is a directory", output)
        self.assertEqual(marker.read_text(encoding="utf-8"), "CHECKSUM-FOLDER-KEEP\n")
        self.assertTrue(planted.is_dir())

        path_name = self.root / "path-name"
        path_name.mkdir()
        digest = "ab" * 32
        (path_name / "SHA256SUMS-windows.txt").write_text(
            "%s  dir/package.appx\n" % digest,
            encoding="utf-8",
        )
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{path_name}'")
        self.assertEqual(code, 41, output)
        self.assertIn("Checksum entry is not a plain file name: dir/package.appx", output)
        self.assertIn("not a path", output)
        self.assertIn("Nothing is downloaded and nothing is installed.", output)
        self.assertNotIn("Missing file listed", output)
        self.assertNotIn("Get-FileHash", output)
        self.assertFalse((path_name / "dir").exists(), output)

        dotted = self.root / "trailing-dot"
        dotted.mkdir()
        # Windows treats "package" and "package." as one file. The old path
        # hashed that file and removed it. Stopping first leaves it in place.
        kept = dotted / "package"
        kept.write_bytes(b"DOT-NAME-KEEP\n")
        (dotted / "SHA256SUMS-windows.txt").write_text(
            "%s  package.\n" % digest,
            encoding="utf-8",
        )
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{dotted}'")
        self.assertEqual(code, 41, output)
        self.assertIn("Checksum entry is not a plain file name: package..", output)
        self.assertIn("not a path", output)
        self.assertIn("Nothing is downloaded and nothing is installed.", output)
        self.assertNotIn("SHA-256 mismatch", output)
        self.assertNotIn("That file was removed", output)
        self.assertNotIn("Get-FileHash", output)
        self.assertEqual(kept.read_bytes(), b"DOT-NAME-KEEP\n")
        self.assertTrue(kept.is_file())

        missing = self.root / "missing-bundle"
        missing.mkdir()
        (missing / "SHA256SUMS-windows.txt").write_text((self.root / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), encoding="utf-8")
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{missing}'")
        self.assertEqual(code, 42, output)
        self.assertIn("Missing file listed", output)
        self.assertIn("Download that file into this same folder", output)
        self.assertNotIn("same folder as this script", output)
        renamed = missing / "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle.quarantine"
        renamed.write_text("held aside\n", encoding="utf-8")
        self.assertIn("Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle", output)
        self.assertNotIn("quarantine", output)

        changed = self.root / "changed-hash"
        changed.mkdir()
        for name in self.names:
            (changed / name).write_text("fixture-not-a-package " + name, encoding="utf-8")
        (changed / "SHA256SUMS-windows.txt").write_text((self.root / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), encoding="utf-8")
        (changed / "release-manifest.json").write_text((self.root / "release-manifest.json").read_text(encoding="utf-8"), encoding="utf-8")
        bundle = changed / self.names[0]
        bundle.write_bytes(bundle.read_bytes() + b"\nheld")
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{changed}'")
        self.assertEqual(code, 43, output)
        self.assertIn(f"SHA-256 mismatch for {self.names[0]}", output)
        self.assertIn("That file was removed.", output)
        self.assertIn("Download it again into this same folder", output)
        self.assertIn("Files that already match are kept.", output)
        self.assertIn("No package was installed.", output)
        self.assertFalse(bundle.exists(), output)
        self.assertTrue((changed / self.names[1]).is_file())
        self.assertTrue((changed / "SHA256SUMS-windows.txt").is_file())
        self.assertTrue((changed / "release-manifest.json").is_file())

        empty_file = self.root / "empty-file"
        empty_file.mkdir()
        for name in self.names:
            (empty_file / name).write_bytes(b"")
        (empty_file / "SHA256SUMS-windows.txt").write_text((self.root / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), encoding="utf-8")
        (empty_file / "release-manifest.json").write_text((self.root / "release-manifest.json").read_text(encoding="utf-8"), encoding="utf-8")
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{empty_file}'")
        self.assertEqual(code, 42, output)
        self.assertIn("is 0 bytes", output)
        self.assertNotIn("fixture accepted", output)
        self.assertNotIn("Nothing was installed. To install", output)

        folder_name = self.names[1]
        occupied = self.root / "name-is-a-folder"
        occupied.mkdir()
        for name in self.names:
            target = occupied / name
            if name == folder_name:
                target.mkdir()
            else:
                target.write_bytes((self.root / name).read_bytes())
        (occupied / "SHA256SUMS-windows.txt").write_text((self.root / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), encoding="utf-8")
        (occupied / "release-manifest.json").write_text((self.root / "release-manifest.json").read_text(encoding="utf-8"), encoding="utf-8")
        code, output, _runner = invoke(f"-VerifyOnly -Destination '{occupied}'")
        self.assertEqual(code, 42, output)
        self.assertIn(f"SHA256SUMS-windows.txt names {folder_name}, but that name is a folder", output)
        self.assertIn("Move the folder aside", output)
        self.assertIn("No package was installed.", output)
        self.assertNotIn("Access to the path", output)
        self.assertNotIn("is denied", output)
        self.assertNotIn("fixture accepted", output)

        code, output, _runner = invoke(f"-Online -ReleaseTag 'muse app?' -VerifyOnly -Destination '{empty}'")
        self.assertEqual(code, 13, output)
        self.assertIn("is not a release name.", output)
        self.assertNotIn("Downloading release files", output)

        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "404")
        self.assertEqual(code, 21, output)
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "407")
        self.assertEqual(code, 22, output)
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "429")
        self.assertEqual(code, 23, output)
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "exit:6")
        self.assertEqual(code, 20, output)

        label = self.target_label()
        arch = self.package_architecture(label)
        native_proc = "ARM64" if label == "arm64" else "AMD64"
        same = [
            {"name": "Facebook.Muse", "version": "9.9.9.9", "architecture": arch, "status": "Ok"},
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": arch, "status": "Ok"},
        ]
        code, output, _runner = invoke(f"-Destination '{self.root}'", packages=same, proc=native_proc)
        self.assertEqual(code, 0, output)
        self.assertIn("Nothing changed.", output)
        self.assertTrue(
            "Success: this account can now open Muse." in output
            or "Success: every account on this PC can now open Muse." in output
        )

        code, output, _runner = invoke(f"-WhatIf -Destination '{self.root}'", packages=same, proc=native_proc)
        self.assertEqual(code, 0, output)
        self.assertIn("Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.", output)
        self.assertIn("This version is already installed, so running the same command again without -WhatIf changes nothing.", output)
        self.assertNotIn("WhatIf: would install Facebook.Muse_", output)
        self.assertNotIn("Run the same command again without -WhatIf.", output)

        newer = [
            {"name": "Facebook.Muse", "version": "9.9.10.0", "architecture": arch, "status": "Ok"},
            {"name": "Microsoft.WindowsAppRuntime.2", "version": "2.7.2.0", "architecture": arch, "status": "Ok"},
        ]
        code, output, _runner = invoke(f"-Destination '{self.root}'", packages=newer, proc=native_proc)
        self.assertEqual(code, 51, output)
        self.assertIn("will not replace it with older version", output)

        code, output, _runner = invoke(f"-ReleaseTag muse-app-9.9.9.9 -Destination '{self.root}'", packages=newer, proc=native_proc)
        self.assertEqual(code, 51, output)
        self.assertIn("from -ReleaseTag muse-app-9.9.9.9", output)
        self.assertIn("remove Muse for this account first", output)
        self.assertIn("The installed copy was left unchanged.", output)
        self.assertNotIn("fixture accepted", output)

        blank = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-Command",
                "Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'; Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''; & $env:M490_SCRIPT -Online -VerifyOnly -Destination '   '",
            ],
            env={**os.environ, "M490_SCRIPT": str(script)},
            text=True,
            capture_output=True,
            timeout=60,
        )
        blank_output = blank.stdout + blank.stderr
        self.assertEqual(blank.returncode, 35, blank_output)
        self.assertIn("-Destination needs a folder path.", blank_output)
        self.assertIn("only spaces is not a folder.", blank_output)
        self.assertIn("Nothing was downloaded and nothing was installed.", blank_output)
        self.assertNotIn("Downloading release files", blank_output)
        self.assertNotIn("Verifying package checksums", blank_output)
        self.assertNotIn("Cannot find path", blank_output)

        bad = subprocess.run(
            [pwsh, "-NoProfile", "-File", str(script), "-Architecture", "ppc", "-VerifyOnly", "-Destination", str(empty)],
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(bad.returncode, 19, bad.stdout + bad.stderr)
        self.assertIn("-Architecture only accepts auto, x64, or arm64.", bad.stdout + bad.stderr)
        self.assertIn("or drop -Architecture", bad.stdout + bad.stderr)
        self.assertNotIn("Verifying package checksums", bad.stdout + bad.stderr)

    def test_parameter_misuse_names_the_next_step(self):
        """-Help, a missing value, and a repeated parameter stop before install.

        powershell -File binds parameters before the script body, so those
        mistakes used to name the parameter and then stop. The red text now
        says what to run next. A short -On is not -Online and does not download.
        The one-line command downloads the published script, which already
        stops with exit code 19. A short -On names the full -Online.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        script = ROOT / "scripts" / "install-windows.ps1"
        published = ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1"
        script_text = script.read_text(encoding="utf-8")
        published_text = published.read_text(encoding="utf-8")
        self.assertIn("function Install-MuseMirror", script_text)
        self.assertIn("PositionalBinding = $false", script_text)
        self.assertIn("# ScriptVersion: 2026-12-24", published_text)
        self.assertIn("SetShouldExit(19)", published_text)
        self.assertIn("The full name is -$($prefix[0])", published_text)
        self.assertIn("SetShouldExit(19)", script_text)

        def invoke(argument_line):
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(script), *argument_line],
                text=True,
                capture_output=True,
                timeout=60,
            )
            return completed.returncode, completed.stdout + completed.stderr

        cases = [
            (["-Help"], "-Help is not a parameter.", "with -?"),
            (["-Nope"], "-Nope is not a parameter of this script.", "without -Nope"),
            (["-Destination"], "-Destination needs a value after it.", "or drop -Destination"),
            (["-ReleaseTag"], "-ReleaseTag needs a value after it.", "or drop -ReleaseTag"),
            (["-Architecture"], "-Architecture needs a value after it.", "or drop -Architecture"),
            (["-VerifyOnly", "-VerifyOnly"], "-VerifyOnly is already set.", "only once"),
            (["extra"], "does not take a bare extra word.", "with -?"),
            (["-Architecture", "ppc"], "-Architecture only accepts auto, x64, or arm64.", "or drop -Architecture"),
            (["-On"], "-On is not a parameter of this script.", "with -Online"),
            (["-Ver"], "-Ver is not a parameter of this script.", "with -VerifyOnly"),
        ]
        for args, first, second in cases:
            code, output = invoke(args)
            self.assertEqual(code, 19, output)
            self.assertIn(first, output)
            self.assertIn(second, output)
            self.assertIn("Nothing was downloaded and nothing was installed.", output)
            self.assertNotIn("Downloading release files", output)
            self.assertNotIn("Verifying package checksums", output)

        listed = subprocess.run(
            [pwsh, "-NoProfile", "-File", str(script), "-?"],
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(listed.returncode, 0, listed.stdout + listed.stderr)
        help_text = listed.stdout + listed.stderr
        for name in ("-Architecture", "-VerifyOnly", "-Online", "-ReleaseTag", "-Destination"):
            self.assertIn(name, help_text)

        one_line = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-Command",
                "& ([scriptblock]::Create((Get-Content -Raw $env:M369_SCRIPT))) -Help",
            ],
            env={**os.environ, "M369_SCRIPT": str(script)},
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(one_line.returncode, 19, one_line.stdout + one_line.stderr)
        self.assertIn("-Help is not a parameter.", one_line.stdout + one_line.stderr)
        self.assertIn("with -?", one_line.stdout + one_line.stderr)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        current = "19 是参数没用对。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。"
        current_en = "19 is a parameter that was not used as written. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed."
        self.assertEqual(readme.count(current), 1)
        self.assertEqual(readme_en.count(current_en), 1)
        self.assertIn("缩写 `-On` 不会下载，红字写出全名 `-Online`，下一步是改用 `-Online`。", readme)
        self.assertIn("the red text names the full `-Online`, and the next step is `-Online`.", readme_en)
        self.assertNotIn("已发布的 Install-Muse.ps1 没有这一码。", readme)
        self.assertNotIn("The published Install-Muse.ps1 does not have this code.", readme_en)
        table = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8").split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("| 19 | 参数没用对。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装 |", table)
        self.assertIn("下一步是改用 `-Online`", table)
        self.assertNotIn("退出码是 1", table.split("参数写错", 1)[0][-80:])

    def test_published_717_stops_on_exit_code_18_for_an_empty_architecture(self):
        """The one-line install downloads the published 7.17 script, which already stops.

        muse-app-7.17.0.0 ships exit code 18. An empty PROCESSOR_ARCHITECTURE
        is not x64. README must not still say the published copy continues.
        The download page does not list this code.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        published = ROOT / "tests" / "fixtures" / "published-install-muse-7.17.0.0.ps1"
        self.assertTrue(published.is_file(), "published 7.17 Install-Muse.ps1 fixture is missing")
        repo = ROOT / "scripts" / "install-windows.ps1"
        published_text = published.read_text(encoding="utf-8")
        self.assertIn("# ScriptVersion: 2026-12-24", published_text)
        self.assertIn("Stop-Install -Code 18", published_text)
        self.assertNotIn("M143_NATIVE_ARCHITECTURE", (repo).read_text(encoding="utf-8"))

        def invoke(script):
            folder = Path(tempfile.mkdtemp())
            self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
            runner = folder / "runner.ps1"
            runner.write_text(
                "$ErrorActionPreference = 'Stop'\n"
                "Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR\n"
                "Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW\n"
                "& '%s' -VerifyOnly -Destination '%s'\n" % (script, folder),
                encoding="utf-8",
            )
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(runner)],
                env={
                    **os.environ,
                    "M344_PROCESSOR": "",
                    "M344_WOW": "",
                },
                text=True,
                capture_output=True,
                timeout=60,
            )
            return completed.returncode, completed.stdout + completed.stderr

        published_code, published_output = invoke(published)
        self.assertEqual(published_code, 18, published_output)
        self.assertIn("processor architecture was not recognized", published_output)
        self.assertNotIn("SHA256SUMS-windows.txt was not found", published_output)

        repo_code, repo_output = invoke(repo)
        self.assertEqual(repo_code, 18, repo_output)
        self.assertIn("processor architecture was not recognized", repo_output)

        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        stale = "18 不是这一份的退出码，认不出架构时已发布脚本会当成 x64 继续，仓库脚本才会停"
        stale_en = "18 is not an exit code of this copy; an unrecognized architecture is treated as x64 and the script continues, and only the repository script stops"
        current = "18 是认不出这台电脑的架构。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。"
        current_en = "18 is an unrecognized architecture. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed."
        for text in (page, app):
            self.assertNotIn(stale, text)
            self.assertNotIn(current, text)
            self.assertNotIn("退出码是 18。", text)
        self.assertNotIn(stale, readme)
        self.assertEqual(readme.count(current), 1)
        self.assertIn("空的 `PROCESSOR_ARCHITECTURE` 会走到这一码", readme)
        self.assertNotIn("空的 `PROCESSOR_ARCHITECTURE` 会走到退出码 15", readme)
        self.assertNotIn(stale_en, readme_en)
        self.assertEqual(readme_en.count(current_en), 1)
        self.assertIn("An empty `PROCESSOR_ARCHITECTURE` reaches this code", readme_en)
        self.assertNotIn("An empty `PROCESSOR_ARCHITECTURE` continues and reaches exit code 15", readme_en)
        self.assertIn("换一台报出 x64 或 arm64 的电脑，再跑同一条命令。不要加 `-Architecture`", readme)
        self.assertIn("已发布脚本（ScriptVersion 2026-12-28，89515 字节，CRLF，换行归一后与仓库脚本相同）红字已经写出这一句下一步。", readme)
        self.assertNotIn("已发布脚本仍停在没有下一步的那句", readme)
        self.assertIn("The next step is a PC that reports x64 or arm64, then the same command again. Do not add `-Architecture`.", readme_en)
        self.assertIn("The published script (ScriptVersion 2026-12-28, 89515 bytes, CRLF, identical to the repository script after newline normalization) already names that next step.", readme_en)
        self.assertNotIn("still stops on the line that names no next step", readme_en)
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        self.assertEqual(notes.count("下一步是换一台报出 x64 或 arm64 的电脑，再跑同一条命令。不要加 `-Architecture`。"), 1)
        self.assertEqual(notes.count("The next step is a PC that reports x64 or arm64, then the same command again. Do not add `-Architecture`."), 1)
        self.assertIn("随这一版发出的 `Install-Muse.ps1`（ScriptVersion 2026-12-28）红字已经写出这一句下一步。", notes)
        self.assertIn("The `Install-Muse.ps1` shipped with this release (ScriptVersion 2026-12-28) already names that next step.", notes)
        self.assertNotIn("仍停在没有下一步的那句", notes)
        self.assertNotIn("still stops on the line that names no next step", notes)


    def test_release_notes_follow_a_higher_minimum_windows_version(self):
        notes = mirror_windows.render_release_notes(
            {
                "product": {"storeProductId": "9PPFK9B2FP5M"},
                "windows": {
                    "version": "6.40.0.0",
                    "packageMoniker": "Facebook.Muse_6.40.0.0_neutral_~_fixture",
                    "architectures": ["x64"],
                    "minWindowsVersion": "10.0.22000.0",
                    "contentLength": 12,
                    "sha256": "e" * 64,
                    "fileName": "Facebook.Muse_6.40.0.0_neutral_~_fixture.msixbundle",
                    "dependencies": [],
                },
            }
        )
        self.assertIn("- 最低 Windows：10.0.22000.0", notes)
        self.assertIn("内部版本 10.0.22000.0 或更新", notes)
        self.assertIn("version 10.0.22000.0 or newer", notes)
        self.assertNotIn("19041", notes)

    def test_release_notes_list_dependencies_in_checksum_order_and_skip_empty_fields(self):
        """Notes follow the checksum file, and a blank field is not a double space.

        SHA256SUMS-windows.txt sorts by lowercase name, then the original
        spelling. The Files section used to keep the store's list order, so
        the digest on the next row belonged to a different package. A missing
        name or version also left two spaces, or the word None, inside the
        label. This fixture is the target: z before a in the input, empty
        name on the first, empty version on the second.
        """
        later = {
            "fileName": "z-runtime.appx",
            "name": "",
            "version": "2.7.2.0",
            "architecture": "x64",
            "sha256": "d" * 64,
            "contentLength": 10,
        }
        earlier = {
            "fileName": "a-runtime.appx",
            "name": "Runtime",
            "version": "",
            "architecture": "arm64",
            "sha256": "e" * 64,
            "contentLength": None,
        }
        manifest = {
            "product": {"storeProductId": "9PPFK9B2FP5M"},
            "windows": {
                "version": "7.19.0.0",
                "packageMoniker": "Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt",
                "architectures": ["x64", "arm64"],
                "minWindowsVersion": "10.0.19041.0",
                "contentLength": 1024,
                "sha256": "b" * 64,
                "fileName": "Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt.msixbundle",
                "dependencies": [later, earlier],
            },
        }
        notes = mirror_windows.render_release_notes(manifest)
        chinese, english = notes.split("## English", 1)
        for section in (chinese, english):
            self.assertLess(section.index("`a-runtime.appx`"), section.index("`z-runtime.appx`"))
        self.assertIn("`a-runtime.appx`（Runtime / arm64）", notes)
        self.assertIn("`a-runtime.appx` (Runtime / arm64)", notes)
        self.assertIn("`z-runtime.appx`（2.7.2.0 / x64，10 bytes）", notes)
        self.assertIn("`z-runtime.appx` (2.7.2.0 / x64, 10 bytes)", notes)
        self.assertTrue(notes.startswith("# Muse for Windows 7.19.0.0（非官方镜像）\n"))
        self.assertIn("Unofficial mirror of Muse for Windows 7.19.0.0.", notes)
        self.assertNotIn("# Muse for Windows 2.7.2.0", notes)
        self.assertNotIn("None", notes)
        self.assertNotIn("（ ", notes)
        self.assertNotIn("  /", notes)
        self.assertNotIn("/ ）", notes)
        self.assertNotIn("( ", notes)
        self.assertNotIn(" )", notes)

    def test_notes_include_each_dependency_sha256(self):
        dependency_digest = "c" * 64
        manifest = {
            "product": {"storeProductId": "9PPFK9B2FP5M"},
            "windows": {
                "version": "6.33.100.0",
                "packageMoniker": "Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt",
                "architectures": ["x64", "arm64"],
                "minWindowsVersion": "10.0.19041.0",
                "contentLength": 222307897,
                "sha256": "b" * 64,
                "fileName": "Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt.msixbundle",
                "dependencies": [
                    {
                        "fileName": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
                        "name": "Microsoft.WindowsAppRuntime.2",
                        "version": "2.7.2.0",
                        "architecture": "x64",
                        "sha256": dependency_digest,
                        "contentLength": 12,
                    }
                ],
            },
        }
        notes = mirror_windows.render_release_notes(manifest)
        checksums = (
            f"{'b' * 64}  Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt.msixbundle\n"
            f"{dependency_digest}  Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx\n"
        )
        mirror_windows.release_notes_match_metadata(manifest, notes, checksums)
        self.assertEqual(notes.count(dependency_digest), 2)
        self.assertIn("SHA-256：`" + dependency_digest + "`", notes)
        self.assertIn("SHA-256: `" + dependency_digest + "`", notes)
        self.assertIn("Microsoft.WindowsAppRuntime.2 2.7.2.0 / x64，12 bytes", notes)
        self.assertIn("Microsoft.WindowsAppRuntime.2 2.7.2.0 / x64, 12 bytes", notes)
        self.assertIn("Muse 主安装包，约 212.0 MB（222307897 bytes）", notes)
        self.assertIn("Muse package, about 212.0 MB (222307897 bytes)", notes)
        self.assertIn("`Invalid checksum line`", notes)
        self.assertEqual(notes.count("Invalid checksum line"), 2)
        self.assertIn("`Checksum entry is not a plain file name`", notes)
        self.assertEqual(notes.count("Checksum entry is not a plain file name"), 2)
        self.assertIn("Red text says the checksum list does not name the main package", notes)
        self.assertEqual(notes.count("SHA256SUMS-windows.txt does not name a"), 2)

    def test_bad_release_tag_stops_before_download(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
& $env:M132_SCRIPT -Online -ReleaseTag $env:M132_TAG -VerifyOnly -Destination $env:M132_ROOT
"""
        env = self.windows_env()
        env["M132_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M132_ROOT"] = str(self.root)
        env["M132_TAG"] = "muse app?"
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, output)
        self.assertIn("-ReleaseTag muse app? is not a release name.", output)
        self.assertIn("Nothing", output)
        self.assertIn("nothing was installed.", output)
        self.assertNotIn("Downloading release files", output)
        self.assertNotIn("Get-PSDrive", output)
        self.assertEqual(
            sorted(path.name for path in self.root.iterdir()),
            sorted(self.names + ["SHA256SUMS-windows.txt", "release-manifest.json"]),
        )

    def run_tag_lookup(self, tag, result):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        # The script calls the path Get-Command returns for curl.exe, then
        # redirects that command's stdout. A shell script keeps the handle
        # and Windows cannot read it. This PowerShell script writes the
        # status and exits. It is not named curl.exe. The install script
        # still reads the command, not a planted status of its own.
        script_path = self.root.parent / ("tag-status-" + self.root.name + ".ps1")
        script_path.write_text(
            "$choice = [string]$env:M133_TAG_STATUS\n"
            "if ($choice.StartsWith('exit:')) {\n"
            "    $rest = $choice.Substring(5)\n"
            "    $split = $rest.IndexOf(':')\n"
            "    $code = if ($split -ge 0) { $rest.Substring(0, $split) } else { $rest }\n"
            "    $detail = if ($split -ge 0) { $rest.Substring($split + 1) } else { 'connection refused' }\n"
            "    [Console]::Error.WriteLine($detail)\n"
            "    exit ([int]$code)\n"
            "}\n"
            "[Console]::Out.Write($choice)\n"
            "exit 0\n",
            encoding="utf-8",
        )
        # One executable path. A .ps1 path is not a program, and a command
        # line with spaces is not a path. This file only starts that script.
        stand_in = self.root.parent / ("tag-status-" + self.root.name + (".cmd" if os.name == "nt" else ""))
        if os.name == "nt":
            launcher = f'@"{pwsh}" -NoProfile -File "{script_path}" %*\r\n'
            stand_in.write_text(launcher, encoding="utf-8")
        else:
            stand_in.write_text(
                "#!/bin/sh\n"
                f'exec "{pwsh}" -NoProfile -File "{script_path}" "$@"\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') {
        return [pscustomobject]@{ Source = $env:M133_TAG_COMMAND }
    }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
& $env:M133_SCRIPT -Online -ReleaseTag $env:M133_TAG -VerifyOnly -Destination $env:M133_ROOT
"""
        env = self.windows_env()
        env["M133_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M133_ROOT"] = str(self.root)
        env["M133_TAG"] = tag
        env["M133_TAG_STATUS"] = result
        env["M133_TAG_COMMAND"] = str(stand_in)
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        try:
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
        finally:
            stand_in.unlink(missing_ok=True)
            script_path.unlink(missing_ok=True)
        return completed.returncode, completed.stdout + completed.stderr

    def test_bad_repository_stops_before_download(self):
        """A repository that is not owner/name stops before any download."""
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
& $env:M320_SCRIPT -Online -Repository $env:M320_REPO -VerifyOnly -Destination $env:M320_ROOT
"""
        env = self.windows_env()
        env["M320_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M320_ROOT"] = str(self.root)
        env["M320_REPO"] = "not a repo"
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 12, output)
        self.assertIn("-Repository not a repo is not owner/name.", output)
        self.assertIn("leave -Repository off.", output)
        self.assertIn("Nothing was downloaded and nothing was installed.", output)
        self.assertNotIn("Downloading release files", output)
        self.assertFalse((self.root / "not-created").exists())

    def test_missing_release_tag_stops_before_download(self):
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "404")
        self.assertNotEqual(code, 0, output)
        self.assertIn("-ReleaseTag muse-app-0.0.0.1 was not found.", output)
        self.assertIn("Nothing", output)
        self.assertIn("nothing was installed.", output)
        self.assertNotIn("does not mean the tag is missing", output)
        self.assertNotIn("Downloading release files", output)
        self.assertNotIn("Could not download", output)
        self.assertEqual(
            sorted(path.name for path in self.root.iterdir()),
            sorted(self.names + ["SHA256SUMS-windows.txt", "release-manifest.json"]),
        )

    def test_other_http_status_is_not_a_missing_release_tag(self):
        """HTTP 500 while checking a tag is exit 24, not a missing tag or a rate limit."""
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "500")
        self.assertEqual(code, 24, output)
        self.assertIn("Could not check -ReleaseTag muse-app-0.0.0.1 (HTTP 500).", output)
        self.assertIn("This does not mean the tag is missing.", output)
        self.assertIn("Check the network and run the same command again.", output)
        self.assertIn("Do not turn certificate checking off.", output)
        self.assertIn("Nothing was downloaded and nothing was installed.", output)
        self.assertNotIn("was not found", output)
        self.assertNotIn("limited the request", output)
        self.assertNotIn("Downloading release files", output)
        self.assertEqual(
            sorted(path.name for path in self.root.iterdir()),
            sorted(self.names + ["SHA256SUMS-windows.txt", "release-manifest.json"]),
        )

    def test_rate_limit_is_not_a_missing_release_tag(self):
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "429")
        self.assertNotEqual(code, 0, output)
        self.assertIn("GitHub refused or", output)
        self.assertIn("limited the request (HTTP 429).", output)
        self.assertIn("not mean the tag is missing.", output)
        self.assertNotIn("was not found", output)
        self.assertNotIn("Downloading release files", output)

    def test_proxy_refusal_is_not_a_missing_release_tag(self):
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "407")
        self.assertEqual(code, 22, output)
        self.assertIn("this PC's proxy", output)
        self.assertIn("refused the request (HTTP 407).", output)
        self.assertIn("not mean the tag is missing.", output)
        self.assertIn("Sign in to this network's proxy", output)
        self.assertIn("allow github.com", output)
        self.assertIn("run the same command again in this window", output)
        self.assertIn("Do not turn certificate checking off", output)
        self.assertIn("do not open another window with Run as administrator", output)
        self.assertIn("Nothing was downloaded and nothing was installed.", output)
        self.assertNotIn("was not found", output)
        self.assertNotIn("Wait, then run", output)
        self.assertNotIn("Downloading release files", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual(
            sorted(path.name for path in self.root.iterdir()),
            sorted(self.names + ["SHA256SUMS-windows.txt", "release-manifest.json"]),
        )

    def test_lookup_failure_does_not_share_a_local_path(self):
        """A failed tag check can quote curl's temp file. That path stays off the red line.

        curl writes its own error next to a file under the user profile.
        The red text is what someone pastes into an issue. Exit 20 still
        says GitHub could not be reached, and it does not repeat that path
        or the account name inside it.
        """
        leaked = r"C:\Users\alice\AppData\Local\Temp\muse-app-mirror-curl-secret.tmp"
        code, output = self.run_tag_lookup(
            "muse-app-0.0.0.1",
            "exit:6:curl: (6) Could not resolve host: github.com (see " + leaked + ")",
        )
        self.assertEqual(code, 20, output)
        self.assertIn("Could not reach GitHub to check -ReleaseTag", output)
        self.assertIn("curl.exe exit 6", output)
        self.assertIn("Could not resolve host: github.com", output)
        self.assertNotIn(leaked, output)
        self.assertNotIn("alice", output)
        self.assertNotIn("AppData", output)
        self.assertNotIn("Downloading release files", output)

    def test_lookup_failure_is_not_a_missing_release_tag(self):
        code, output = self.run_tag_lookup("muse-app-0.0.0.1", "exit:6")
        self.assertNotEqual(code, 0, output)
        self.assertIn("Could not reach GitHub to check -ReleaseTag", output)
        self.assertIn("This does", output)
        self.assertIn("not mean the tag is missing.", output)
        self.assertNotIn("was not found", output)
        self.assertNotIn("Downloading release files", output)

    def test_unreadable_tag_status_does_not_share_a_local_path(self):
        """A status that is not three digits is still exit 20, without a local path.

        curl can exit 0 and write a temp path instead of an HTTP status. That
        line used to paste the path after curl.exe reported. The red text now
        says the response could not be read, and the account path stays off it.
        """
        leaked = r"C:\Users\alice\AppData\Local\Temp\muse-app-mirror-curl-secret.tmp"
        code, output = self.run_tag_lookup(
            "muse-app-0.0.0.1",
            "not-a-code see " + leaked,
        )
        self.assertEqual(code, 20, output)
        self.assertIn("Could not read the GitHub response for -ReleaseTag", output)
        self.assertIn("This does not mean the tag is missing.", output)
        self.assertIn("not-a-code see [local path]", output)
        self.assertNotIn(leaked, output)
        self.assertNotIn("alice", output)
        self.assertNotIn("AppData", output)
        self.assertNotIn("Could not reach GitHub to check -ReleaseTag", output)
        self.assertNotIn("was not found", output)
        self.assertNotIn("Downloading release files", output)

    def test_download_that_is_not_a_file_names_the_next_step(self):
        """A download that lands as a directory stops in red and says what to do next."""
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    New-Item -ItemType Directory -Force -Path $OutFile | Out-Null
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M185_SCRIPT -Online -VerifyOnly -Destination $env:M185_ROOT
"""
        env = self.windows_env()
        env["M185_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M185_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 32, output)
        self.assertIn("Download for SHA256SUMS-windows.txt did not produce a file.", output)
        self.assertIn("Nothing was installed.", output)
        self.assertIn("Run the same command again.", output)
        self.assertIn("Files that already match are kept.", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertNotIn("fixture accepted", output)

    def test_curl_exit_23_names_a_full_disk(self):
        """curl exit 23 is a full disk while writing. A failed download removes the partial file."""
        install = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        save = install.split("function Save-ReleaseFile", 1)[1].split("function Save-ReleaseFileUnlessCurrent", 1)[0]
        command = next(line.strip() for line in save.splitlines() if line.strip().startswith("& $curl.Source"))
        self.assertIn("--retry 5 --retry-connrefused --retry-delay 2", command)
        self.assertNotIn("--retry-all-errors", command)
        self.assertNotIn("--continue-at", save)
        self.assertIn("if ($LASTEXITCODE -ne 0)", save)
        self.assertIn("if ($curlExit -eq 23)", save)
        self.assertIn("The download could not be written because the disk is full.", save)
        self.assertLess(save.index("if ($curlExit -eq 22)"), save.index("if ($curlExit -eq 60)"))
        self.assertLess(save.index("if ($curlExit -eq 60)"), save.index("if ($curlExit -eq 23)"))
        exit_at = save.index("if ($LASTEXITCODE -ne 0)")
        finally_at = save.index("} finally {", exit_at)
        self.assertLess(exit_at, finally_at)
        self.assertIn("Remove-Item -LiteralPath $partPath -Force", save[finally_at:])
        self.assertLess(save.index("$PSNativeCommandUseErrorActionPreference = $false"), exit_at)
        self.assertIn("muse-app-mirror-part-", save)
        self.assertLess(save.index("muse-app-mirror-part-"), save.index("& $curl.Source"))
        self.assertIn("PowerShell.Exiting", save)
        self.assertLess(save.index("PowerShell.Exiting"), save.index("& $curl.Source"))

    def test_windows_10_curl_retries_a_refused_connection(self):
        """Windows 10 curl 7.55.1 does not retry a refused connection with --retry alone.

        That curl has --retry-connrefused since 7.52.0. A stand-in counts each
        connection refusal and only retries when that flag is present. The
        bodies are prior fixtures, not a Muse package, and nothing is installed.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        bodies = self.root.parent / ("curl-refused-bodies-" + self.root.name)
        bodies.mkdir()
        (bodies / "SHA256SUMS-windows.txt").write_text(
            "ca3704aa0b06f5954c79ee837faa152d84d6b2d42838f0637a15eda8337dbdce  not-a-package.appx\n",
            encoding="utf-8",
        )
        (bodies / "release-manifest.json").write_text(
            '{"product":{"packageIdentity":"Facebook.Muse"},"windows":{"packageMoniker":"Facebook.Muse_9.9.9.9_neutral_~_fixture","fileName":"not-a-package.appx","contentLength":4,"sha256":"ca3704aa0b06f5954c79ee837faa152d84d6b2d42838f0637a15eda8337dbdce"}}\n',
            encoding="utf-8",
        )
        (bodies / "not-a-package.appx").write_text("nope", encoding="utf-8")
        (bodies / "other.bin").write_text("fixture-not-a-package\n", encoding="utf-8")
        stand_in = self.root.parent / ("curl-refused-" + self.root.name + (".cmd" if os.name == "nt" else ""))
        helper = self.root.parent / ("curl-refused-" + self.root.name + ".ps1")
        count_file = self.root.parent / ("curl-refused-count-" + self.root.name + ".txt")
        helper.write_text(
            "param([Parameter(ValueFromRemainingArguments = $true)][string[]]$CurlArgs)\n"
            "$output = ''\n"
            "$nextOutput = $false\n"
            "$url = ''\n"
            "$retriesRefused = $false\n"
            "foreach ($arg in @($CurlArgs)) {\n"
            "    if ($nextOutput) {\n"
            "        $output = $arg\n"
            "        $nextOutput = $false\n"
            "        continue\n"
            "    }\n"
            "    if ($arg -eq '--output' -or $arg -eq '-o') {\n"
            "        $nextOutput = $true\n"
            "        continue\n"
            "    }\n"
            "    if ($arg -eq '--retry-connrefused') {\n"
            "        $retriesRefused = $true\n"
            "        continue\n"
            "    }\n"
            "    if ($arg -like 'http://*' -or $arg -like 'https://*') {\n"
            "        $url = $arg\n"
            "    }\n"
            "}\n"
            "if (-not $output -or -not $url) { exit 2 }\n"
            "$countPath = $env:M462_COUNT\n"
            "$seen = 0\n"
            "if (Test-Path -LiteralPath $countPath) {\n"
            "    $seen = [int](Get-Content -LiteralPath $countPath -Raw).Trim()\n"
            "}\n"
            "$seen += 1\n"
            "Set-Content -LiteralPath $countPath -Value $seen -Encoding ascii\n"
            "if (-not $retriesRefused) {\n"
            "    [Console]::Error.WriteLine('curl: (7) Failed to connect')\n"
            "    exit 7\n"
            "}\n"
            "if ($seen -eq 1) {\n"
            "    [Console]::Error.WriteLine('curl: (7) Failed to connect')\n"
            "    [Console]::Error.WriteLine('Transient problem: connection refused. Will retry in 2 seconds. 5 retries left.')\n"
            "}\n"
            "$name = [IO.Path]::GetFileName(([Uri]$url).AbsolutePath)\n"
            "$source = Join-Path $env:M462_BODIES $name\n"
            "if (-not (Test-Path -LiteralPath $source)) { exit 6 }\n"
            "Copy-Item -LiteralPath $source -Destination $output -Force\n"
            "exit 0\n",
            encoding="utf-8",
        )
        if os.name == "nt":
            stand_in.write_text(
                f'@echo off\r\n"{pwsh}" -NoProfile -File "{helper}" %*\r\n',
                encoding="utf-8",
            )
        else:
            stand_in.write_text(
                "#!/bin/sh\n"
                f'exec "{pwsh}" -NoProfile -File "{helper}" "$@"\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
        folder = self.root / "curl-refused"
        folder.mkdir()
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') {
        return [pscustomobject]@{ Source = $env:M462_CURL }
    }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M462_SCRIPT -Online -VerifyOnly -Destination $env:M462_ROOT
"""
        env = self.windows_env()
        env["M462_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M462_ROOT"] = str(folder)
        env["M462_CURL"] = str(stand_in)
        env["M462_BODIES"] = str(bodies)
        env["M462_COUNT"] = str(count_file)
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        bare = self.root.parent / ("curl-refused-bare-" + self.root.name + ".txt")
        try:
            if count_file.exists():
                count_file.unlink()
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            if count_file.exists():
                count_file.unlink()
            bare_env = os.environ.copy()
            bare_env["M462_BODIES"] = str(bodies)
            bare_env["M462_COUNT"] = str(bare)
            rejected = subprocess.run(
                [str(stand_in), "--retry", "5", "--output", str(folder / "refused.bin"), "https://github.com/example/not-a-package.appx"],
                env=bare_env,
                text=True,
                capture_output=True,
                timeout=20,
            )
            bare_count = bare.read_text(encoding="ascii").strip() if bare.exists() else ""
        finally:
            stand_in.unlink(missing_ok=True)
            helper.unlink(missing_ok=True)
            count_file.unlink(missing_ok=True)
            bare.unlink(missing_ok=True)
            for child in bodies.iterdir():
                child.unlink()
            bodies.rmdir()
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 44, output)
        self.assertIn("Downloading release files", output)
        self.assertIn("  OK  not-a-package.appx", output)
        self.assertNotIn("curl.exe exit 7", output)
        self.assertNotIn("Verifying package checksums", output[:output.index("Downloaded packages")])
        saved = folder / "SHA256SUMS-windows.txt"
        self.assertEqual(
            saved.read_text(encoding="utf-8"),
            "ca3704aa0b06f5954c79ee837faa152d84d6b2d42838f0637a15eda8337dbdce  not-a-package.appx\n",
        )
        self.assertEqual((folder / "not-a-package.appx").read_bytes(), b"nope")
        self.assertIn("does not name a Facebook.Muse msixbundle", output)
        self.assertNotIn("Add-AppxPackage", output)
        self.assertFalse(any(path.name.startswith("muse-app-mirror-part-") for path in folder.iterdir()))
        self.assertEqual(rejected.returncode, 7, rejected.stdout + rejected.stderr)
        self.assertIn("Failed to connect", rejected.stderr)
        self.assertEqual(bare_count, "1")
        self.assertFalse((folder / "refused.bin").exists())

    def test_windows_10_curl_rejects_retry_all_errors_before_any_byte(self):
        """Windows 10 curl 7.55.1 exits 2 on --retry-all-errors and writes nothing.

        The option was added in curl 7.71.0. A stand-in with that older refusal
        must not be the downloader the script calls. The bodies are prior
        fixtures, not a Muse package, and nothing is installed.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        bodies = self.root.parent / ("curl-755-bodies-" + self.root.name)
        bodies.mkdir()
        (bodies / "SHA256SUMS-windows.txt").write_text(
            "ca3704aa0b06f5954c79ee837faa152d84d6b2d42838f0637a15eda8337dbdce  not-a-package.appx\n",
            encoding="utf-8",
        )
        (bodies / "release-manifest.json").write_text(
            '{"product":{"packageIdentity":"Facebook.Muse"},"windows":{"packageMoniker":"Facebook.Muse_9.9.9.9_neutral_~_fixture","fileName":"not-a-package.appx","contentLength":4,"sha256":"ca3704aa0b06f5954c79ee837faa152d84d6b2d42838f0637a15eda8337dbdce"}}\n',
            encoding="utf-8",
        )
        (bodies / "not-a-package.appx").write_text("nope", encoding="utf-8")
        (bodies / "other.bin").write_text("fixture-not-a-package\n", encoding="utf-8")
        stand_in = self.root.parent / ("curl-755-" + self.root.name + (".cmd" if os.name == "nt" else ""))
        helper = self.root.parent / ("curl-755-" + self.root.name + ".ps1")
        helper.write_text(
            "param([Parameter(ValueFromRemainingArguments = $true)][string[]]$CurlArgs)\n"
            "$output = ''\n"
            "$nextOutput = $false\n"
            "$url = ''\n"
            "foreach ($arg in @($CurlArgs)) {\n"
            "    if ($arg -eq '--retry-all-errors') {\n"
            "        [Console]::Error.WriteLine('curl: option --retry-all-errors: is unknown')\n"
            "        exit 2\n"
            "    }\n"
            "    if ($nextOutput) {\n"
            "        $output = $arg\n"
            "        $nextOutput = $false\n"
            "        continue\n"
            "    }\n"
            "    if ($arg -eq '--output') {\n"
            "        $nextOutput = $true\n"
            "        continue\n"
            "    }\n"
            "    if ($arg -like 'https://*') {\n"
            "        $url = $arg\n"
            "    }\n"
            "}\n"
            "if (-not $output) {\n"
            "    [Console]::Error.WriteLine('curl: missing --output')\n"
            "    exit 2\n"
            "}\n"
            "$name = Split-Path -Leaf $url\n"
            "$source = Join-Path $env:M461_BODIES 'other.bin'\n"
            "$named = Join-Path $env:M461_BODIES $name\n"
            "if (Test-Path -LiteralPath $named) {\n"
            "    $source = $named\n"
            "}\n"
            "Copy-Item -LiteralPath $source -Destination $output -Force\n"
            "exit 0\n",
            encoding="utf-8",
        )
        if os.name == "nt":
            stand_in.write_text(
                f'@"{pwsh}" -NoProfile -File "{helper}" %*\r\n',
                encoding="utf-8",
            )
        else:
            stand_in.write_text(
                "#!/bin/sh\n"
                f'exec "{pwsh}" -NoProfile -File "{helper}" "$@"\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
        folder = self.root / "curl-755"
        folder.mkdir()
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') {
        return [pscustomobject]@{ Source = $env:M461_CURL }
    }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M461_SCRIPT -Online -VerifyOnly -Destination $env:M461_ROOT
"""
        env = self.windows_env()
        env["M461_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M461_ROOT"] = str(folder)
        env["M461_CURL"] = str(stand_in)
        env["M461_BODIES"] = str(bodies)
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        try:
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            refused = folder / "refused.bin"
            rejected = subprocess.run(
                [str(stand_in), "--retry-all-errors", "--output", str(refused), "https://github.com/example/not-a-package.appx"],
                text=True,
                capture_output=True,
                timeout=20,
            )
        finally:
            stand_in.unlink(missing_ok=True)
            helper.unlink(missing_ok=True)
            for child in bodies.iterdir():
                child.unlink()
            bodies.rmdir()
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 44, output)
        self.assertIn("Downloading release files", output)
        self.assertIn("  OK  not-a-package.appx", output)
        self.assertNotIn("option --retry-all-errors: is unknown", output)
        self.assertNotIn("curl.exe exit 2", output)
        saved = folder / "SHA256SUMS-windows.txt"
        self.assertEqual(
            saved.read_text(encoding="utf-8"),
            "ca3704aa0b06f5954c79ee837faa152d84d6b2d42838f0637a15eda8337dbdce  not-a-package.appx\n",
        )
        manifest = folder / "release-manifest.json"
        self.assertIn("Facebook.Muse_9.9.9.9_neutral_~_fixture", manifest.read_text(encoding="utf-8"))
        package = folder / "not-a-package.appx"
        self.assertEqual(package.read_bytes(), b"nope")
        self.assertIn("does not name a Facebook.Muse msixbundle", output)
        self.assertNotIn("Add-AppxPackage", output)
        self.assertFalse(any(path.name.startswith("muse-app-mirror-part-") for path in folder.iterdir()))
        self.assertEqual(rejected.returncode, 2, rejected.stdout + rejected.stderr)
        self.assertIn("option --retry-all-errors: is unknown", rejected.stderr)
        self.assertFalse(refused.exists())

    def test_ctrl_c_during_download_removes_only_that_partial(self):
        """Ctrl+C during a download leaves no red line and removes that temp file.

        The script registers an exit handler before curl runs, and that handler
        deletes only this attempt. On POSIX, a local trickle is canceled while
        curl is still writing. PowerShell stops before finally, so the red line
        never appears. Another temp file with the same prefix stays. Windows
        CI has no process group to signal, so it only checks the script shape.
        """
        install = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        save = install.split("function Save-ReleaseFile", 1)[1].split("function Save-ReleaseFileUnlessCurrent", 1)[0]
        self.assertIn("PowerShell.Exiting", save)
        self.assertIn("Remove-Item -LiteralPath $partPath -Force", save)
        self.assertLess(save.index("PowerShell.Exiting"), save.index("& $curl.Source"))
        self.assertIn(".GetNewClosure()", save)
        if os.name != "posix":
            return
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        root = self.root / "ctrl-c-download"
        root.mkdir()
        server = root / "slow.py"
        server.write_text(
            "import socket, time\n"
            "s = socket.socket()\n"
            "s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)\n"
            "s.bind(('127.0.0.1', 0))\n"
            "s.listen(1)\n"
            "print('PORT %s' % s.getsockname()[1], flush=True)\n"
            "c, _ = s.accept()\n"
            "c.recv(200)\n"
            "c.sendall(b'HTTP/1.1 200 OK\\r\\nContent-Length: 900000\\r\\n\\r\\n')\n"
            "try:\n"
            "    for _ in range(500):\n"
            "        c.send(b'z' * 1000)\n"
            "        time.sleep(0.01)\n"
            "except Exception:\n"
            "    pass\n"
            "finally:\n"
            "    try:\n"
            "        c.shutdown(socket.SHUT_RDWR)\n"
            "    except Exception:\n"
            "        pass\n"
            "    c.close()\n",
            encoding="utf-8",
        )
        script = root / "dl.ps1"
        script.write_text(
            "$ErrorActionPreference = 'Stop'\n"
            "$partPath = Join-Path ([IO.Path]::GetTempPath()) ('muse-app-mirror-part-' + [IO.Path]::GetRandomFileName())\n"
            "Set-Content -LiteralPath $env:M432_MARK -Value $partPath -Encoding ascii\n"
            "$other = Join-Path ([IO.Path]::GetTempPath()) ('muse-app-mirror-part-' + [IO.Path]::GetRandomFileName())\n"
            "Set-Content -LiteralPath $other -Value 'other-download' -Encoding ascii\n"
            "Set-Content -LiteralPath $env:M432_OTHER -Value $other -Encoding ascii\n"
            "if (Get-Command -Name Register-EngineEvent -ErrorAction SilentlyContinue) {\n"
            "  $null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -Action {\n"
            "    if ($partPath -and (Test-Path -LiteralPath $partPath)) {\n"
            "      Remove-Item -LiteralPath $partPath -Force -ErrorAction SilentlyContinue\n"
            "    }\n"
            "  }.GetNewClosure()\n"
            "}\n"
            "& curl --fail --output $partPath $env:M432_URL\n"
            "Write-Host 'AFTER_CURL'\n",
            encoding="utf-8",
        )
        # The handler above is the same shape as Save-ReleaseFile. Drive it
        # with a local trickle so the official package is never downloaded.
        server_proc = subprocess.Popen(
            [sys.executable, str(server)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        port_line = server_proc.stdout.readline().strip()
        server_proc.stdout.close()
        self.assertTrue(port_line.startswith("PORT "), port_line)
        port = port_line.split()[1]
        mark = root / "part.txt"
        other_mark = root / "other.txt"
        env = os.environ.copy()
        env["M432_URL"] = "http://127.0.0.1:%s/a" % port
        env["M432_MARK"] = str(mark)
        env["M432_OTHER"] = str(other_mark)
        proc = subprocess.Popen(
            [pwsh, "-NoProfile", "-File", str(script)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        # A fixed pause races a slow PowerShell start: SIGINT can land before
        # the other temp name is written, or after curl has already finished
        # and printed AFTER_CURL. Wait until this download has a growing
        # partial, then signal that process group.
        deadline = time.monotonic() + 8
        partial_path = None
        seen = -1
        writing = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            if mark.is_file() and other_mark.is_file():
                named = mark.read_text(encoding="ascii").strip()
                if named:
                    candidate = Path(named)
                    if candidate.is_file():
                        size = candidate.stat().st_size
                        if partial_path == candidate and size > seen and size > 0:
                            writing = True
                            break
                        partial_path = candidate
                        seen = size
            time.sleep(0.02)
        if not writing:
            if proc.poll() is None:
                proc.kill()
            out, err = proc.communicate()
            self.fail("download never started writing: " + out + err)
        os.killpg(proc.pid, signal.SIGINT)
        try:
            out, err = proc.communicate(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
        finally:
            server_proc.kill()
            server_proc.wait(timeout=5)
            if server_proc.stdout is not None:
                server_proc.stdout.close()
        output = out + err
        self.assertNotIn("AFTER_CURL", output)
        self.assertNotIn("The unfinished download was removed.", output)
        self.assertTrue(mark.is_file(), output)
        partial = Path(mark.read_text(encoding="ascii").strip())
        self.assertFalse(partial.exists(), output)
        self.assertTrue(other_mark.is_file(), output)
        other = Path(other_mark.read_text(encoding="ascii").strip())
        self.assertTrue(other.is_file(), output)
        self.assertEqual(other.read_text(encoding="ascii").strip(), "other-download")
        other.unlink()

    def run_curl_download(self, exit_code, stderr=""):
        """Run one online download whose stand-in curl exits before any package lands."""
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        script_path = self.root.parent / ("curl-exit-" + self.root.name + ".ps1")
        script_path.write_text(
            "param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Args)\n"
            "if ($env:M486_CURL_STDERR) {\n"
            "    [Console]::Error.WriteLine($env:M486_CURL_STDERR)\n"
            "}\n"
            "exit ([int]$env:M378_CURL_EXIT)\n",
            encoding="utf-8",
        )
        stand_in = self.root.parent / ("curl-exit-" + self.root.name + (".cmd" if os.name == "nt" else ""))
        if os.name == "nt":
            stand_in.write_text(f'@"{pwsh}" -NoProfile -File "{script_path}" %*\r\n', encoding="utf-8")
        else:
            stand_in.write_text(
                "#!/bin/sh\n"
                f'exec "{pwsh}" -NoProfile -File "{script_path}" "$@"\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
        suffix = "status" if stderr else "plain"
        folder = self.root / f"curl-exit-{exit_code}-{suffix}-{abs(hash(stderr)) % 100000}"
        folder.mkdir()
        (folder / "SHA256SUMS-windows.txt").write_text("already here\n", encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') {
        return [pscustomobject]@{ Source = $env:M378_CURL }
    }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M378_SCRIPT -Online -VerifyOnly -Destination $env:M378_ROOT
"""
        env = self.windows_env()
        env["M378_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M378_ROOT"] = str(folder)
        env["M378_CURL"] = str(stand_in)
        env["M378_CURL_EXIT"] = str(exit_code)
        if stderr:
            env["M486_CURL_STDERR"] = stderr
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        try:
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
        finally:
            stand_in.unlink(missing_ok=True)
            script_path.unlink(missing_ok=True)
        return completed.returncode, completed.stdout + completed.stderr, folder

    def test_curl_exit_22_names_the_proxy_next_step(self):
        """Exit 22 without a status line does not guess a proxy or a rate limit."""
        code, output, folder = self.run_curl_download(22)
        self.assertEqual(code, 30, output)
        self.assertIn("curl.exe exit 22", output)
        self.assertIn("does not classify", output)
        self.assertIn("Do not turn certificate checking off", output)
        self.assertNotIn("proxy refused", output)
        self.assertNotIn("already retried", output)
        self.assertNotIn("disk is full", output)
        self.assertNotIn("TLS certificate check failed", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_curl_exit_22_splits_proxy_refusal_from_a_retried_status(self):
        """Exit 22 is not one next step. 407 was not retried. 429 and 502 were."""
        cases = (
            (
                "curl: (22) The requested URL returned error: 407",
                ("HTTP 407", "proxy refused the download", "Sign in to this network's proxy"),
                ("already retried", "before any retry"),
            ),
            (
                "curl: (22) The requested URL returned error: 403",
                ("HTTP 403", "before any retry", "not a rate limit"),
                ("proxy refused", "already retried"),
            ),
            (
                "curl: (22) The requested URL returned error: 429",
                ("HTTP 408, 429, 522, or 524", "does not retry this response", "one try"),
                ("after 6 attempts", "proxy refused", "before any retry"),
            ),
            (
                "curl: (22) The requested URL returned error: 408",
                ("does not retry this response", "one try"),
                ("after 6 attempts", "proxy refused"),
            ),
            (
                "curl: (22) The requested URL returned error: 502",
                ("after 6 attempts", "HTTP 500, 502, 503, or 504", "already retried", "not a proxy refusal"),
                ("HTTP 403", "proxy refused", "one try"),
            ),
            (
                "curl: (22) The requested URL returned error: 401",
                ("does not classify",),
                ("proxy refused", "already retried", "before any retry"),
            ),
        )
        for stderr, present, absent in cases:
            code, output, folder = self.run_curl_download(22, stderr)
            self.assertEqual(code, 30, output)
            for phrase in present:
                self.assertIn(phrase, output)
            for phrase in absent:
                self.assertNotIn(phrase, output)
            self.assertNotIn("Verifying package checksums", output)
            self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_curl_exit_60_names_the_tls_next_step(self):
        """A failed TLS check is one try. Windows 10 curl does not retry exit 60."""
        code, output, folder = self.run_curl_download(60)
        self.assertEqual(code, 30, output)
        self.assertIn("curl.exe exit 60", output)
        self.assertIn("does not retry a TLS certificate check", output)
        self.assertIn("one try", output)
        self.assertNotIn("after 6 attempts", output)
        self.assertIn("The TLS certificate check failed.", output)
        self.assertIn("Do not turn certificate checking off", output)
        self.assertIn("do not bypass this network's policy", output)
        self.assertIn("Ask whoever runs this network to fix the TLS certificate", output)
        self.assertIn("This is not a full disk", output)
        self.assertNotIn("proxy refused", output)
        self.assertNotIn("Free space", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_curl_exit_23_names_only_the_full_disk(self):
        """Exit 23 is one disk-full try. It does not mention a proxy or a TLS certificate."""
        code, output, folder = self.run_curl_download(23)
        self.assertEqual(code, 30, output)
        self.assertIn("curl.exe exit 23", output)
        self.assertIn("does not retry a write that the disk could not finish", output)
        self.assertIn("one try", output)
        self.assertNotIn("after 6 attempts", output)
        self.assertIn("disk is full", output)
        self.assertIn("Free space for the Muse package", output)
        self.assertNotIn("proxy refused", output)
        self.assertNotIn("TLS certificate", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_powershell_7_native_error_preference_keeps_curl_exit_30(self):
        """PowerShell 7 must not turn curl's non-zero exit into an uncaught exit 1.

        With PSNativeCommandUseErrorActionPreference, a native command that
        exits 22 used to stop the statement before the red text. The window
        then exited 1, which the one-line command already uses for a throw.
        The preference stays on for the caller. curl still exits 22, and the
        script still stops at 30 with the HTTP 403 next step.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        script_path = self.root.parent / ("curl-pref-" + self.root.name + ".ps1")
        script_path.write_text(
            "param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Args)\n"
            "[Console]::Error.WriteLine('curl: (22) The requested URL returned error: 403')\n"
            "if ($PSNativeCommandUseErrorActionPreference -eq $true) { exit 91 }\n"
            "exit 22\n",
            encoding="utf-8",
        )
        stand_in = self.root.parent / ("curl-pref-" + self.root.name + (".cmd" if os.name == "nt" else ""))
        if os.name == "nt":
            stand_in.write_text(f'@"{pwsh}" -NoProfile -File "{script_path}" %*\r\n', encoding="utf-8")
        else:
            stand_in.write_text(
                "#!/bin/sh\n"
                f'exec "{pwsh}" -NoProfile -File "{script_path}" "$@"\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
        folder = self.root / "curl-pref"
        folder.mkdir()
        (folder / "SHA256SUMS-windows.txt").write_text("already here\n", encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') {
        return [pscustomobject]@{ Source = $env:M633_CURL }
    }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M633_SCRIPT -Online -VerifyOnly -Destination $env:M633_ROOT
if ($PSNativeCommandUseErrorActionPreference -ne $true) {
    throw 'native preference was not restored'
}
"""
        env = self.windows_env()
        env["M633_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M633_ROOT"] = str(folder)
        env["M633_CURL"] = str(stand_in)
        try:
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
        finally:
            stand_in.unlink(missing_ok=True)
            script_path.unlink(missing_ok=True)
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 30, output)
        self.assertIn("curl.exe exit 22, HTTP 403", output)
        self.assertIn("before any retry", output)
        self.assertNotIn("native preference was not restored", output)
        self.assertNotIn("ProgramExitedWithNonZeroCode", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_curl_exit_6_names_github_unreachable(self):
        """Exit 6, 5, and 28 are six tries on Windows 10 curl 7.55.1."""
        code, output, folder = self.run_curl_download(6)
        self.assertEqual(code, 30, output)
        self.assertIn("curl.exe exit 6", output)
        self.assertIn("after 6 attempts", output)
        self.assertIn("retries a name that could not be resolved", output)
        self.assertIn("Check the network connection and run the same command again.", output)
        self.assertNotIn("did not retry this failure", output)
        self.assertNotIn("one try", output)
        self.assertNotIn("proxy refused", output)
        self.assertNotIn("TLS certificate", output)
        self.assertNotIn("disk is full", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")
        for curl_exit in (5, 28):
            code, output, folder = self.run_curl_download(curl_exit)
            self.assertEqual(code, 30, output)
            self.assertIn(f"curl.exe exit {curl_exit}", output)
            self.assertIn("after 6 attempts", output)
            self.assertIn("already retried this failure", output)
            self.assertNotIn("leaves those at one try", output)
            self.assertNotIn("did not retry this failure", output)
            self.assertNotIn("proxy refused", output)
            self.assertNotIn("TLS certificate", output)
            self.assertNotIn("disk is full", output)
            self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_webrequest_failure_stops_with_exit_30_and_keeps_matching_files(self):
        """Without curl, a failed download is red text and exit 30, not an uncaught throw.

        A checksum list already in the folder stays. The partial file is removed.
        Verification does not start.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "webrequest-down"
        folder.mkdir()
        (folder / "SHA256SUMS-windows.txt").write_text("already here\n", encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $env:M331_PARTIAL -Value $OutFile -Encoding ascii
    Set-Content -LiteralPath $OutFile -Value 'partial' -Encoding ascii
    throw 'The remote name could not be resolved: github.com'
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M331_SCRIPT -Online -VerifyOnly -Destination $env:M331_ROOT
"""
        marker = self.root / "webrequest-partial.txt"
        env = self.windows_env()
        env["M331_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M331_ROOT"] = str(folder)
        env["M331_PARTIAL"] = str(marker)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 30, output)
        self.assertIn("Could not download SHA256SUMS-windows.txt.", output)
        self.assertIn("Check the network connection and run the same command again.", output)
        self.assertIn("The unfinished download was removed.", output)
        self.assertIn("Files that already match are kept.", output)
        self.assertIn("No package was installed.", output)
        self.assertIn("The remote name could not be resolved: github.com", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")
        self.assertTrue(marker.is_file(), output)
        partial = Path(marker.read_text(encoding="ascii").strip())
        self.assertFalse(partial.exists(), output)

    def test_webrequest_download_failure_hides_a_local_path(self):
        """Without curl, a download error names the temp file. That path stays off the red line."""
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "webrequest-path"
        folder.mkdir()
        (folder / "SHA256SUMS-windows.txt").write_text("already here\n", encoding="utf-8")
        leaked = r"C:\Users\alice\AppData\Local\Temp\muse-app-mirror-part-secret.part"
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    throw ("Could not write " + $env:M588_LEAK)
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M588_SCRIPT -Online -VerifyOnly -Destination $env:M588_ROOT
"""
        env = os.environ.copy()
        env["M588_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M588_ROOT"] = str(folder)
        env["M588_LEAK"] = leaked
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 30, output)
        self.assertIn("Could not download SHA256SUMS-windows.txt.", output)
        self.assertIn("[local path]", output)
        self.assertIn("muse-app-mirror-part-secret.part", output)
        self.assertNotIn("alice", output)
        self.assertNotIn(r"C:\Users", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_repeat_download_removes_only_the_unfinished_file(self):
        """A second download that stops deletes its partial and keeps a match.

        The checksum list already matches, so it stays. The package body is a
        short unfinished file. Exit 30 names that this copy was removed. The
        random partial is gone, and verification does not start.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "repeat-download"
        folder.mkdir()
        sums = "already here\n"
        (folder / "SHA256SUMS-windows.txt").write_text(sums, encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    $name = [IO.Path]::GetFileName(([Uri]$Uri).AbsolutePath)
    if ($name -eq 'SHA256SUMS-windows.txt') {
        Set-Content -LiteralPath $OutFile -Value $env:M383_SUMS -Encoding ascii
        return
    }
    Set-Content -LiteralPath $env:M383_PARTIAL -Value $OutFile -Encoding ascii
    Set-Content -LiteralPath $OutFile -Value 'partial' -Encoding ascii
    throw 'The download was interrupted.'
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M383_SCRIPT -Online -VerifyOnly -Destination $env:M383_ROOT
"""
        marker = self.root / "repeat-partial.txt"
        env = os.environ.copy()
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        env["M383_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M383_ROOT"] = str(folder)
        env["M383_PARTIAL"] = str(marker)
        env["M383_SUMS"] = sums
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 30, output)
        self.assertIn("Could not download release-manifest.json.", output)
        self.assertIn("The unfinished download was removed.", output)
        self.assertIn("The download was interrupted.", output)
        self.assertIn("Files that already match are kept.", output)
        self.assertNotIn("Verifying package checksums", output)
        kept = (folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8")
        self.assertEqual(kept.strip(), "already here")
        self.assertNotIn("partial", kept)
        self.assertFalse((folder / "release-manifest.json").exists(), output)
        self.assertTrue(marker.is_file(), output)
        partial = Path(marker.read_text(encoding="ascii").strip())
        self.assertFalse(partial.exists(), output)
        self.assertEqual([path.name for path in folder.iterdir()], ["SHA256SUMS-windows.txt"])

class InstallScriptOfflineSimulationTests(unittest.TestCase):
    def test_chinese_space_folder_verifies_and_a_long_path_names_the_next_step(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "下载 目录"
        folder.mkdir()
        payload = b"muse-fixture"
        digest = __import__("hashlib").sha256(payload).hexdigest()
        bundle = "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle"
        (folder / bundle).write_bytes(payload)
        (folder / "SHA256SUMS-windows.txt").write_text(
            digest + "  " + bundle + "\n",
            encoding="utf-8",
        )
        manifest = {
            "windows": {
                "packageMoniker": "Facebook.Muse_9.9.9.9_neutral_~_fixture",
                "fileName": bundle,
                "sha256": digest,
                "minWindowsVersion": "10.0.17763.0",
            }
        }
        (folder / "release-manifest.json").write_text(
            __import__("json").dumps(manifest),
            encoding="utf-8",
        )
        runner = """
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
& $env:M379_SCRIPT -VerifyOnly -Destination $env:M379_ROOT
"""
        env = os.environ.copy()
        env["M379_SCRIPT"] = str(self.script)
        env["M379_ROOT"] = str(folder)
        verified = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        verified_text = verified.stdout + verified.stderr
        self.assertEqual(verified.returncode, 0, verified_text)
        self.assertIn("Success: the files in this folder match this release.", verified_text)
        self.assertIn(bundle, verified_text)

        blocked = self.root / "长路径" / "下载 目录"
        blocked.mkdir(parents=True)
        # A shell script named curl.exe keeps Windows from reading the status
        # file. This stand-in only prints 200, the same shape as the tag lookup.
        status_script = self.root / "tag-status.ps1"
        status_script.write_text("[Console]::Out.Write('200')\nexit 0\n", encoding="utf-8")
        stand_in = self.root / ("tag-status.cmd" if os.name == "nt" else "tag-status")
        if os.name == "nt":
            stand_in.write_text(f'@"{pwsh}" -NoProfile -File "{status_script}" %*\r\n', encoding="utf-8")
        else:
            stand_in.write_text(
                "#!/bin/sh\n" + f'exec "{pwsh}" -NoProfile -File "{status_script}" "$@"\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
        create_runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return [pscustomobject]@{ Source = $env:M379_CURL } }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:New-Item {
    param(
        [string]$ItemType,
        [switch]$Force,
        [string]$Path
    )
    throw "The specified path is too long."
}
& $env:M379_SCRIPT -Online -ReleaseTag muse-app-9.9.9.9 -VerifyOnly -Destination $env:M379_BLOCKED
"""
        env["M379_BLOCKED"] = str(blocked)
        env["M379_CURL"] = str(stand_in)
        created = subprocess.run(
            [pwsh, "-NoProfile", "-Command", create_runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        created_text = created.stdout + created.stderr
        self.assertEqual(created.returncode, 35, created_text)
        self.assertIn("because this path is too long", created_text)
        self.assertIn("Chinese characters and spaces in the folder name are fine.", created_text)
        self.assertNotIn("Downloading release files", created_text)
        self.assertEqual(list(blocked.iterdir()), [])

        save_runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Move-Item {
    param(
        [string]$LiteralPath,
        [string]$Destination,
        [switch]$Force
    )
    throw "Could not find a part of the path because the specified path is too long."
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $OutFile -Value 'checksum' -Encoding ascii
}
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') {
        if ($env:M379_CURL) { return [pscustomobject]@{ Source = $env:M379_CURL } }
        return $null
    }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
& $env:M379_SCRIPT -Online -ReleaseTag muse-app-9.9.9.9 -VerifyOnly -Destination $env:M379_BLOCKED
"""
        env.pop("M379_CURL", None)
        saved = subprocess.run(
            [pwsh, "-NoProfile", "-Command", save_runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        saved_text = saved.stdout + saved.stderr
        self.assertEqual(saved.returncode, 35, saved_text)
        self.assertIn("because this folder's path is too long", saved_text)
        self.assertIn("Chinese characters and spaces in the folder name are fine.", saved_text)
        self.assertIn("SHA256SUMS-windows.txt", saved_text)
        self.assertNotIn("download  Facebook.Muse", saved_text)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.script = ROOT / "scripts" / "install-windows.ps1"

    def tearDown(self):
        self.temp.cleanup()

    def run_online(self, destination, strict=False, free_bytes=None, interrupt=False):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        prefix = "Set-StrictMode -Version Latest\n" if strict else ""
        runner = prefix + r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    if ($env:M311_INTERRUPT -eq '1' -and [string]$Uri -like '*SHA256SUMS-windows.txt') {
        Set-Content -LiteralPath $env:M311_PARTIAL -Value $OutFile -Encoding ascii
        Set-Content -LiteralPath $OutFile -Value 'partial' -Encoding ascii
        throw 'The download was interrupted.'
    }
    throw "offline fixture refused $Uri"
}
if ($env:M311_FREE) {
    function global:Get-PSDrive {
        param([string]$Name)
        return [pscustomobject]@{ Name = $Name; Free = [int64]$env:M311_FREE }
    }
}
& $env:M311_SCRIPT -Online -VerifyOnly -Destination $env:M311_ROOT
"""
        env = os.environ.copy()
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        env["M311_SCRIPT"] = str(self.script)
        env["M311_ROOT"] = str(destination)
        if free_bytes is not None:
            env["M311_FREE"] = str(free_bytes)
        marker = self.root / "partial-path.txt"
        if interrupt:
            env["M311_INTERRUPT"] = "1"
            env["M311_PARTIAL"] = str(marker)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        return completed.returncode, completed.stdout + completed.stderr

    def test_strict_mode_continues_when_the_path_root_is_not_a_drive(self):
        """A root that is not a drive letter must not throw before the download."""
        folder = self.root / "muse 目录"
        code, output = self.run_online(folder, strict=True)
        self.assertNotIn("Get-PSDrive", output)
        self.assertNotIn("Cannot validate argument", output)
        self.assertIn("Downloading release files", output)
        self.assertIn("offline fixture refused", output)
        self.assertNotEqual(code, 36, output)
        self.assertFalse(folder.exists())

    def run_drive_space(self, free_bytes, folder_root="C:\\", temp_root=None, free_by_name=None):
        """Run the script's own free-space test against a drive letter or share.

        POSIX PowerShell resolves a download folder to "/" before that test,
        so the folder path never reaches it. The commands below are copied
        from the script and use the same Get-PSDrive result. The temp root
        is the script's own GetTempPath stand-in.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        script = self.script.read_text(encoding="utf-8")
        start = script.index("$spaceRoots = @(")
        end = script.index("$downloadBase = Get-ReleaseDownloadBase", start)
        body = script[start:end].replace(
            "[System.IO.Path]::GetTempPath()",
            "$env:M311_TEMP_PATH",
        ).replace(
            "[System.IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $TargetDirectory).Path)",
            "$env:M311_ROOT_PATH",
        ).replace(
            "[System.IO.Path]::GetPathRoot($env:M311_TEMP_PATH)",
            "$env:M311_TEMP_PATH",
        )
        if temp_root is None:
            temp_root = folder_root
        runner = (
            "$ErrorActionPreference = 'Stop'\n"
            "Set-StrictMode -Version Latest\n"
            "function global:Get-PSDrive {\n"
            "    param([string]$Name)\n"
            "    $free = [int64]$env:M311_FREE\n"
            "    if ($env:M311_FREE_MAP) {\n"
            "        foreach ($pair in $env:M311_FREE_MAP.Split('|')) {\n"
            "            $parts = $pair.Split('=')\n"
            "            if ($parts[0] -eq $Name) { $free = [int64]$parts[1] }\n"
            "        }\n"
            "    }\n"
            "    return [pscustomobject]@{ Name = $Name; Free = $free }\n"
            "}\n"
            "function Stop-Install {\n"
            "    param([int]$Code, [string]$Message)\n"
            "    Write-Output $Message\n"
            "    exit $Code\n"
            "}\n"
            + body
            + "Write-Output 'SPACE-OK'\n"
        )
        env = os.environ.copy()
        env["M311_FREE"] = str(free_bytes)
        env["M311_ROOT_PATH"] = folder_root
        env["M311_TEMP_PATH"] = temp_root
        if free_by_name:
            env["M311_FREE_MAP"] = "|".join(f"{name}={amount}" for name, amount in free_by_name.items())
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        return completed.returncode, completed.stdout + completed.stderr

    def test_low_space_on_a_drive_letter_still_stops(self):
        """A lettered drive with under 700 MB free still stops before any download."""
        code, output = self.run_drive_space(100 * 1024 * 1024)
        self.assertEqual(code, 36, output)
        self.assertIn("Not enough free disk space", output)
        self.assertIn("Free at least 700 MB", output)
        self.assertIn("C:\\", output)
        self.assertNotIn("SPACE-OK", output)

    def test_enough_space_on_a_drive_letter_reaches_the_download(self):
        """A lettered drive with 700 MB free is not stopped by the space check."""
        code, output = self.run_drive_space(700 * 1024 * 1024)
        self.assertEqual(code, 0, output)
        self.assertIn("SPACE-OK", output)
        self.assertNotIn("Not enough free disk space", output)

    def test_low_space_on_a_share_names_that_share(self):
        """A UNC destination with under 700 MB free stops before the download."""
        code, output = self.run_drive_space(100 * 1024 * 1024, folder_root="\\\\files\\muse\\")
        self.assertEqual(code, 36, output)
        self.assertIn("Not enough free disk space", output)
        self.assertIn("Free at least 700 MB on \\\\files\\muse\\", output)
        self.assertNotIn("SPACE-OK", output)

    def test_low_space_on_the_temp_disk_stops_before_download(self):
        """The download is written in TEMP first, so a full temp disk stops too."""
        code, output = self.run_drive_space(
            700 * 1024 * 1024,
            folder_root="D:\\",
            temp_root="C:\\Temp\\",
            free_by_name={"D": 700 * 1024 * 1024, "C": 100 * 1024 * 1024},
        )
        self.assertEqual(code, 36, output)
        self.assertIn("Not enough free disk space", output)
        self.assertIn("Free at least 700 MB on C:\\", output)
        self.assertNotIn("Free at least 700 MB on D:\\", output)
        self.assertNotIn("SPACE-OK", output)

    def test_same_disk_for_destination_and_temp_is_checked_once(self):
        """One disk that holds both the folder and TEMP is not failed twice."""
        code, output = self.run_drive_space(700 * 1024 * 1024, folder_root="C:\\", temp_root="C:\\Temp\\")
        self.assertEqual(code, 0, output)
        self.assertIn("SPACE-OK", output)
        self.assertNotIn("Not enough free disk space", output)

    def test_short_download_stops_with_exit_31_before_checksums(self):
        """A package shorter than the manifest size stops at exit 31.

        The checksum list is already on disk. Verification does not start,
        and the short package is not left in the folder. The folder itself
        already existed, so a later failure does not delete it.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "short-package"
        folder.mkdir()
        sums = "aa" * 32 + "  Facebook.Muse_1.2.3.4_neutral_._x.msixbundle\n"
        manifest = (
            '{"product":{"packageIdentity":"Facebook.Muse"},'
            '"windows":{"fileName":"Facebook.Muse_1.2.3.4_neutral_._x.msixbundle",'
            '"contentLength":99999}}'
        )
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value $env:M344_PROCESSOR
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value $env:M344_WOW
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    $name = [IO.Path]::GetFileName(([Uri]$Uri).AbsolutePath)
    if ($name -eq 'SHA256SUMS-windows.txt') {
        Set-Content -LiteralPath $OutFile -Value $env:M327_SUMS -Encoding ascii
        return
    }
    if ($name -eq 'release-manifest.json') {
        Set-Content -LiteralPath $OutFile -Value $env:M327_MANIFEST -Encoding ascii
        return
    }
    Set-Content -LiteralPath $OutFile -Value 'short' -Encoding ascii
}
function global:Get-PSDrive {
    param([string]$Name)
    return $null
}
& $env:M327_SCRIPT -Online -VerifyOnly -Destination $env:M327_ROOT
"""
        env = os.environ.copy()
        env["M344_PROCESSOR"] = "AMD64"
        env["M344_WOW"] = ""
        env["M327_SCRIPT"] = str(self.script)
        env["M327_ROOT"] = str(folder)
        env["M327_SUMS"] = sums
        env["M327_MANIFEST"] = manifest
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 31, output)
        self.assertIn("Downloaded Facebook.Muse_1.2.3.4_neutral_._x.msixbundle is ", output)
        self.assertNotIn("is 99999 bytes", output)
        self.assertIn("the release lists 99999", output)
        self.assertIn("No package was installed.", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertTrue((folder / "SHA256SUMS-windows.txt").is_file())
        self.assertFalse((folder / "Facebook.Muse_1.2.3.4_neutral_._x.msixbundle").exists())

    def test_failed_online_install_removes_its_lock_and_new_folder(self):
        """A failed online install removes the lock and a folder this run created.

        The checksum list can land, and the next file can still fail. Exit 30
        stops before any package is registered. The install lock is only a
        temp file for this attempt, so it does not stay after the process
        exits. A destination that did not exist before this run is removed
        with the files this attempt wrote. A file that was already next to
        that folder stays.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "failed-online"
        neighbor = self.root / "neighbor-not-ours.txt"
        neighbor.write_text("keep-me", encoding="ascii")
        before = {path.name for path in Path(tempfile.gettempdir()).glob("muse-app-mirror-*.lock")}
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    $name = [IO.Path]::GetFileName(([Uri]$Uri).AbsolutePath)
    if ($name -eq 'SHA256SUMS-windows.txt') {
        Set-Content -LiteralPath $OutFile -Value 'checksum-new' -Encoding ascii
        return
    }
    Set-Content -LiteralPath $OutFile -Value 'partial' -Encoding ascii
    throw 'The download was interrupted.'
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M551_SCRIPT -Online -VerifyOnly -Destination $env:M551_ROOT
"""
        env = os.environ.copy()
        env["M551_SCRIPT"] = str(self.script)
        env["M551_ROOT"] = str(folder)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 30, output)
        self.assertIn("The unfinished download was removed.", output)
        self.assertIn("No package was installed.", output)
        self.assertFalse(folder.exists(), output)
        self.assertEqual(neighbor.read_text(encoding="ascii"), "keep-me")
        after = {path.name for path in Path(tempfile.gettempdir()).glob("muse-app-mirror-*.lock")}
        self.assertEqual(after - before, set(), output)

    def test_interrupted_download_removes_the_partial_file(self):
        """A download that stops leaves no partial file in the temp directory."""
        folder = self.root / "interrupted"
        code, output = self.run_online(folder, strict=True, interrupt=True)
        self.assertNotEqual(code, 0, output)
        self.assertIn("The download was interrupted.", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertFalse(folder.exists())
        marker = self.root / "partial-path.txt"
        self.assertTrue(marker.is_file(), output)
        partial = Path(marker.read_text(encoding="ascii").strip())
        self.assertFalse(partial.exists(), output)


    def test_read_only_folder_and_a_file_in_use_name_different_next_steps(self):
        """A read-only download folder and a file held open are not the same stop.

        Mode 0555 refuses the write and stays at exit 33. A sharing violation
        while replacing a file is exit 38. The red text names the open file,
        says to close preview and wait for an antivirus scan, and does not
        say the path is too long. Neither case starts verifying packages.
        """
        if os.name != "posix":
            self.skipTest("directory mode is planted on POSIX")
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "read-only"
        folder.mkdir()
        os.chmod(folder, 0o555)
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $OutFile -Value 'checksum-new' -Encoding ascii
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M380_SCRIPT -Online -ReleaseTag muse-app-9.9.9.9 -VerifyOnly -Destination $env:M380_ROOT
"""
        env = os.environ.copy()
        env["M380_SCRIPT"] = str(self.script)
        env["M380_ROOT"] = str(folder)
        try:
            refused = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
        finally:
            os.chmod(folder, 0o755)
        refused_text = refused.stdout + refused.stderr
        self.assertEqual(refused.returncode, 33, refused_text)
        self.assertIn("because this folder refused the write", refused_text)
        self.assertIn("add -Destination and name that folder", refused_text)
        self.assertNotIn("another program has that file open", refused_text)
        self.assertNotIn("Verifying package checksums", refused_text)
        self.assertEqual(list(folder.iterdir()), [])

        busy = self.root / "file-in-use"
        busy.mkdir()
        (busy / "SHA256SUMS-windows.txt").write_text("old\n", encoding="ascii")
        busy_runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Move-Item {
    param(
        [string]$LiteralPath,
        [string]$Destination,
        [switch]$Force
    )
    throw "The process cannot access the file because it is being used by another process."
}
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $OutFile -Value 'checksum-new' -Encoding ascii
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M380_SCRIPT -Online -ReleaseTag muse-app-9.9.9.9 -VerifyOnly -Destination $env:M380_BUSY
"""
        env["M380_BUSY"] = str(busy)
        held = subprocess.run(
            [pwsh, "-NoProfile", "-Command", busy_runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        held_text = held.stdout + held.stderr
        self.assertEqual(held.returncode, 38, held_text)
        self.assertIn("because another program has that file open", held_text)
        self.assertIn("Close Muse, File Explorer preview, and any antivirus scan of this folder", held_text)
        self.assertIn("Do not turn security software off.", held_text)
        self.assertIn("Files that already match are kept.", held_text)
        self.assertNotIn("path is too long", held_text)
        self.assertNotIn("Verifying package checksums", held_text)
        self.assertTrue((busy / "SHA256SUMS-windows.txt").is_file())

    def test_unwritable_temp_lock_is_not_another_window(self):
        """A temp folder this account cannot write is not a second window.

        The script hashes the install folder into its real temp lock path.
        Exit 14 still stops before any download. The red text says the lock
        file could not be created, and it does not tell anyone to wait.
        Windows CI does not honor a planted temp directory the same way, so
        this runs where chmod can make that temp directory unwritable.
        """
        if os.name != "posix":
            self.skipTest("temp directory permissions are planted on POSIX")
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        temp_dir = self.root / "temp"
        temp_dir.mkdir()
        os.chmod(temp_dir, 0o555)
        folder = self.root / "locked-out"
        try:
            env = os.environ.copy()
            env["TMPDIR"] = str(temp_dir)
            env["TEMP"] = str(temp_dir)
            env["TMP"] = str(temp_dir)
            env["PROCESSOR_ARCHITECTURE"] = "AMD64"
            env["PROCESSOR_ARCHITEW6432"] = ""
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-File", str(self.script), "-VerifyOnly", "-Destination", str(folder)],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
        finally:
            os.chmod(temp_dir, 0o755)
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 14, output)
        self.assertIn("Could not create the install lock for this folder", output)
        self.assertIn("This is not another window using the folder.", output)
        self.assertIn("Windows temp folder", output)
        self.assertNotIn("Another install is already using this folder.", output)
        self.assertNotIn("Wait until that window finishes", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertFalse(folder.exists())

    def test_lock_failure_does_not_share_a_local_path(self):
        """A lock that cannot be created names the temp file. That path stays off the red line.

        FileStream includes the lock path, and that path includes the account
        folder. Exit 14 still says the lock could not be created. The red
        text does not repeat the path or the account name inside it.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        folder = self.root / "lock-path"
        leaked = r"C:\Users\alice\AppData\Local\Temp\muse-app-mirror-lock-secret.lock"
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
$scriptText = [System.IO.File]::ReadAllText($env:M575_SCRIPT)
$start = $scriptText.IndexOf("function Enter-InstallLock {")
$finish = $scriptText.IndexOf("function Exit-InstallLock {")
if ($start -lt 0 -or $finish -lt $start) { throw "Enter-InstallLock was not found" }
$stub = "function Enter-InstallLock {`r`n    param([string]`$Folder)`r`n    throw ('Could not open ' + `$env:M575_LEAK)`r`n}`r`n`r`n"
$scriptText = $scriptText.Remove($start, $finish - $start).Insert($start, $stub)
$copy = Join-Path ([System.IO.Path]::GetTempPath()) ('Install-Muse-m575-' + [guid]::NewGuid().ToString() + '.ps1')
[System.IO.File]::WriteAllText($copy, $scriptText)
try {
    & $copy -VerifyOnly -Destination $env:M575_ROOT
} finally {
    Remove-Item -LiteralPath $copy -Force -ErrorAction SilentlyContinue
}
"""
        env = os.environ.copy()
        env["M575_SCRIPT"] = str(self.script)
        env["M575_ROOT"] = str(folder)
        env["M575_LEAK"] = leaked
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 14, output)
        self.assertIn("Could not create the install lock for this folder", output)
        self.assertIn("[local path]", output)
        self.assertNotIn(leaked, output)
        self.assertNotIn("alice", output)
        self.assertNotIn("AppData", output)
        self.assertNotIn("Another install is already using this folder.", output)
        self.assertNotIn("Verifying package checksums", output)
        self.assertFalse(folder.exists())

    def test_relative_destination_locks_the_powershell_folder(self):
        """A relative -Destination locks the folder PowerShell is in.

        Set-Location does not move the process working directory. The old
        lock hashed that process directory, so a window in another folder
        named pkgs could hold this window's lock. The files being checked
        are the ones next to the PowerShell location.
        """
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        process_dir = self.root / "process"
        powershell_dir = process_dir / "window"
        process_dir.mkdir()
        powershell_dir.mkdir()
        decoy = process_dir / "pkgs"
        real = powershell_dir / "pkgs"
        decoy.mkdir()
        real.mkdir()
        payload = b"relative-folder"
        digest = hashlib.sha256(payload).hexdigest()
        bundle = "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle"
        (real / bundle).write_bytes(payload)
        (real / "SHA256SUMS-windows.txt").write_text(
            digest + "  " + bundle + "\n",
            encoding="utf-8",
        )
        manifest = {
            "windows": {
                "packageMoniker": "Facebook.Muse_9.9.9.9_neutral_~_fixture",
                "fileName": bundle,
                "sha256": digest,
                "minWindowsVersion": "10.0.17763.0",
            }
        }
        (real / "release-manifest.json").write_text(
            json.dumps(manifest),
            encoding="utf-8",
        )
        (decoy / "SHA256SUMS-windows.txt").write_text("not-a-checksum\n", encoding="utf-8")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
# Hold the lock the old code built from the process directory. That folder
# is not the one this window is checking.
$decoyFull = [System.IO.Path]::GetFullPath((Join-Path ([Environment]::CurrentDirectory) 'pkgs'))
$digest = [System.Security.Cryptography.SHA256]::Create().ComputeHash(
    [System.Text.Encoding]::UTF8.GetBytes($decoyFull.TrimEnd('\', '/').ToLowerInvariant())
)
$name = ([System.BitConverter]::ToString($digest)).Replace('-', '').ToLowerInvariant().Substring(0, 32)
$lockPath = Join-Path ([System.IO.Path]::GetTempPath()) ("muse-app-mirror-" + $name + ".lock")
$held = [System.IO.File]::Open(
    $lockPath,
    [System.IO.FileMode]::OpenOrCreate,
    [System.IO.FileAccess]::ReadWrite,
    [System.IO.FileShare]::None
)
try {
    Set-Location -LiteralPath $env:M482_PS
    & $env:M482_SCRIPT -VerifyOnly -Destination 'pkgs'
} finally {
    $held.Dispose()
}
"""
        env = os.environ.copy()
        env["M482_PS"] = str(powershell_dir)
        env["M482_SCRIPT"] = str(self.script)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            cwd=process_dir,
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, output)
        self.assertIn("OK  " + bundle, output)
        self.assertIn("Nothing was installed.", output)
        self.assertNotIn("Another install is already using this folder.", output)
        self.assertNotIn("Invalid checksum line", output)
        self.assertTrue((real / "SHA256SUMS-windows.txt").is_file())
        self.assertTrue((decoy / "SHA256SUMS-windows.txt").is_file())


class ReleaseReplacementSimulationTests(unittest.TestCase):
    def files_for(self, root):
        return {path.name: path.read_bytes() for path in root.iterdir() if path.is_file() and path.name != "existing-assets.json"}

    def release_dir(self, root, version, digest):
        root.mkdir()
        package = root / f"Facebook.Muse_{version}_neutral_~_example.msixbundle"
        payload = b"package-" + version.encode("ascii")
        package.write_bytes(payload)
        if set(digest) <= set("0123456789abcdef") and len(digest) == 64:
            digest = hashlib.sha256(payload).hexdigest()
        manifest = {
            "schemaVersion": 1,
            "releaseTag": f"muse-app-{version}",
            "product": {"storeProductId": "9PPFK9B2FP5M"},
            "windows": {
                "version": version,
                "fileName": package.name,
                "sha256": digest,
                "contentLength": package.stat().st_size,
                "packageMoniker": f"Facebook.Muse_{version}_neutral_~_example",
                "architectures": ["x64"],
                "minWindowsVersion": "10.0.19041.0",
                "dependencies": [],
            },
        }
        notes = mirror_windows.render_release_notes(
            {"product": manifest["product"], "windows": manifest["windows"]}
        )
        checksums = f"{digest}  {package.name}\n"
        mirror_windows.release_notes_match_metadata(manifest, notes, checksums)
        (root / "release-manifest.json").write_bytes(json.dumps(manifest).encode("utf-8"))
        (root / "release-notes.md").write_text(notes, encoding="utf-8")
        (root / "SHA256SUMS-windows.txt").write_text(checksums, encoding="utf-8")

    def plan_for(self, root, existing_names):
        assets = root.parent / "existing-assets.json"
        assets.write_text(
            json.dumps([{"name": name, "state": "uploaded"} for name in sorted(existing_names)]),
            encoding="utf-8",
        )
        return publish_release_assets.plan_release_assets(
            assets,
            root,
            lambda filename: f"uploading-00000001-{filename}",
        )

    def test_full_replacement_then_notes_match_manifest_and_checksums(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            previous = Path(temp_dir) / "previous"
            incoming = Path(temp_dir) / "incoming"
            self.release_dir(previous, "6.31.0.0", "a" * 64)
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            plan = self.plan_for(incoming, self.files_for(previous))
            incoming_files = self.files_for(incoming)
            replaced = mirror_windows.apply_release_replacement(
                plan,
                self.files_for(previous),
                incoming_files,
            )
        self.assertEqual(set(replaced), set(incoming_files))
        manifest = json.loads(replaced["release-manifest.json"])
        notes = replaced["release-notes.md"].decode("utf-8")
        checksums = replaced["SHA256SUMS-windows.txt"].decode("utf-8")
        mirror_windows.release_notes_match_metadata(manifest, notes, checksums)
        self.assertEqual(manifest["windows"]["version"], "6.32.0.0")
        self.assertNotIn(b"package-6.31.0.0", replaced[manifest["windows"]["fileName"]])
        metadata = [item for item in plan if item["action"] == "upload" and item["name"] == "release-notes.md"]
        self.assertEqual(metadata[0]["upload_name"], "uploading-00000001-release-notes.md")
        package_upload = next(item for item in plan if item["name"] == manifest["windows"]["fileName"])
        self.assertEqual(package_upload["upload_name"], manifest["windows"]["fileName"])
        self.assertNotIn("~", package_upload["name"])
        self.assertEqual(Path(package_upload["path"]).name, package_upload["name"])

    def test_failed_upload_leaves_previous_package_notes_and_checksums(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            previous = Path(temp_dir) / "previous"
            incoming = Path(temp_dir) / "incoming"
            self.release_dir(previous, "6.31.0.0", "a" * 64)
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            current = self.files_for(previous)
            plan = self.plan_for(incoming, current)
            failed_upload = next(index for index, item in enumerate(plan) if item["action"] == "upload")
            rolled_back = mirror_windows.apply_release_replacement(
                plan,
                current,
                self.files_for(incoming),
                fail_at=failed_upload,
            )
        self.assertEqual(rolled_back, current)
        self.assertIn("6.31.0.0", rolled_back["release-notes.md"].decode("utf-8"))
        self.assertNotIn("6.32.0.0", rolled_back["release-notes.md"].decode("utf-8"))
        self.assertTrue(rolled_back["SHA256SUMS-windows.txt"].startswith(hashlib.sha256(b"package-6.31.0.0").hexdigest().encode("ascii")))

    def test_notes_stop_when_checksum_differs_from_manifest(self):
        manifest = {
            "windows": {
                "version": "6.32.0.0",
                "fileName": "package.msixbundle",
                "sha256": "d" * 64,
                "dependencies": [],
            }
        }
        notes = mirror_windows.render_release_notes(
            {
                "product": {"storeProductId": "9PPFK9B2FP5M"},
                "windows": {
                    **manifest["windows"],
                    "packageMoniker": "Facebook.Muse_6.32.0.0",
                    "architectures": ["x64"],
                    "minWindowsVersion": "10.0.19041.0",
                    "contentLength": 1,
                },
            }
        )
        with self.assertRaises(RuntimeError):
            mirror_windows.release_notes_match_metadata(
                manifest,
                notes,
                f"{'e' * 64}  package.msixbundle\n",
            )


    def test_uploaded_digest_must_match_local_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            package = Path(temp_dir) / "package.bin"
            package.write_bytes(b"official-bytes")
            digest = hashlib.sha256(b"official-bytes").hexdigest()
            publish_release_assets.uploaded_asset_matches(
                package,
                {"state": "uploaded", "size": 14, "digest": "sha256:" + digest},
            )
            with self.assertRaisesRegex(RuntimeError, "SHA-256 is"):
                publish_release_assets.uploaded_asset_matches(
                    package,
                    {"state": "uploaded", "size": 14, "digest": "sha256:" + ("ab" * 32)},
                )
            publish_release_assets.uploaded_asset_matches(
                package,
                {"state": "uploaded", "size": 14},
            )

    def test_incomplete_release_is_not_ready_for_latest(self):
        """An empty release, a starter, or a leftover uploading- name is not latest."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            incoming.mkdir()
            bundle = incoming / "Facebook.Muse_7.16.0.0_neutral_~_example.msixbundle"
            bundle.write_bytes(b"bundle")
            runtime = incoming / "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__example.appx"
            runtime.write_bytes(b"runtime")
            (incoming / "SHA256SUMS-windows.txt").write_text("sums\n", encoding="utf-8")
            assets = root / "assets.json"
            names = [
                mirror_windows.github_asset_filename(path.name)
                for path in incoming.iterdir()
            ]
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "missing"):
                publish_release_assets.release_is_ready(assets, incoming)
            partial = [{"name": names[0], "state": "uploaded"}]
            assets.write_text(json.dumps(partial), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "missing"):
                publish_release_assets.release_is_ready(assets, incoming)
            starter = [{"name": name, "state": "starter"} for name in names]
            assets.write_text(json.dumps(starter), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "missing"):
                publish_release_assets.release_is_ready(assets, incoming)
            leftover = [{"name": name, "state": "uploaded"} for name in names]
            leftover.append({"name": "uploading-deadbeef-SHA256SUMS-windows.txt", "state": "uploaded"})
            assets.write_text(json.dumps(leftover), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "leftover uploading-deadbeef-SHA256SUMS-windows.txt"):
                publish_release_assets.release_is_ready(assets, incoming)
            complete = [{"name": name, "state": "uploaded"} for name in names]
            assets.write_text(json.dumps(complete), encoding="utf-8")
            before = {path.name for path in incoming.iterdir()}
            self.assertEqual(publish_release_assets.release_is_ready(assets, incoming), 0)
            self.assertEqual({path.name for path in incoming.iterdir()}, before)
            self.assertTrue(bundle.name.startswith("Facebook.Muse_") and "~" in bundle.name)

    def test_ready_release_stops_when_checksum_does_not_match_package(self):
        """A finished name is not a finished release when its checksum names other bytes."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            package_name = "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            original = incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            original.rename(incoming / package_name)
            checksum_path = incoming / "SHA256SUMS-windows.txt"
            checksums = checksum_path.read_text(encoding="utf-8").replace(original.name, package_name)
            checksum_path.write_text(checksums, encoding="utf-8")
            manifest_path = incoming / "release-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["windows"]["fileName"] = package_name
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            notes_path = incoming / "release-notes.md"
            notes_path.write_text(
                notes_path.read_text(encoding="utf-8").replace(original.name, package_name),
                encoding="utf-8",
            )
            package = incoming / package_name
            names = sorted(path.name for path in incoming.iterdir() if path.is_file())
            assets = root / "assets.json"
            assets.write_text(
                json.dumps([{"name": name, "state": "uploaded"} for name in names]),
                encoding="utf-8",
            )
            before = {path.name: path.read_bytes() for path in incoming.iterdir()}
            self.assertEqual(publish_release_assets.release_is_ready(assets, incoming), 0)
            self.assertEqual({path.name: path.read_bytes() for path in incoming.iterdir()}, before)
            package.write_bytes(b"other-bytes")
            with self.assertRaisesRegex(RuntimeError, "checksum does not match"):
                publish_release_assets.release_is_ready(assets, incoming)
            self.assertEqual(package.read_bytes(), b"other-bytes")
            package.write_bytes(before[package_name])
            checksum_path.write_text(
                "not-a-sha256-digest".ljust(64, "x") + f"  {package_name}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "checksum does not match"):
                publish_release_assets.release_is_ready(assets, incoming)
            self.assertEqual(package.read_bytes(), before[package_name])
            self.assertIn("not-a-sha256-digest", checksum_path.read_text(encoding="utf-8"))

    def test_ready_release_stops_when_release_text_passes_one_mebibyte(self):
        """A checksum, manifest, or notes file past 1 MiB is not a finished release."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            package_name = "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            original = incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            original.rename(incoming / package_name)
            for metadata_name in ("SHA256SUMS-windows.txt", "release-manifest.json", "release-notes.md"):
                metadata_path = incoming / metadata_name
                metadata_path.write_text(
                    metadata_path.read_text(encoding="utf-8").replace(original.name, package_name),
                    encoding="utf-8",
                )
            names = sorted(path.name for path in incoming.iterdir() if path.is_file())
            assets = root / "assets.json"
            assets.write_text(
                json.dumps([{"name": name, "state": "uploaded"} for name in names]),
                encoding="utf-8",
            )
            self.assertEqual(publish_release_assets.release_is_ready(assets, incoming), 0)
            checksum_path = incoming / "SHA256SUMS-windows.txt"
            original_checksum = checksum_path.read_bytes()
            checksum_path.write_bytes(original_checksum + b"\n" + (b" " * (1024 * 1024)))
            self.assertGreater(checksum_path.stat().st_size, 1024 * 1024)
            before = {path.name: path.read_bytes() for path in incoming.iterdir()}
            with self.assertRaisesRegex(RuntimeError, "more than 1048576 bytes"):
                publish_release_assets.release_is_ready(assets, incoming)
            self.assertEqual({path.name: path.read_bytes() for path in incoming.iterdir()}, before)
            checksum_path.write_bytes(original_checksum)
            notes_path = incoming / "release-notes.md"
            notes_path.write_bytes(notes_path.read_bytes() + (b" " * (1024 * 1024)))
            with self.assertRaisesRegex(RuntimeError, "more than 1048576 bytes"):
                publish_release_assets.release_is_ready(assets, incoming)
            self.assertGreater(notes_path.stat().st_size, 1024 * 1024)

    def test_asset_list_past_one_mebibyte_is_not_parsed(self):
        """An asset list past 1 MiB is not the list of names and states."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            assets = root / "assets.json"
            assets.write_bytes(b"[" + (b" " * (1024 * 1024)) + b"]")
            self.assertGreater(assets.stat().st_size, 1024 * 1024)
            before = assets.read_bytes()
            with self.assertRaisesRegex(RuntimeError, "more than 1048576 bytes"):
                publish_release_assets.plan_release_assets(assets, incoming)
            with self.assertRaisesRegex(RuntimeError, "more than 1048576 bytes"):
                publish_release_assets.release_is_ready(assets, incoming)
            self.assertEqual(assets.read_bytes(), before)

    def test_ready_release_stops_when_manifest_names_another_package(self):
        """Checksummed files are not a release when the manifest names other bytes."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            package_name = "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            original = incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            original.rename(incoming / package_name)
            for metadata_name in ("SHA256SUMS-windows.txt", "release-manifest.json", "release-notes.md"):
                metadata_path = incoming / metadata_name
                metadata_path.write_text(
                    metadata_path.read_text(encoding="utf-8").replace(original.name, package_name),
                    encoding="utf-8",
                )
            manifest_path = incoming / "release-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["windows"]["fileName"] = "other-package.msixbundle"
            manifest["windows"]["sha256"] = "ab" * 32
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            names = sorted(path.name for path in incoming.iterdir() if path.is_file())
            assets = root / "assets.json"
            assets.write_text(
                json.dumps([{"name": name, "state": "uploaded"} for name in names]),
                encoding="utf-8",
            )
            before = {path.name: path.read_bytes() for path in incoming.iterdir()}
            with self.assertRaisesRegex(RuntimeError, "manifest does not match"):
                publish_release_assets.release_is_ready(assets, incoming)
            self.assertEqual({path.name: path.read_bytes() for path in incoming.iterdir()}, before)

    def test_publish_step_holds_latest_until_the_release_is_complete(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        publish = workflow.split("      - name: Publish GitHub Release\n", 1)[1]
        publish = publish.split("\n      - name:", 1)[0]
        created = publish.index("gh release create $env:RELEASE_TAG --prerelease")
        marked = publish.index("gh release edit $env:RELEASE_TAG --prerelease=false --latest")
        ready = publish.rindex("--require-complete")
        self.assertLess(created, ready)
        self.assertLess(ready, marked)
        self.assertLess(publish.index("$_.name.StartsWith('uploading-')"), ready)
        self.assertEqual(publish.count("--require-complete"), 1)
        self.assertNotIn("gh release edit $env:RELEASE_TAG --prerelease --title", publish)
        early = publish.index("$_.action -eq 'upload' -and $_.upload_name -eq $action.name")
        upload = publish.index("$_.action -eq 'upload' })) {", early)
        finished_delete = publish.index(
            "$_.action -eq 'delete' -and -not $_.name.StartsWith('uploading-')",
            upload,
        )
        self.assertLess(early, upload)
        self.assertLess(upload, finished_delete)
        self.assertIn("if ($reused.Count -eq 0) { continue }", publish)
        asset_rows = publish.index("$assetRows = @(gh release view")
        asset_join = publish.index("$assetJson = '[' + ($assetRows -join ',') + ']'", asset_rows)
        self.assertLess(asset_rows, publish.index("GitHub returned no release assets, so this publish cannot tell a new release from an empty response.", asset_rows))
        self.assertLess(publish.index("GitHub returned no release assets, so this publish cannot tell a new release from an empty response.", asset_rows), asset_join)
        ready_rows = publish.index("$readyRows = @(gh release view")
        ready_join = publish.index("$readyJson = '[' + ($readyRows -join ',') + ']'", ready_rows)
        self.assertLess(ready_rows, publish.index("GitHub returned no release assets, so this publish cannot tell a finished release from an empty response.", ready_rows))
        self.assertLess(publish.index("GitHub returned no release assets, so this publish cannot tell a finished release from an empty response.", ready_rows), ready_join)
        self.assertLess(ready_join, ready)

    def test_architecture_says_digest_stops_before_old_asset_delete(self):
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        publish = architecture.split("## 发布", 1)[1].split("## 定时与失败", 1)[0]
        self.assertIn("响应里的 `digest` 若是 `sha256:`，还必须等于刚上传的本地文件", publish)
        self.assertIn("校验清单每一行都是 64 位哈希、两个空格和一个文件名，manifest 和发布说明一致、文件字节也对得上之后，才取消预发布并标成 latest", publish)
        self.assertIn("不是 64 位哈希的校验行也停，不标 latest", publish)
        self.assertIn("不相等就停在这一步，不删除同名的旧资产", publish)
        self.assertIn("没有 `digest` 时仍只核 `state` 和字节数", publish)
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        publish = workflow.split("      - name: Publish GitHub Release\n", 1)[1].split("\n      - name:", 1)[0]
        checked = publish.index("publisher.uploaded_asset_matches")
        same_name_delete = publish.index(
            "$_.action -eq 'delete' -and -not $_.name.StartsWith('uploading-')",
            checked,
        )
        self.assertLess(checked, same_name_delete)
        rename_at = publish.index("$_.action -eq 'rename'")
        self.assertLess(same_name_delete, rename_at)
        leftover_delete = publish.index("$_.action -eq 'delete' -and $_.name.StartsWith('uploading-')")
        self.assertLess(rename_at, leftover_delete)

    def test_cli_adds_local_paths_for_each_upload(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            assets = root / "existing-assets.json"
            assets.write_text(
                json.dumps(
                    [{"name": name, "state": "uploaded"} for name in self.files_for(incoming)]
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            with mock.patch("sys.stdout", stdout):
                code = publish_release_assets.main(
                    ["--assets", str(assets), "--directory", str(incoming)]
                )
            self.assertEqual(code, 0)
            actions = json.loads(stdout.getvalue())
            uploads = [item for item in actions if item["action"] == "upload"]
            self.assertGreaterEqual(len(uploads), 1)
            for item in uploads:
                self.assertEqual(Path(item["path"]).name, item["name"])
                self.assertTrue(Path(item["path"]).is_file())

    def test_dry_run_renames_tilde_before_the_plan_is_complete(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            dependency = incoming / "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__example.appx"
            dependency.write_bytes(b"runtime")
            digest = hashlib.sha256(b"runtime").hexdigest()
            checksum_path = incoming / "SHA256SUMS-windows.txt"
            checksum_path.write_text(
                checksum_path.read_text(encoding="utf-8") + f"{digest}  {dependency.name}\n",
                encoding="utf-8",
            )
            manifest_path = incoming / "release-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["windows"]["dependencies"] = [{
                "fileName": dependency.name,
                "sha256": digest,
                "contentLength": dependency.stat().st_size,
            }]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            notes_path = incoming / "release-notes.md"
            notes_path.write_text(
                notes_path.read_text(encoding="utf-8") + f"\n`{dependency.name}`\n`{digest}`\n",
                encoding="utf-8",
            )
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            stdout = io.StringIO()
            with mock.patch("sys.stdout", stdout):
                code = publish_release_assets.main(
                    ["--assets", str(assets), "--directory", str(incoming)]
                )
            self.assertEqual(code, 0)
            actions = json.loads(stdout.getvalue())
            uploads = [item for item in actions if item["action"] == "upload"]
            names = [item["name"] for item in uploads]
            self.assertIn("Facebook.Muse_6.32.0.0_neutral_._example.msixbundle", names)
            self.assertNotIn("Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle", names)
            self.assertEqual([item["action"] for item in actions], ["upload"] * len(actions))
            payloads = {}
            for item in uploads:
                self.assertEqual(item["upload_name"], item["name"])
                self.assertEqual(Path(item["path"]).name, item["name"])
                self.assertTrue(Path(item["path"]).is_file())
                self.assertNotIn("~", Path(item["path"]).name)
                payloads[item["name"]] = Path(item["path"]).read_bytes()
            manifest = json.loads(payloads["release-manifest.json"])
            notes = payloads["release-notes.md"].decode("utf-8")
            checksums = payloads["SHA256SUMS-windows.txt"].decode("utf-8")
            published = "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            original = "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            self.assertEqual(manifest["windows"]["fileName"], published)
            self.assertNotIn(original, checksums)
            self.assertNotIn(original, notes)
            self.assertIn(published, notes)
            self.assertIn("~", manifest["windows"]["packageMoniker"])
            mirror_windows.release_notes_match_metadata(manifest, notes, checksums)
            replaced = mirror_windows.apply_release_replacement(actions, {}, payloads)
            self.assertEqual(set(replaced), set(names))

    def test_distinct_files_do_not_publish_as_one_asset_name(self):
        """Different files must not share one GitHub asset name.

        A tilde becomes a dot, and GitHub stores an upload name as one NFC
        case-insensitive asset. Planning or a readiness check that keeps both
        names would upload one file's bytes under the other file's name.
        """
        colliding_names = (
            ("Cafe\u0301.txt", "Caf\u00e9.txt"),
            ("Notes.md", "notes.md"),
            ("pkg_~_x.msix", "pkg_._x.msix"),
        )
        for first_name, second_name in colliding_names:
            with self.subTest(first=first_name, second=second_name):
                with self.assertRaisesRegex(RuntimeError, "asset name"):
                    publish_release_assets.distinct_asset_names([first_name, second_name])

        with tempfile.TemporaryDirectory() as temp_dir:
            incoming = Path(temp_dir)
            first = incoming / "Cafe\u0301.txt"
            second = incoming / "Caf\u00e9.txt"
            first.write_bytes(b"first-file")
            second.write_bytes(b"second-file")
            self.assertEqual({path.name for path in incoming.iterdir()}, {first.name, second.name})
            before = {path.name: path.read_bytes() for path in incoming.iterdir()}
            with self.assertRaisesRegex(RuntimeError, "asset name"):
                publish_release_assets.expected_asset_names(incoming)
            self.assertEqual({path.name: path.read_bytes() for path in incoming.iterdir()}, before)
            assets = incoming / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "asset name"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertEqual(first.read_bytes(), b"first-file")
            self.assertEqual(second.read_bytes(), b"second-file")

        with tempfile.TemporaryDirectory() as temp_dir:
            incoming = Path(temp_dir)
            first = incoming / "pkg_~_x.msix"
            second = incoming / "pkg_._x.msix"
            first.write_bytes(b"first-file")
            second.write_bytes(b"second-file")
            before = {path.name: path.read_bytes() for path in incoming.iterdir()}
            self.assertEqual(set(before), {"pkg_~_x.msix", "pkg_._x.msix"})
            assets = incoming / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "asset name"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertEqual({path.name: path.read_bytes() for path in incoming.iterdir() if path.name != assets.name}, before)

    def test_plan_stops_when_checksum_rename_is_skipped(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")

            def skip_checksum(checksums, source, published):
                return checksums

            with mock.patch.object(mirror_windows, "replace_checksum_filename", skip_checksum):
                with self.assertRaises(RuntimeError):
                    publish_release_assets.plan_release_assets(assets, incoming)
            published = incoming / "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            self.assertTrue(published.is_file())
            self.assertFalse((incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle").exists())
            self.assertIn("~", (incoming / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"))

    def test_plan_stops_when_checksum_and_manifest_disagree_without_rename(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            package = incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            published = incoming / "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            package.rename(published)
            checksums = (incoming / "SHA256SUMS-windows.txt").read_text(encoding="utf-8")
            checksums = checksums.replace(package.name, published.name)
            listed = checksums.split("  ", 1)[0]
            (incoming / "SHA256SUMS-windows.txt").write_text(
                checksums.replace(listed, "d" * 64, 1),
                encoding="utf-8",
            )
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertTrue(published.is_file())
            self.assertIn("d" * 64, (incoming / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"))

    def test_plan_stops_when_named_install_script_bytes_do_not_match_checksum(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            script = incoming / "Install-Muse.ps1"
            script.write_bytes(b"script-bytes")
            digest = hashlib.sha256(b"script-bytes").hexdigest()
            checksum_path = incoming / "SHA256SUMS-windows.txt"
            checksum_path.write_text(
                checksum_path.read_text(encoding="utf-8") + f"{digest}  Install-Muse.ps1\n",
                encoding="utf-8",
            )
            script.write_bytes(b"script-replaced")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "metadata bytes do not match checksum list: Install-Muse.ps1"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertEqual(script.read_bytes(), b"script-replaced")

    def test_plan_stops_when_manifest_bytes_do_not_match_checksum(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            manifest_path = incoming / "release-manifest.json"
            checksum_path = incoming / "SHA256SUMS-windows.txt"
            checksums = checksum_path.read_text(encoding="utf-8")
            digest = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
            checksum_path.write_text(f"{digest}  release-manifest.json\n" + checksums, encoding="utf-8")
            manifest_path.write_bytes(manifest_path.read_bytes().replace(b"6.32.0.0", b"6.31.0.0"))
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "metadata bytes do not match checksum list"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertIn(b"6.31.0.0", manifest_path.read_bytes())

    def test_plan_stops_when_package_bytes_do_not_match_checksum(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            original = incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            package = original
            self.assertTrue(package.is_file())
            package.write_bytes(b"package-replaced")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "package bytes do not match checksum list"):
                publish_release_assets.plan_release_assets(assets, incoming)
            published = incoming / "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            self.assertEqual(published.read_bytes(), b"package-replaced")
            self.assertFalse(original.exists())

    def test_plan_stops_when_package_size_does_not_match_manifest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            manifest_path = incoming / "release-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            listed = mirror_windows.format_byte_size(manifest["windows"]["contentLength"])
            manifest["windows"]["contentLength"] = manifest["windows"]["contentLength"] + 1
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            notes_path = incoming / "release-notes.md"
            bumped = mirror_windows.format_byte_size(manifest["windows"]["contentLength"])
            notes_path.write_text(notes_path.read_text(encoding="utf-8").replace(listed, bumped), encoding="utf-8")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "package size does not match release manifest"):
                publish_release_assets.plan_release_assets(assets, incoming)
            package = incoming / "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            self.assertTrue(package.is_file())
            self.assertNotEqual(package.stat().st_size, manifest["windows"]["contentLength"])

    def test_plan_stops_when_notes_size_does_not_match_manifest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            notes_path = incoming / "release-notes.md"
            notes = notes_path.read_text(encoding="utf-8")
            manifest = json.loads((incoming / "release-manifest.json").read_text(encoding="utf-8"))
            listed = mirror_windows.format_byte_size(manifest["windows"]["contentLength"])
            self.assertIn(listed, notes)
            notes_path.write_text(notes.replace(listed, "约 212.0 MB（1 bytes）"), encoding="utf-8")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "release notes do not match release manifest"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertIn("约 212.0 MB（1 bytes）", notes_path.read_text(encoding="utf-8"))

    def test_plan_stops_when_release_metadata_is_missing_or_not_json(self):
        """A missing checksum list or manifest, or a broken manifest, is not an upload plan."""
        cases = {
            "checksums": "SHA256SUMS-windows.txt",
            "manifest": "release-manifest.json",
            "notes": "release-notes.md",
        }
        for name, filename in cases.items():
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    incoming = root / "incoming"
                    self.release_dir(incoming, "6.32.0.0", "c" * 64)
                    (incoming / filename).unlink()
                    assets = root / "existing-assets.json"
                    assets.write_text("[]\n", encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "release metadata is missing: " + filename):
                        publish_release_assets.plan_release_assets(assets, incoming)
                    self.assertFalse(any(path.name.startswith("uploading-") for path in incoming.iterdir()))

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            (incoming / "release-manifest.json").write_text("{not-json", encoding="utf-8")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "release manifest is not JSON"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertFalse(any(path.name.startswith("uploading-") for path in incoming.iterdir()))

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            (incoming / "release-manifest.json").write_text("[]\n", encoding="utf-8")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "release manifest is not a JSON object"):
                publish_release_assets.plan_release_assets(assets, incoming)

        for filename in ("SHA256SUMS-windows.txt", "release-notes.md"):
            with self.subTest(empty=filename):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    incoming = root / "incoming"
                    self.release_dir(incoming, "6.32.0.0", "c" * 64)
                    (incoming / filename).write_bytes(b"")
                    assets = root / "existing-assets.json"
                    assets.write_text("[]\n", encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "release file is empty: " + filename):
                        publish_release_assets.plan_release_assets(assets, incoming)
                    self.assertFalse(any(path.name.startswith("uploading-") for path in incoming.iterdir()))

    def test_plan_stops_when_a_package_is_empty(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            bundle = incoming / "Facebook.Muse_6.32.0.0_neutral_~_example.msixbundle"
            self.assertTrue(bundle.is_file())
            bundle.write_bytes(b"")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "release file is empty"):
                publish_release_assets.plan_release_assets(assets, incoming)
            published = incoming / "Facebook.Muse_6.32.0.0_neutral_._example.msixbundle"
            self.assertTrue(published.is_file())
            self.assertEqual(published.stat().st_size, 0)
            self.assertFalse(bundle.exists())

    def test_script_refresh_replaces_only_the_install_script(self):
        published = (ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1").read_text(encoding="utf-8")
        repository = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertFalse(mirror_windows.published_install_script_matches_repository(published, repository))
        self.assertNotIn("--retry-connrefused", published)
        self.assertIn("--retry-all-errors", published)
        self.assertIn("--retry-connrefused", repository)
        names = {
            "Install-Muse.ps1",
            "Facebook.Muse_7.19.0.0_neutral_._example.msixbundle",
            "SHA256SUMS-windows.txt",
            "release-manifest.json",
            "release-notes.md",
        }
        plan = mirror_windows.install_script_refresh_plan(
            published,
            names,
            lambda filename: f"uploading-00000001-{filename}",
            repository,
        )
        self.assertEqual(
            [(item["action"], item["name"]) for item in plan],
            [("upload", "Install-Muse.ps1"), ("delete", "Install-Muse.ps1"), ("rename", "Install-Muse.ps1")],
        )
        self.assertEqual(plan[0]["upload_name"], "uploading-00000001-Install-Muse.ps1")
        self.assertEqual(plan[2]["from"], "uploading-00000001-Install-Muse.ps1")
        crlf = repository.replace("\n", "\r\n")
        self.assertEqual(
            mirror_windows.install_script_refresh_plan(crlf, names, lambda filename: filename, repository),
            [],
        )
        self.assertEqual(
            mirror_windows.install_script_refresh_plan(published, {"release-notes.md"}, lambda filename: filename, repository),
            [],
        )
        leftover_names = set(names)
        leftover_names.add("uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1")
        self.assertEqual(
            mirror_windows.install_script_refresh_plan(crlf, leftover_names, lambda filename: filename, repository),
            [{"action": "delete", "name": "uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1"}],
        )

    def test_script_refresh_command_does_not_plan_package_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            assets = root / "assets.json"
            assets.write_text(
                json.dumps([
                    {"name": "Install-Muse.ps1", "state": "uploaded"},
                    {"name": "Facebook.Muse_7.19.0.0_neutral_._example.msixbundle", "state": "uploaded"},
                ]),
                encoding="utf-8",
            )
            published = root / "published-Install-Muse.ps1"
            published.write_bytes((ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1").read_bytes())
            stdout = io.StringIO()
            with mock.patch("sys.stdout", stdout):
                code = publish_release_assets.main(
                    ["--assets", str(assets), "--published-script", str(published)]
                )
            self.assertEqual(code, 0)
            actions = json.loads(stdout.getvalue())
            self.assertEqual({item["name"] for item in actions}, {"Install-Muse.ps1"})
            self.assertNotIn("Facebook.Muse_7.19.0.0_neutral_._example.msixbundle", stdout.getvalue())

    def test_mirror_workflow_refreshes_script_without_republishing_packages(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Refresh published install script\n", 1)[1].split("      - name: Download and verify installers\n", 1)[0]
        self.assertIn("steps.probe.outputs.should_release != 'true'", step)
        self.assertIn("--published-script", step)
        self.assertIn("https://uploads.github.com/", step)
        self.assertNotIn("mirror_windows.py", step)
        self.assertNotIn("msixbundle", step)
        curl_at = step.index("curl.exe --fail-with-body")
        curl_line = step[curl_at:step.index("($uploadRoot", curl_at)]
        self.assertIn("--proto =https", curl_line)
        self.assertNotIn("--proto-default https", curl_line)
        self.assertIn("--proto-redir =https", curl_line)
        self.assertNotIn("--location", curl_line)
        self.assertIn(r"^https://uploads\.github\.com/", step)
        self.assertLess(step.index("Script refresh upload URL is not https://uploads.github.com."), curl_at)
        self.assertIn("ConvertFrom-Json -NoEnumerate", step)
        self.assertLess(step.index("ConvertFrom-Json -NoEnumerate"), step.index("$_.action -eq 'upload'"))
        self.assertIn("$_.action -eq 'delete' -and $_.name.StartsWith('uploading-')", step)
        self.assertLess(step.index('$_.action -eq "rename"'), step.index("$_.name.StartsWith('uploading-')"))
        # A finished script plus one uploading- leftover is a one-item delete
        # plan. Count is 1 for that object and also for an empty array, so
        # returning on Count alone skips the delete and leaves the temp asset.
        self.assertNotIn("if ($plan.Count -eq 0) { return }", step)
        self.assertIn("if (@($plan | Where-Object { $_.action }).Count -eq 0) { return }", step)
        early_return = step.index("if (@($plan | Where-Object { $_.action }).Count -eq 0) { return }")
        self.assertLess(step.index("ConvertFrom-Json -NoEnumerate"), early_return)
        self.assertLess(early_return, step.index("$_.name.StartsWith('uploading-')"))
        # PowerShell 7.4 on the runner wraps a -NoEnumerate one-item array
        # once more. $action.name then joins every upload name in the plan,
        # including the uploading- name of a delete, and the throw stops
        # before that delete runs.
        self.assertIn("if ($plan[0] -isnot [System.Array]) { break }", step)
        self.assertLess(
            step.index("ConvertFrom-Json -NoEnumerate"),
            step.index("if ($plan[0] -isnot [System.Array]) { break }"),
        )
        self.assertLess(
            step.index("if ($plan[0] -isnot [System.Array]) { break }"),
            step.index("$_.action -eq 'upload'"),
        )
        self.assertIn("Script refresh upload item is not an action.", step)

    def test_one_item_release_plan_stays_a_list(self):
        """PowerShell 7 unwraps a one-item JSON array unless -NoEnumerate is set.

        A script refresh is one upload plus a delete and a rename, but a
        package publish can be a single upload. Without -NoEnumerate that
        plan becomes one object. The action loops then do not run, and the
        step still exits 0, so latest keeps the previous file.
        """
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        for heading in (
            "      - name: Refresh published install script\n",
            "      - name: Publish GitHub Release\n",
        ):
            step = workflow.split(heading, 1)[1].split("\n      - name:", 1)[0]
            self.assertIn("$plan = @($planJson | ConvertFrom-Json -NoEnumerate)", step)
            self.assertNotIn("$plan = $planJson | ConvertFrom-Json\n", step)

        completed = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-Command",
                (
                    "$plan = @('[{\"action\":\"upload\",\"name\":\"Install-Muse.ps1\",\"upload_name\":\"uploading-1\"}]' "
                    "| ConvertFrom-Json -NoEnumerate); "
                    "if ($plan -isnot [System.Array]) { exit 2 }; "
                    "$seen = @($plan | Where-Object { $_.action -eq 'upload' }); "
                    "if ($seen.Count -ne 1) { exit 3 }; "
                    "if ([string]$seen[0].name -ne 'Install-Muse.ps1') { exit 4 }"
                ),
            ],
            text=True,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_one_delete_refresh_plan_is_not_treated_as_empty(self):
        """A leftover uploading- name is one delete, not an empty plan.

        PowerShell reports Count 1 both for a single action object and for
        @($null). Returning on Count alone skips that delete. The workflow
        must count actions, so this one-item plan still reaches the delete.
        """
        completed = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-Command",
                (
                    "$planJson = '[{\"action\":\"delete\",\"name\":\"uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1\"}]'; "
                    "$plan = @($planJson | ConvertFrom-Json -NoEnumerate); "
                    "if (@($plan | Where-Object { $_.action }).Count -eq 0) { exit 2 }; "
                    "$deleted = @($plan | Where-Object { $_.action -eq 'delete' -and $_.name.StartsWith('uploading-') }); "
                    "if ($deleted.Count -ne 1) { exit 3 }; "
                    "$empty = @('[]' | ConvertFrom-Json -NoEnumerate); "
                    "if (@($empty | Where-Object { $_.action }).Count -ne 0) { exit 4 }; "
                    "if ($empty.Count -eq 0) { exit 5 }"
                ),
            ],
            text=True,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_script_refresh_curl_refuses_http_and_a_redirect_body(self):
        """The script-only upload must reject http and must not keep a 302 body.

        A same-version probe replaces only Install-Muse.ps1. That curl line
        used to follow the same flags the full publish had already rejected:
        an explicit http URL still posted, and a 302 body was not a stored
        script. The bodies here are not a Muse package.
        """
        curl = shutil.which("curl")
        if curl is None:
            self.skipTest("curl is not installed")
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Refresh published install script\n", 1)[1].split("      - name: Download and verify installers\n", 1)[0]
        curl_at = step.index("curl.exe --fail-with-body")
        command = step[curl_at:step.index("($uploadRoot", curl_at)]
        self.assertIn("--proto =https", command)
        self.assertIn("--output $createdFile", command)
        self.assertIn("--write-out '%{http_code}'", command)
        self.assertNotIn("--location", command)

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                self.send_response(302)
                self.send_header("Content-Length", "4")
                self.end_headers()
                self.wfile.write(b"away")

            def log_message(self, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as temp_dir:
            payload = Path(temp_dir) / "payload.bin"
            body = Path(temp_dir) / "body.json"
            payload.write_bytes(b"abc")
            completed = subprocess.run(
                [
                    curl,
                    "--fail-with-body",
                    "--silent",
                    "--show-error",
                    "--request",
                    "POST",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--output",
                    str(body),
                    "--write-out",
                    "%{http_code}",
                    "--data-binary",
                    f"@{payload}",
                    f"http://127.0.0.1:{port}/upload?name=Install-Muse.ps1",
                ],
                text=True,
                capture_output=True,
                timeout=20,
            )
            output = completed.stdout + completed.stderr
            self.assertNotEqual(completed.returncode, 0, output)
            self.assertRegex(output, r'Protocol "http"( is)? disabled')
            self.assertFalse(body.exists())
            self.assertNotIn("away", output)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        self.assertIn("只替换这一份脚本", operations)
        self.assertIn("--retry-connrefused", operations)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("只替换 `Install-Muse.ps1`", architecture)

    def test_plan_stops_when_install_script_passes_one_mebibyte(self):
        """An install script past 1 MiB is not this checkout's script."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            published = incoming / "Install-Muse.ps1"
            published.write_bytes(b"# " + (b" " * (1024 * 1024)))
            self.assertGreater(published.stat().st_size, 1024 * 1024)
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            before = published.read_bytes()
            with self.assertRaisesRegex(RuntimeError, "Install-Muse.ps1 is more than 1048576 bytes"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertEqual(published.read_bytes(), before)

    def test_plan_stops_when_install_script_stamp_is_not_the_repository_script(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            published = incoming / "Install-Muse.ps1"
            published.write_text(
                (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8").replace(
                    "# ScriptVersion: 2026-12-28",
                    "# ScriptVersion: 2026-12-19",
                    1,
                ),
                encoding="utf-8",
            )
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "ScriptVersion 2026-12-19, not the repository script 2026-12-28"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertIn("# ScriptVersion: 2026-12-19", published.read_text(encoding="utf-8"))

    def test_plan_accepts_install_script_copied_from_this_checkout(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            source = ROOT / "scripts" / "install-windows.ps1"
            (incoming / "Install-Muse.ps1").write_bytes(source.read_bytes())
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            plan = publish_release_assets.plan_release_assets(assets, incoming)
            upload = next(item for item in plan if item["name"] == "Install-Muse.ps1")
            self.assertEqual(Path(upload["path"]).read_bytes(), source.read_bytes())
            notes = (incoming / "release-notes.md").read_text(encoding="utf-8")
            self.assertIn("才在这句后面写上没有安装、再跑同一条、已经对得上的文件会留下", notes)
            self.assertNotIn("红字只到 `did not produce a file`", notes)

    def test_plan_stops_when_install_script_body_is_not_the_repository_script(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            published = incoming / "Install-Muse.ps1"
            source = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
            shortened_source = script_before_missing_download_file(source)
            published.write_text(
                shortened_source.replace(
                    "Download for $FileName did not produce a file. The unfinished download was removed. Nothing was installed. Run the same command again. Files that already match are kept.",
                    "Download for $FileName did not produce a file.",
                    2,
                ),
                encoding="utf-8",
            )
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "ScriptVersion 2026-12-28, not the repository script 2026-12-28"):
                publish_release_assets.plan_release_assets(assets, incoming)
            shortened = published.read_text(encoding="utf-8")
            self.assertEqual(shortened.count("Download for $FileName did not produce a file."), 2)
            self.assertNotIn(
                "Download for $FileName did not produce a file. The unfinished download was removed.",
                shortened,
            )

    def test_plan_stops_when_an_extra_file_is_not_in_the_checksum_list(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            incoming = root / "incoming"
            self.release_dir(incoming, "6.32.0.0", "c" * 64)
            extra = incoming / "notes-copy.txt"
            extra.write_bytes(b"not-a-release-asset")
            assets = root / "existing-assets.json"
            assets.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "not in the checksum list"):
                publish_release_assets.plan_release_assets(assets, incoming)
            self.assertTrue(extra.is_file())
            self.assertFalse(any(path.name == "notes-copy.txt" for path in incoming.iterdir() if path.name.startswith("uploading-")))


class LayoutGuideTests(unittest.TestCase):
    def test_layout_names_pipeline_scripts_and_download_page_source(self):
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        section_zh = readme_zh.split("## 项目结构", 1)[1].split("\n## ", 1)[0]
        section_en = readme_en.split("## Layout", 1)[1].split("\n## ", 1)[0]
        required = (
            "scripts/install-windows.ps1",
            "scripts/probe_release.py",
            "scripts/mirror_windows.py",
            "scripts/publish_release_assets.py",
            "scripts/report_workflow.py",
            "docs/architecture.md",
            "docs/operations.md",
            "docs/distribution-channels.md",
            "docs/share.md",
            "docs/macos-feasibility.md",
            "web/index.html",
            "web/styles.css",
            "web/app.js",
            "web/config.js",
        )
        for path in required:
            self.assertTrue((ROOT / path).is_file(), path)
            name = path.split("/", 1)[1]
            self.assertIn(name, section_zh)
            self.assertIn(name, section_en)
        self.assertIn("Install-Muse.ps1", section_zh)
        self.assertIn("Install-Muse.ps1", section_en)
        self.assertIn("下载页源码", section_zh)
        self.assertIn("download page source", section_en)
        named = (
            "arm64-install.yml",
            "social-preview.png",
            "requirements.txt",
            "CONTRIBUTING.en.md",
            "store_link_selection/",
            "robots.txt",
            "sitemap.xml",
            "404.html",
        )
        for name in named:
            self.assertIn(name, section_zh)
            self.assertIn(name, section_en)
            self.assertTrue((ROOT / name).exists() or any(ROOT.rglob(name.rstrip("/"))), name)
        self.assertIn("不会自动换掉 GitHub 的图", section_zh)
        self.assertIn("does not replace GitHub's card", section_en)
        self.assertIn("jsonschema==4.26.0", section_zh)
        self.assertIn("写出发布清单时才需要它", section_zh)
        self.assertIn("探测只用标准库", section_zh)
        self.assertIn("jsonschema==4.26.0", section_en)
        self.assertIn("writing the release manifest needs it", section_en)
        self.assertIn("the probe stays on the standard library", section_en)
        dev_zh = readme_zh.split("## 本地开发", 1)[1].split("\n## ", 1)[0]
        dev_en = readme_en.split("## Local development", 1)[1].split("\n## ", 1)[0]
        self.assertIn("requirements.txt", dev_zh)
        self.assertIn("jsonschema==4.26.0", dev_zh)
        self.assertIn("探测只用标准库", dev_zh)
        self.assertNotIn("仅使用标准库", dev_zh)
        self.assertIn("requirements.txt", dev_en)
        self.assertIn("jsonschema==4.26.0", dev_en)
        self.assertIn("The probe uses the standard library only", dev_en)
        self.assertNotIn("standard library only)", dev_en)
        contrib_zh = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        contrib_en = (ROOT / "CONTRIBUTING.en.md").read_text(encoding="utf-8")
        self.assertIn("python3 -m pip install -r requirements.txt", contrib_zh)
        self.assertIn("jsonschema==4.26.0", contrib_zh)
        self.assertNotIn("只用标准库：", contrib_zh)
        self.assertIn("python3 -m pip install -r requirements.txt", contrib_en)
        self.assertIn("jsonschema==4.26.0", contrib_en)
        self.assertNotIn("standard library only:", contrib_en)


class DocumentLinkTests(unittest.TestCase):
    def test_readme_and_release_notes_resolve_offline(self):
        checked = self._check_documents(
            [
                ROOT / "README.md",
                ROOT / "README.en.md",
                ROOT / "DISCLAIMER.md",
                ROOT / "THIRD_PARTY_NOTICES.md",
                ROOT / "CONTRIBUTING.md",
                ROOT / "SECURITY.md",
                ROOT / "docs" / "architecture.md",
                ROOT / "docs" / "operations.md",
                ROOT / "docs" / "distribution-channels.md",
                ROOT / "docs" / "share.md",
                ROOT / "docs" / "macos-feasibility.md",
                ROOT / "web" / "index.html",
            ]
        )
        self.assertGreater(checked, 0)
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        template = notes.split("def render_release_notes", 1)[1].split("\ndef ", 1)[0]
        self.assertNotIn("](", template)
        self.assertIn("https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml", template)
        self.assertNotIn("issues/new/choose", template)
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        ids = set(re.findall(r"\bid=\"([^\"]+)\"", page))
        for href in re.findall(r"href=\"(#[^\"]+)\"", page):
            self.assertIn(href[1:], ids)

    def test_share_blurb_matches_the_checked_release(self):
        text = (ROOT / "docs" / "share.md").read_text(encoding="utf-8")
        zh, en = text.split("## English", 1)
        for part in (zh, en):
            self.assertIn("https://happiness-j.github.io/muse-app-mirror/", part)
            self.assertIn("Install-Muse.ps1))) -Online", part)
            self.assertIn("`7.19.0.0`", part)
            self.assertIn("2026-12-25T03:05:00Z", part)
            self.assertIn("`7.16.0.0`", part)
            self.assertIn("2026-12-23T14:27:12Z", part)
            self.assertIn("`6.36.100.0`", part)
            self.assertIn("50652361914", part)
            self.assertNotIn("最新版是 `6.39.200.0`", part)
            self.assertNotIn("the latest build was `6.39.200.0`", part)
            self.assertNotIn("最新版仍是 `6.36.100.0`", part)
            self.assertNotIn("the latest build was still `6.36.100.0`", part)
        self.assertIn("非官方镜像", zh)
        self.assertIn("unofficial mirror", en)
        self.assertIn("手机、Mac 和 Linux 装不了", zh)
        self.assertIn("Windows only", en)
        self.assertIn("名义上每小时一次", zh)
        self.assertIn("nominal hourly", en)
        self.assertIn("4 stars", zh)
        self.assertIn("4 stars", en)
        self.assertIn("7 stars、2 forks", zh)
        self.assertIn("7 stars and 2 forks", en)
        self.assertNotIn("3 stars", text)
        self.assertIn("没有在 ARM 电脑上装过", zh)
        self.assertIn("has been installed on an ARM PC", en)
        self.assertIn("2026-12-25 再看时仓库是 4 stars。2026-12-29 再看时是 7 stars、2 forks", zh)
        self.assertIn("On 2026-12-25 the repository had 4 stars. On 2026-12-29 it had 7 stars and 2 forks", en)
        self.assertIn("不是以后每一版都保证能装", zh)
        self.assertIn("not a promise for every later build", en)
        self.assertIn("整台电脑都没有运行库", zh)
        self.assertIn("没有测成", zh)
        self.assertIn("计数 0", zh)
        self.assertIn("退出码 0", zh)
        self.assertNotIn("完全没有运行库、再由脚本补装", zh)
        self.assertIn("this whole PC has no runtime", en)
        self.assertIn("was not completed", en)
        self.assertIn("从已安装的 `6.39.200.0` 用下载页同一行在线装过，退出码 0，装后 Status Ok", zh)
        self.assertIn("upgrading an already installed `6.39.200.0`", en)
        self.assertIn("the status after install was Ok", en)
        self.assertIn("这一版还没有在 Windows 虚拟机上用下载页同一行在线装过", zh)
        self.assertIn("has not yet been installed online", en)
        self.assertIn("count 0", en)
        self.assertIn("exit code was 0", en)
        self.assertNotIn("no runtime at all, then the script installs it", en)
        self.assertIn("普通窗口只登记当前 Windows 账户", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn("管理员窗口会登记到这台电脑上的每个账户", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn("A normal window installs for this Windows account only.", (ROOT / "README.en.md").read_text(encoding="utf-8"))
        self.assertIn("An administrator window registers Muse for every account on this PC.", (ROOT / "README.en.md").read_text(encoding="utf-8"))
        self.assertIn("0x80073D02", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertNotIn("0x80073D02", (ROOT / "web" / "app.js").read_text(encoding="utf-8"))
        self.assertIn("Do not delete system files", (ROOT / "README.en.md").read_text(encoding="utf-8"))
        self.assertNotIn("6.33.100.0", text)

    def test_english_feature_chips_stay_on_one_desktop_row(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn('id="feature-row"', page)
        self.assertNotIn('feat1: "Official package"', script)
        self.assertNotIn(".feature-row", css)

    def test_version_history_lists_publish_time_and_keeps_older_tags(self):
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        section_zh = readme_zh.split("## 版本与发布规则", 1)[1].split("\n## ", 1)[0]
        section_en = readme_en.split("## Version and release rules", 1)[1].split("\n## ", 1)[0]
        rows = (
            ("7.19.0.0", "2026-12-25T03:05:00Z", "227714195"),
            ("7.17.0.0", "2026-12-24T15:58:22Z", "227432582"),
            ("7.16.0.0", "2026-12-23T14:27:12Z", "226692270"),
            ("6.39.200.0", "2026-12-22T12:11:40Z", "222738263"),
            ("6.36.100.0", "2026-12-19T01:48:20Z", "222633742"),
            ("6.33.100.0", "2026-12-18T01:50:11Z", "222408499"),
            ("6.31.0.0", "2026-12-17T01:18:08Z", "222340482"),
            ("6.27.0.0", "2026-12-16T19:02:00Z", "222307897"),
            ("6.25.0.0", "2026-12-16T16:31:28Z", "222129201"),
        )
        for section in (section_zh, section_en):
            cursor = 0
            for version, published, size in rows:
                version_at = section.index(version, cursor)
                published_at = section.index(published, version_at)
                size_at = section.index(size, published_at)
                cursor = size_at
        self.assertIn("不带 `-ReleaseTag` 的一行命令和下载页都只跟 latest", section_zh)
        self.assertIn("旧标签还在，不会被新版本清掉", section_zh)
        self.assertIn("本仓库没有 Muse 应用的更新日志", section_zh)
        self.assertIn("The one-line command without `-ReleaseTag`, and the download page, follow latest only", section_en)
        self.assertIn("a newer version does not remove them", section_en)
        self.assertIn("This repository has no Muse app changelog", section_en)
        self.assertLess(section_zh.index("7.19.0.0"), section_zh.index("7.17.0.0"))
        self.assertLess(section_zh.index("7.17.0.0"), section_zh.index("7.16.0.0"))
        self.assertLess(section_zh.index("7.16.0.0"), section_zh.index("6.39.200.0"))
        self.assertLess(section_en.index("7.19.0.0"), section_en.index("7.17.0.0"))
        self.assertLess(section_en.index("7.17.0.0"), section_en.index("7.16.0.0"))
        self.assertLess(section_en.index("7.16.0.0"), section_en.index("6.39.200.0"))
        self.assertLess(section_zh.index("6.39.200.0"), section_zh.index("6.36.100.0"))
        self.assertLess(section_en.index("6.39.200.0"), section_en.index("6.36.100.0"))
        self.assertEqual(section_zh.count("字节，是 latest"), 1)
        self.assertEqual(section_en.count("bytes, and is latest"), 1)
        self.assertIn("2026-12-25 的 latest 是 `muse-app-7.19.0.0`", section_zh)
        self.assertNotIn("2026-12-24 的 latest 是 `muse-app-7.17.0.0`", section_zh)
        self.assertNotIn("2026-12-23 的 latest 是 `muse-app-7.16.0.0`", section_zh)
        self.assertNotIn("2026-12-22 的 latest 是 `muse-app-6.39.200.0`", section_zh)
        self.assertIn("On 2026-12-25, latest is `muse-app-7.19.0.0`", section_en)
        self.assertNotIn("On 2026-12-24, latest is `muse-app-7.17.0.0`", section_en)
        self.assertNotIn("On 2026-12-23, latest is `muse-app-7.16.0.0`", section_en)
        self.assertNotIn("On 2026-12-22, latest is `muse-app-6.39.200.0`", section_en)

    def test_nominal_schedule_is_not_a_freshness_promise(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("GitHub 定时档可能迟到或丢掉", page)
        self.assertNotIn("每小时跟新版", page)
        self.assertNotIn('feat3:', script)
        self.assertIn('checkedLabel: "探测 "', script)
        self.assertIn('checkedLabel: "Probed "', script)
        self.assertIn("actions/workflows/mirror.yml/runs?status=success&per_page=1", script)
        self.assertIn('id="probe-time"', (ROOT / "web" / "index.html").read_text(encoding="utf-8"))
        self.assertNotIn("每 3 小时", page)
        self.assertNotIn("every 3 hours", script)

    def test_distribution_channels_do_not_call_an_older_release_latest(self):
        text = (ROOT / "docs" / "distribution-channels.md").read_text(encoding="utf-8")
        self.assertIn("2026-12-22 的 latest 是 Release `muse-app-6.39.200.0`", text)
        self.assertNotIn("2026-12-21 的 latest 仍是 Release `muse-app-6.36.100.0`", text)
        self.assertIn("222,738,263 字节", text)
        self.assertIn("`muse-app-6.36.100.0` 的主包是 222,633,742 字节，仍保留，但已不是 latest", text)
        self.assertNotIn("2026-12-18 的 latest 是 Release `muse-app-6.31.0.0`", text)
        self.assertIn("三个包管理渠道当前都不提交", text)
        self.assertIn("没有向 winget-pkgs、Scoop 或 Chocolatey 提交", text)
        submission = text.split("## 搜索引擎提交材料", 1)[1]
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/", submission)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/sitemap.xml", submission)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/robots.txt", submission)
        self.assertIn("不要填 GitHub 仓库地址", submission)
        self.assertIn("Bing 在 Webmaster Tools 的 Sitemaps", submission)
        self.assertIn("Google 在 Search Console 的站点地图", submission)
        self.assertIn("也不代为提交", submission)
        self.assertIn("Dependabot 的漏洞告警要仓库管理员", submission)
        self.assertIn(".github/dependabot.yml", submission)
        recheck = text.split("## 2026-12-21 再核对", 1)[1].split("## 搜索引擎提交材料", 1)[0]
        self.assertIn("17,470 个包", recheck)
        self.assertIn("Validation-Domain", recheck)
        self.assertIn("bucket/muse-code.json", recheck)
        self.assertIn("2.7.2", recheck)
        self.assertIn("lastmod", recheck)
        sitemap_row = text.split("| sitemap | ", 1)[1].split(" |", 1)[0]
        self.assertIn("`2026-12-23`", sitemap_row)
        self.assertIn("退出码 31 补上了清单没写大小", sitemap_row)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/sitemap.xml", sitemap_row)
        self.assertIn("`2026-12-22T19:04:02Z`", sitemap_row)
        self.assertIn("已是这一天，HTTP 200", sitemap_row)
        self.assertNotIn("要等这次 Pages 部署之后才是这一天", sitemap_row)
        self.assertNotIn("把它改成 `2026-12-21`", sitemap_row)
        self.assertIn("三项用户决定之前不提交", recheck)
        self.assertNotIn("已经向 winget-pkgs 提交", recheck)
        about = text.split("`2026-12-22` 只改了 description。", 1)[1].split("Dependabot", 1)[0]
        description = (
            "非官方镜像。不是官方下载。Muse Windows 下载与安装：一条命令安装官方 .msixbundle，字节不改。"
            "微软商店打不开、或商店里搜不到时用这一页，也不改系统地区。"
            "手机、Mac、Linux 装不了。Unofficial mirror. Not an official download, "
            "and it does not change the Windows region. A phone, Mac, or Linux machine cannot install it."
        )
        self.assertIn(description, about)
        self.assertLessEqual(len(description), 350)
        search_card = description[:138]
        self.assertIn("不是官方下载", search_card)
        self.assertIn("Muse Windows 下载", search_card)
        self.assertIn("也不改系统地区", description)
        self.assertNotIn("不是官方下载，也不改系统地区", description)
        self.assertIn("搜索卡片只画出简介前 138 个字符", about)
        self.assertIn("Not an officia", about)
        self.assertIn("`2026-12-24` 只把「不是官方下载」提前", about)
        self.assertNotIn("改地区", description)
        self.assertNotIn("绕过", description)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/", about)
        self.assertIn("`direct-download`", about)
        self.assertIn("`windows-install`", about)
        current = (
            "非官方镜像。不是官方下载。Muse Windows 下载：一条 Windows PowerShell 命令安装官方 .msixbundle，字节不改。"
            "商店打不开或搜不到时用这一页，也不改系统地区。"
            "手机、Mac、Linux 装不了。Unofficial mirror. Not an official download. "
            "One Windows PowerShell command installs it. A phone, Mac, or Linux machine cannot install it."
        )
        self.assertEqual(len(current), 253)
        self.assertLessEqual(len(current), 350)
        self.assertIn(current, about)
        card = current[:138]
        self.assertIn("不是官方下载", card)
        self.assertIn("Muse Windows 下载", card)
        self.assertIn("Windows PowerShell", card)
        self.assertIn("也不改系统地区", card)
        self.assertNotIn("Windows PowerShell", description[:138])
        self.assertIn("`2026-12-30` 把安装方法提前到搜索卡片里", about)

    def test_distribution_search_ranks_name_the_2026_12_22_recheck(self):
        text = (ROOT / "docs" / "distribution-channels.md").read_text(encoding="utf-8")
        self.assertIn("2026-12-22 改过已经过期的 GitHub 仓库搜索名次", text)
        self.assertIn("精确名不再是唯一结果", text)
        self.assertIn("「Muse Windows 安装」的第 1 名换了", text)
        row = text.split("| GitHub 仓库搜索 | ", 1)[1].split(" |", 1)[0]
        self.assertIn("2026-12-22 的名次已经过期", row)
        self.assertIn("2026-12-22T20:52:58Z", row)
        self.assertIn("「Muse 下载」仍是 27 条，本仓库第 3", row)
        self.assertIn("`Xmader/musescore-downloader`（2773 stars）", row)
        self.assertIn("「Muse Windows 安装」变成 15 条，本仓库仍是第 4", row)
        self.assertIn("`YOIMIYA66/muse-windows-install`（12 stars）", row)
        self.assertIn("`geisusu/muse-phone-control`（17 stars）降到第 2", row)
        self.assertNotIn("仍是 9 stars、第 2", row)
        self.assertNotIn("仍是 14 条", row)
        self.assertIn("「Muse 微软商店」仍是 1 条，就是本仓库", row)
        self.assertNotIn("「Muse 微软商店」2 条", row)
        self.assertIn("「不用微软商店装 Muse」仍是 0 条", row)
        self.assertIn("精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1", row)
        bing = text.split("| Bing RSS（zh-CN） | ", 1)[1].split(" |", 1)[0]
        self.assertIn("这五个词的前 10 仍没有本仓库", bing)
        self.assertIn("2026-12-22T20:53:15Z", bing)
        self.assertIn("cc=CN", bing)
        self.assertIn("不再返回同一组前 10", bing)
        self.assertIn("`YOIMIYA66/muse-windows-install`", bing)
        self.assertNotIn("`icecolaa/muse-desktop-install`", bing)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        opening = readme.split("# muse-app-mirror", 1)[1].split("[English]", 1)[0]
        self.assertIn("不用微软商店装 Muse", opening)
        self.assertIn("这不是微软商店入口", opening)
        self.assertIn("微软商店打不开", opening)
        self.assertIn("商店里搜不到", opening)
        self.assertIn("也不改系统地区", opening)
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        opening_en = readme_en.split("[中文](README.md)", 1)[0]
        self.assertIn("search in the Store finds nothing", opening_en)
        self.assertIn("does not change the Windows region", opening_en)
        self.assertIn("2026-12-26 起这两句也在中英 README 首段", text)
        self.assertNotIn("这两句 README 里已经有，仓库简介之前没有。", text)


    def test_operations_does_not_call_every_unreadable_manifest_a_skip(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("探测误报：", 1)[1].split("## ", 1)[0]
        self.assertIn("清单资产不在、下载不是 200、或 JSON 读不出来，不据此重发。", section)
        self.assertIn("GitHub 没有列出资产，或清单地址不是 https，探测停，不发。", section)
        self.assertNotIn("或清单读不到、不是 JSON，不据此重发。", section)

    def test_architecture_names_the_current_download(self):
        text = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        download = text.split("## 下载页", 1)[1]
        self.assertIn("latest 是 `7.19.0.0`", download)
        self.assertIn(
            "API 成功时主按钮指向 `releases/download/muse-app-7.19.0.0/Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`",
            download,
        )
        self.assertIn("227,714,195 字节", download)
        self.assertNotIn("latest `6.39.200.0`", download)
        self.assertIn("2026-12-28 的 latest 是 `muse-app-7.19.0.0`", text)
        self.assertNotIn("2026-12-22 的 latest 是 `muse-app-6.39.200.0`", text)
        self.assertNotIn("2026-12-21 的 latest 仍是 `muse-app-6.36.100.0`", text)
        self.assertIn("页头 JSON-LD 不写 `softwareVersion` 和 `fileSize`", download)
        self.assertNotIn("页头 JSON-LD 的 `softwareVersion` 是跟 latest 的仓库提交写上的当前版", download)
        self.assertIn("最近一次 `status=success` 的 `created_at`", download)
        self.assertIn("不把 Release 的发布时间当成探测时间", download)
        self.assertIn("`mirror.yml` 只发 GitHub Release，不改 `web/`", download)
        self.assertNotIn("是发布页时写上的当前版", download)
        self.assertIn("GitHub API 失败或离线时删掉这两项", download)
        self.assertIn("这次失败会先丢掉刚才读到的那一版", download)
        self.assertIn("还没回来的旧响应不再写回按钮", download)
        self.assertIn("滚动留白用 `--header-offset`", download)
        self.assertIn("不再固定 84 或 176 像素", download)
        self.assertIn("矮视口里浏览器按固定滚动留白对准锚点后", download)
        self.assertIn("页面在字体就绪后再量一次页头下沿", download)
        self.assertIn("选中文也会把地址写成 `lang=zh`", download)
        self.assertNotIn("版本号不是构建时写进 HTML 的", download)
        self.assertIn(
            "releases/download/muse-app-7.19.0.0/Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
            download,
        )
        self.assertNotIn(
            "releases/download/muse-app-6.39.200.0/Facebook.Muse_6.39.200.0_neutral_._8xx8rvfyw5nnt.msixbundle",
            download,
        )
        self.assertNotIn("主按钮指向 `releases/download/muse-app-6.33.100.0/", download)
        self.assertNotIn("latest `6.33.100.0`", download)
        probe = text.split("## 探测", 1)[1].split("## ", 1)[0]
        self.assertIn("GitHub 没有列出资产，或清单地址不是 https，探测停，不发。", probe)
        self.assertNotIn("或清单读不到，仍跳过。", probe)
        self.assertIn("这一次读取走清单的 `browser_download_url`", probe)
        self.assertIn("GitHub 把它计进 `release-manifest.json` 的下载次数", probe)
        self.assertIn("不是有人安装了 Muse，也不能当成用户数", probe)
        self.assertIn("在线安装脚本每次也会再拉同一份清单", probe)
        self.assertIn("探测结果写到仓库根的 `probe.json`。这是这一次运行的本地输出，不是随发布更新的快照，也不进 Git。", probe)
        self.assertIn("版本只属于写出它的那一次；文件留着时可以比 GitHub latest 更旧，不能拿它当当前版。", probe)
        self.assertIn("Actions 每次探测另写一份，用完即弃。", probe)
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        english = (ROOT / "CONTRIBUTING.en.md").read_text(encoding="utf-8")
        self.assertIn("`probe.json` 只是这次探测的本地输出，版本会过期，不是当前 Release。", contributing)
        self.assertIn("`probe.json` is only that probe's local output. Its version goes stale and is not the current Release.", english)

    def test_macos_recheck_does_not_keep_the_december_18_package_facts(self):
        doc = (ROOT / "docs" / "macos-feasibility.md").read_text(encoding="utf-8")
        recheck = doc.split("## 2026-12-22 再复核", 1)[1].split("## 未实测", 1)[0]
        self.assertIn("仍不接入，也不承诺哪一天接入", doc)
        self.assertIn("13 个地址", recheck)
        self.assertIn("2026-12-18 写的 11 个地址已经过时", recheck)
        self.assertIn("`version` 从 `20.1` 变为 `21.0`", recheck)
        self.assertIn("`139863040`", recheck)
        self.assertIn("`2026-12-20T11:11:01Z`", recheck)
        self.assertIn("没有名称含 Mac 的设备", recheck)
        self.assertIn("没有 macOS", recheck)
        self.assertIn("这仍是 iOS 包，不是 Mac 包", recheck)
        self.assertIn("返回 12 条", recheck)
        self.assertIn("没有 `com.facebook.hatch`", recheck)
        self.assertIn("`allowedPlatforms` 只有 `Windows.Desktop`", recheck)
        self.assertIn("没有找到 `.dmg` 或 `.pkg`", recheck)
        self.assertNotIn("站点地图仍是 11 个地址", recheck)
        difference = doc.split("## 和 Windows 镜像的差别", 1)[1].split("## ", 1)[0]
        self.assertIn("Windows latest 是 `7.19.0.0`", difference)
        self.assertNotIn("Windows latest 是 `6.39.200.0`", difference)
        self.assertNotIn("Windows latest 仍是 `6.36.100.0`", difference)
        self.assertIn("2026-12-22 记下的 iOS 记录仍是 `21.0`", difference)
        self.assertNotIn("iOS 记录是 `20.1`", difference)
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("iOS 记录已从 `20.1` 变为 `21.0`", readme_zh)
        self.assertIn("iOS 包 `21.0`", readme_zh)
        self.assertIn("from `20.1` to `21.0`", readme_en)
        self.assertIn("iOS listing `21.0`", readme_en)
        self.assertNotIn("iOS 包 `20.1`", readme_zh)
        self.assertNotIn("iOS listing `20.1`", readme_en)

    def test_operations_records_the_architecture_hook_removal(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M344（2026-12-24，安装脚本不再让调用者改掉本机架构）", 1)[1]
        self.assertIn("2026-12-23T22:01:31Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51428422683", section)
        self.assertIn("M343_ARCHITEW6432", section)
        self.assertIn("processor architecture was not recognized", section)
        self.assertIn("退出码 18", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertNotIn("M343_", script)
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("仓库脚本现在是 68546 字节", table)
        self.assertNotIn("仓库脚本现在是 50566 字节", table)

    def test_operations_records_the_manifest_checksum_stop(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M348（2026-12-24，校验清单被换成篡改包的哈希时安装前停住）", 1)[1]
        self.assertIn("2026-12-23T22:54:56Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51428422683", section)
        self.assertIn("Those two records are not the same file", section)
        self.assertIn("退出码是 43", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertLess(script.index("Those two records are not the same file"), script.index("Add-AppxPackage"))

    def test_operations_records_the_upload_host_guard(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M304（2026-12-23，发布上传只走 GitHub 的 https）", 1)[1]
        self.assertIn("2026-12-22T19:14:04Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51053970756", section)
        self.assertIn("Contents: read", section)
        self.assertIn("Contents: write", section)
        self.assertIn("--proto-default https", section)
        self.assertIn("--proto-redir =https", section)
        self.assertIn("https://uploads.github.com/", section)
        self.assertIn("jsonschema==4.26.0", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_exit_table_script_drift(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M321（2026-12-23，退出码表仍把仓库脚本写成已发布那一份）", 1)[1]
        self.assertIn("2026-12-23T00:22:48Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51203118653", section)
        self.assertIn("编号 331", section)
        self.assertIn("45775", section)
        self.assertIn("46168", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("仓库脚本现在是 45775 字节", section)
        self.assertIn("仓库脚本现在是 68546 字节", table)
        self.assertNotIn("换行归一后与仓库脚本逐字节相同", table)


    def test_operations_records_the_published_exit_code_18_gap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M349（2026-12-24，已发布脚本没有退出码 18）", 1)[1]
        self.assertIn("2026-12-23T23:20:04Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51428422683", section)
        self.assertIn("46609", section)
        self.assertIn("45775", section)
        self.assertIn("50566", section)
        self.assertIn("Stop-Install -Code 18", section)
        self.assertIn("退出码是 15", section)
        self.assertIn("SHA256SUMS-windows.txt was not found", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("muse-app-7.16.0.0", table)
        self.assertIn("46609", table)
        self.assertNotIn("muse-app-6.39.200.0", table)


    def test_operations_records_the_webrequest_exit_30(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M331（2026-12-24，没有 curl.exe 时下载中断不再变成退出码 1）", 1)[1]
        self.assertIn("2026-12-23T17:13:33Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51355700172", section)
        self.assertIn("Could not download", section)
        self.assertIn("退出码 30", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_published_exit_table(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M307（2026-12-23，运维表仍把已发布脚本写成下一版）", 1)[1]
        self.assertIn("2026-12-22T20:12:35Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("46168", section)
        self.assertIn("ScriptVersion: 2026-12-20", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)
        self.assertNotIn("fixes #", section)

    def test_operations_records_the_upload_status_guard(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M306（2026-12-23，发布上传拒绝 http 和 302）", 1)[1]
        self.assertIn("2026-12-22T19:54:05Z", section)
        self.assertIn("51151707788", section)
        self.assertIn("test_store_selection_rejects_bad_versions_offline", section)
        self.assertIn("10.0.405", section)
        self.assertIn("--proto =https", section)
        self.assertIn("Protocol \"http\" disabled", section)
        self.assertIn("237", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_missing_size_before_download(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M414（2026-12-26，清单没写大小时还没有未完成下载）", 1)[1]
        self.assertIn("does not list a size", section)
        self.assertIn("还没有下载，没有未完成的那一份", section)
        self.assertIn("318 项通过、1 项跳过", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_disk_full_next_step(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M415（2026-12-26，磁盘满的下一步不再写成至少 700 MB）", 1)[1]
        self.assertIn("Not enough free disk space", section)
        self.assertIn("退出码 36 才写至少 700 MB", section)
        self.assertIn("--progress-bar", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_exit_code_31_size_gap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M299（2026-12-23，退出码 31 没写清单没有大小）", 1)[1]
        self.assertIn("2026-12-22T17:47:44Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51053970756", section)
        self.assertIn("does not list a size", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_published_script_stamp(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M295（2026-12-23，安装段仍按旧脚本讲退出码）", 1)[1]
        self.assertIn("2026-12-22T16:39:39Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51053970756", section)
        self.assertIn("ScriptVersion: 2026-12-20", section)
        self.assertIn("about 220 MB for Muse in recent releases", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布的 Release 资产没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_macos_recheck(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M292（2026-12-22，macOS 文档还停在 12 月 18 日）", 1)[1]
        self.assertIn("2026-12-22T00:24:05Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("50923411268", section)
        self.assertIn("编号 273", section)
        self.assertIn("2026-12-22T05:17:22Z", section)
        self.assertIn("2 stars、2 forks", section)
        self.assertIn("下载 174", section)
        self.assertIn("下载 52", section)
        self.assertIn("下载 299", section)
        self.assertIn("下载 79", section)
        self.assertIn("13 个", section)
        self.assertIn("`21.0`", section)
        self.assertIn("`139863040`", section)
        self.assertIn("声明原文没有改", section)
        self.assertNotIn("closes #273", section)
        self.assertNotIn("fixes #273", section)

    def test_operations_records_the_readme_opening_command_wrap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M225（2026-12-21，README 首屏安装命令）", 1)[1]
        self.assertIn("可见文字停在 `irm ht`", section)
        self.assertIn("PR #255", section)
        self.assertIn("合并 `1db3a56`", section)
        self.assertIn("Install-Muse.ps1))) -Online", section)
        self.assertIn("已发布的 Release 资产没有改", section)
        self.assertIn("2026-12-20T20:47:00Z", section)
        self.assertIn("记为丢掉", section)


    def test_operations_records_the_release_file_hint(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M230（2026-12-21，曝光与下载哪个文件）", 1)[1]
        self.assertIn("列表按文件名排序", section)
        self.assertIn("PR #258", section)
        self.assertIn("合并 `06ee32d`", section)
        self.assertIn("app.js?v=710bf4d9eb38", section)
        self.assertIn("2026-12-21T00:47:00Z", section)
        self.assertIn("`00:47Z` 记为丢掉", section)
        self.assertIn("已发布的 Release 资产没有改", section)

    def test_operations_records_the_next_release_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M232（2026-12-21，下一版发布路径）", 1)[1]
        self.assertIn("2026-12-21T04:29:57Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("36900", section)
        self.assertIn("ScriptVersion: 2026-12-19", section)
        self.assertIn("45340", section)
        self.assertIn("a0c3ba6", section)
        self.assertIn("cron `47 * * * *`", section)
        self.assertIn("04:47:00Z", section)
        self.assertIn("50728060340", section)
        self.assertIn("50729416886", section)
        self.assertIn("should_release: false", section)
        self.assertIn("已发布的 Release 资产没有改", section)

    def test_operations_records_the_download_page_missing_address(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M308（2026-12-23，下载页不把缺地址的主包说成已就绪）", 1)[1]
        self.assertIn("2026-12-22T20:21:17Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("undefined", section)
        self.assertIn("没有 https 下载地址", section)
        self.assertIn("已发布资产没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #331", section)

    def test_operations_records_the_failed_language_switch(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M342（2026-12-24，失败后再换语言不再回到旧安装包）", 1)[1]
        self.assertIn("2026-12-23T20:33:54Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("muse-app-7.16.0.0", section)
        self.assertIn("51428422683", section)
        self.assertIn("226692270", section)
        self.assertIn("Download the Muse package", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布安装包没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_store_link_response_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M565（2026-12-28，StoreLink 读取超过 1 MiB 不再解析）", 1)[1]
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_signature_body_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M564（2026-12-28，签名结果超过 1 MiB 不再解析）", 1)[1]
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_store_link_body_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M563（2026-12-28，StoreLink 正文超过 1 MiB 不再解析）", 1)[1]
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_catalog_body_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M562（2026-12-28，商店目录正文超过 1 MiB 不再解析）", 1)[1]
        self.assertIn("2026-12-28T03:37:51Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_store_link_stack_drop(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M561（2026-12-28，StoreLink 失败日志不再带本机路径）", 1)[1]
        self.assertIn("2026-12-28T03:37:51Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("at StoreLink", section)
        self.assertIn("300", section)
        self.assertIn("安装脚本没有改", section)

    def test_operations_records_the_github_json_body_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M560（2026-12-28，GitHub 正文超过 1 MiB 不再当成一次发布查询）", 1)[1]
        self.assertIn("2026-12-28T03:34:59Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_issue_list_page_walk(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M559（2026-12-28，同标题 issue 超过一页仍会查完）", 1)[1]
        self.assertIn("2026-12-27T21:11:41Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("number:>", section)
        self.assertIn("20 条", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_comment_page_walk(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M341（2026-12-24，超过 100 条评论后仍和最新一条比较）", 1)[1]
        self.assertIn("2026-12-23T19:55:32Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("muse-app-7.16.0.0", section)
        self.assertIn("51355700172", section)
        self.assertIn("commented:unchanged:", section)
        self.assertIn("编号 365", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("最多 20 页", architecture)
        self.assertIn("不是这行 JSON", architecture)
        self.assertIn("@json", (ROOT / "scripts" / "report_workflow.py").read_text(encoding="utf-8"))

    def test_operations_records_the_jq_comment_newline(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M327（2026-12-24，相同告警不再被 jq 多出的换行当成新正文）", 1)[1]
        self.assertIn("2026-12-23T16:13:44Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("muse-app-7.16.0.0", section)
        self.assertIn("51355700172", section)
        self.assertIn("commented:unchanged:", section)
        self.assertIn("编号 365", section)
        self.assertIn("stars 3，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("gh api --jq", architecture)
        self.assertIn("一行 JSON", architecture)

    def test_operations_records_the_repeat_comment_guard(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M326（2026-12-23，重复告警不再叠同一条评论）", 1)[1]
        self.assertIn("2026-12-23T01:44:35Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51203118653", section)
        self.assertIn("commented:unchanged:", section)
        self.assertIn("rate-limit", section)
        self.assertIn("gateway-error", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("最新一条正文相同，就不再写一条", architecture)
        self.assertIn("gh api --jq", architecture)

    def test_operations_records_the_store_link_stop_names(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M309（2026-12-23，探测器停因不再把限流收成解析失败）", 1)[1]
        self.assertIn("2026-12-22T20:38:06Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("rate-limit", section)
        self.assertIn("gateway-error", section)
        self.assertIn("2.10.0.0", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #331", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("rate-limit", architecture)
        self.assertIn("gateway-error", architecture)
        self.assertIn("SecuredFragment", architecture)
        self.assertIn("这三步各自最多等 30 秒", architecture)
        self.assertIn("空正文、非 XML 或 SOAP Fault 都失败", architecture)

    def test_operations_records_the_first_screen_button_destination(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M318（2026-12-23，首屏按钮说明和点下去的去向）", 1)[1]
        self.assertIn("2026-12-22T23:14:47Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("222738263", section)
        self.assertIn("212.4 MB", section)
        self.assertIn("点下去打开最新 Release 页面", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)
        self.assertNotIn("fixes #", section)

    def test_operations_records_the_first_screen_blur_removal(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M312（2026-12-23，下载页去掉首屏毛玻璃）", 1)[1]
        self.assertIn("2026-12-22T21:27:59Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("gzip 12913", section)
        self.assertIn("gzip 4812", section)
        self.assertIn("gzip 29409", section)
        self.assertIn("backdrop-filter", section)
        self.assertIn("--panel-solid", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)
        self.assertNotIn("fixes #", section)

    def test_operations_records_the_reinstall_exit_code(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M488（2026-12-27，卸掉后再装写出 Installing 和退出码 0）", 1)[1]
        self.assertIn("2026-12-27T01:03:35Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("退出码是 0", section)
        self.assertIn("exit code is 0", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_same_version_account_scope(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M487（2026-12-27，同版已装时普通窗口也写明其他账户没装）", 1)[1]
        self.assertIn("2026-12-27T00:54:09Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("Other accounts on this PC were not installed", section)
        self.assertIn("Write-InstallScope", section)
        self.assertIn("ScriptVersion", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_github_gateway_retry(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M495（2026-12-27，GitHub 网关错误会再读两次）", 1)[1]
        self.assertIn("2026-12-27T02:28:26Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("502、503 或 504", section)
        self.assertIn("最多三次", section)
        self.assertIn("429 和 404 仍是第一次就停", section)
        self.assertIn("已发布的 `Install-Muse.ps1`", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_summary_after_a_failed_mirror_job(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M616（2026-12-29，失败的镜像任务仍写摘要）", 1)[1]
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt", section)
        self.assertNotIn("2026-12-27T19:37:35Z", section)
        self.assertIn("`shouldRelease` 是 false", section)
        self.assertIn("if: always()", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_exit_codes_25_and_46(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("| 25 | `-WhatIf` 和 `-Online` 一起用，预览不下载 |", table)
        self.assertIn("去掉 `-Online` 预览文件夹里已有的文件，或去掉 `-WhatIf` 再下载并安装", table)
        self.assertIn("| 46 | 记录的签名不是 Valid 或 Pkcs7Verified", table)
        self.assertIn("不要关掉证书检查", table)
        section = text.split("## M547（2026-12-28，退出码表补上 25 和 46）", 1)[1]
        self.assertIn("2026-12-27T19:25:54Z", section)
        self.assertIn("`shouldRelease` 是 false", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("25 是 `-WhatIf` 和 `-Online` 一起用", readme)
        self.assertIn("这不是下载中断，也不是退出码 30", readme)
        self.assertIn("25 is `-WhatIf` together with `-Online`", readme_en)
        self.assertIn("it is not exit code 30", readme_en)

    def test_operations_records_the_unreadable_not_found_stop(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M536（2026-12-28，空的 404 不再当成没有发布）", 1)[1]
        self.assertIn("2026-12-27T18:01:16Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("空正文、坏 JSON 和数组或 `null`", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertNotIn("closes #", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("404 只有在正文是 JSON 对象时才表示没有这个 Release", architecture)

    def test_operations_records_the_retried_download_status(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M486（2026-12-27，下载失败不再把已重试的 429 说成还没试过）", 1)[1]
        self.assertIn("2026-12-27T00:35:34Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("returned error:", section)
        self.assertIn("这不是限速", section)
        self.assertIn("这不是代理拒绝", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_temp_disk_space_check(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M485（2026-12-27，下载前同时检查临时盘和目标盘）", 1)[1]
        self.assertIn("2026-12-27T00:25:55Z", section)
        self.assertIn("shouldRelease` 是 false", section)
        self.assertIn("至少 700 MB", section)
        self.assertIn("退出码 36", section)
        self.assertIn("ScriptVersion", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertNotIn("closes #", section)
        self.assertNotIn("fixes #", section)

    def test_operations_records_the_drive_letter_space_check(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M311（2026-12-23，安装脚本只在盘符上查剩余空间）", 1)[1]
        self.assertIn("2026-12-22T21:06:26Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("Get-PSDrive", section)
        self.assertIn("700 MB", section)
        self.assertIn("ScriptVersion", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)
        self.assertNotIn("fixes #", section)

    def test_operations_records_the_share_blurb_version(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M310（2026-12-23，分享短文不再把旧版写成 latest）", 1)[1]
        self.assertIn("2026-12-22T20:52:30Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("51151707788", section)
        self.assertIn("编号 331", section)
        self.assertIn("stars 2，forks 2", section)
        self.assertIn("YOIMIYA66/muse-windows-install", section)
        self.assertIn("12 stars", section)
        self.assertIn("没有在 ARM 电脑上装过", section)
        self.assertIn("50652361914", section)
        self.assertIn("已发布资产没有改", section)
        self.assertIn("非官方声明没有改", section)
        self.assertNotIn("closes #331", section)
        share = (ROOT / "docs" / "share.md").read_text(encoding="utf-8")
        self.assertIn("2026-12-25 核对时，最新版是 `7.19.0.0`", share)
        self.assertNotIn("2026-12-24 核对时，最新版是 `7.16.0.0`", share)
        self.assertNotIn("最新版是 `6.39.200.0`", share)
        self.assertNotIn("最新版仍是 `6.36.100.0`", share)

    def test_operations_records_the_unpublished_download_sentence(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M256（2026-12-22，已发布脚本的「没有落成文件」后半句还没发出去）", 1)[1]
        self.assertIn("2026-12-21T16:42:14Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("50844478204", section)
        self.assertIn("absence:commented:273", section)
        self.assertIn("absence-close:skipped", section)
        self.assertIn("36900", section)
        self.assertIn("ScriptVersion: 2026-12-19", section)
        self.assertIn("6665b07d4f83dd09537d9cc1b02955e5162a50c6ca0dfd290d0f17ee9165b6d0", section)
        self.assertIn("did not produce a file", section)
        self.assertIn("已发布的 `6.36.100.0` 不改、不重发", section)
        self.assertIn("2 stars、2 forks", section)

    def test_operations_records_the_channel_recheck(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M233（2026-12-21，分发渠道再核对）", 1)[1]
        self.assertIn("2026-12-21T04:44:48Z", section)
        self.assertIn("shouldRelease=false", section)
        self.assertIn("04:47:00Z", section)
        self.assertIn("记为丢掉", section)
        self.assertIn("17,470", section)
        self.assertIn("Validation-Domain", section)
        self.assertIn("把它改成 `2026-12-21`", section)
        self.assertIn("50731179560", section)
        self.assertIn("e031433", section)
        self.assertIn("lastmod` 是 `2026-12-21`", section)
        self.assertIn("已发布的 Release 资产没有改", section)

    def test_runtime_download_directory_is_not_used_as_the_file(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M248（2026-12-21，运行库发布者对不上仍会发布）", 1)[1].split("## ", 1)[0]
        self.assertIn(
            "https://aka.ms/windowsappsdk/2.7/2.7.2/windowsappruntimeinstall-x64.exe",
            section,
        )
        self.assertIn(
            "https://aka.ms/windowsappsdk/2.7/2.7.2/Microsoft.WindowsAppRuntime.Redist.2.7.zip",
            section,
        )
        self.assertIn("目录短链 `https://aka.ms/windowsappsdk/2.7/2.7.2/` 会打开 Bing", section)
        self.assertNotIn("都在 `https://aka.ms/windowsappsdk/2.7/2.7.2/`", section)
        record = text.split("## M290（2026-12-22，运行库目录短链打开的是 Bing）", 1)[1]
        self.assertIn("2026-12-22T00:04:19Z", record)
        self.assertIn("125485368", record)
        self.assertIn("547324961", record)
        self.assertIn("编号 273", record)
        self.assertNotIn("closes #", record)

    def _check_documents(self, paths):
        checked = 0
        for path in paths:
            text = path.read_text(encoding="utf-8")
            headings = self._heading_slugs(text)
            for match in re.finditer(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)", text):
                target = match.group(2)
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                checked += 1
                self._assert_local_target(path, target, headings)
            if path.suffix == ".html":
                for href in re.findall(r"(?:href|src)=\"(\./[^\"]+)\"", text):
                    checked += 1
                    file_part = href[2:].split("#", 1)[0].split("?", 1)[0]
                    if not file_part:
                        continue
                    file_path = ROOT / "web" / file_part
                    self.assertTrue(file_path.is_file(), href)
                for src in re.findall(r"src=\"(\./[^\"?]+\.js)\?v=([0-9a-f]{12})\"", text):
                    digest = hashlib.sha256((ROOT / "web" / src[0][2:]).read_bytes()).hexdigest()
                    self.assertEqual(digest[:12], src[1])
                for href in re.findall(r"href=\"(\./[^\"?]+\.css)\?v=([0-9a-f]{12})\"", text):
                    digest = hashlib.sha256((ROOT / "web" / href[0][2:]).read_bytes()).hexdigest()
                    self.assertEqual(digest[:12], href[1])
        return checked

    def _assert_local_target(self, source, target, source_headings):
        fragment = None
        file_part = target
        if target.startswith("#"):
            self.assertIn(urllib.parse.unquote(target[1:]), source_headings, f"{source}: {target}")
            return
        if "#" in target:
            file_part, fragment = target.split("#", 1)
        destination = (source.parent / file_part).resolve()
        self.assertTrue(str(destination).startswith(str(ROOT)), target)
        self.assertTrue(destination.exists(), f"{source}: {target}")
        if fragment is None or destination.suffix != ".md":
            return
        headings = self._heading_slugs(destination.read_text(encoding="utf-8"))
        self.assertIn(urllib.parse.unquote(fragment), headings, f"{source}: {target}")

    def _heading_slugs(self, text):
        counts = {}
        headings = set()
        for match in re.finditer(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.M):
            raw = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", match.group(1).strip()).replace("`", "")
            base = re.sub(r"\s", "-", re.sub(r"[^\w\s\-]", "", raw.lower(), flags=re.UNICODE))
            seen = counts.get(base, 0)
            counts[base] = seen + 1
            headings.add(base if seen == 0 else f"{base}-{seen}")
        return headings

class DownloadPageReleaseFixtureTests(unittest.TestCase):
    """Run the download page against fixture releases. Nothing is fetched."""

    def test_a_newer_release_replaces_the_static_version_and_a_rate_limit_removes_it(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        baked = json.loads(page.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0])
        self.assertNotIn("softwareVersion", baked)
        self.assertNotIn("fileSize", baked)
        self.assertEqual(baked["publisher"]["name"], "muse-app-mirror (unofficial)")
        self.assertEqual(
            baked["downloadUrl"],
            "https://github.com/Happiness-J/muse-app-mirror/releases/latest",
        )
        newer = {
            "tag_name": "muse-app-9.9.9.9",
            "published_at": "2026-12-21T00:00:00Z",
            "assets": [
                {
                    "name": "Facebook.Muse_9.9.9.9_neutral_~_x.msixbundle",
                    "size": 222633742,
                    "browser_download_url": "https://example.test/muse-app-9.9.9.9.msixbundle",
                }
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": newer},
                {"status": 200, "body": {"workflow_runs": [{"created_at": "2026-12-21T05:49:38Z", "conclusion": "success"}]}},
                {"status": 403, "body": {"message": "API rate limit exceeded"}},
            ]
        )
        self.assertEqual(loaded[0]["softwareVersion"], "9.9.9.9")
        self.assertEqual(loaded[0]["fileSize"], "222633742")
        self.assertEqual(loaded[0]["href"], "https://example.test/muse-app-9.9.9.9.msixbundle")
        self.assertIn("9.9.9.9", loaded[0]["label"])
        self.assertNotIn("6.36.100.0", loaded[0]["meta"])
        self.assertIn("9.9.9.9", loaded[0]["meta"])
        self.assertNotIn("最近一次成功探测", loaded[0]["meta"])
        self.assertNotIn("Last successful probe", loaded[0]["meta"])
        self.assertTrue(loaded[1]["versionPresent"])
        self.assertEqual(loaded[1]["softwareVersion"], "7.19.0.0")
        self.assertEqual(loaded[1]["fileSize"], "227714195")
        self.assertIn("/releases/download/muse-app-7.19.0.0/", loaded[1]["href"])
        self.assertNotEqual(loaded[1]["href"], "https://github.com/fixture/mirror/releases/latest")
        self.assertEqual(loaded[1]["softwareVersion"], "7.19.0.0")
        self.assertEqual(loaded[1]["fileSize"], "227714195")
        self.assertEqual(loaded[1]["downloadUrl"], loaded[1]["href"])
        self.assertIn("下载钮改用页面记下的最近一版", loaded[1]["status"])
        self.assertNotIn("最新 Release", loaded[1]["status"])
        self.assertNotIn("HTTP 403", loaded[1]["status"])
        self.assertNotIn("9.9.9.9", loaded[1]["meta"])
        self.assertNotIn("6.36.100.0", loaded[1]["meta"])
        self.assertNotIn("6.36.100.0", loaded[1]["label"])
        self.assertIn("7.19.0.0", loaded[1]["meta"])
        self.assertIn("页面记下的最近一版", loaded[1]["meta"])
        self.assertIn("7.19.0.0", loaded[1]["label"])
        self.assertIn("/releases/download/muse-app-7.19.0.0/Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", loaded[1]["href"])
        saved_name = "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle"
        self.assertIn("'.\\" + saved_name, loaded[1]["verify"])
        self.assertEqual(loaded[1]["verify"].count(saved_name), 2)
        self.assertNotIn("<主包文件名>", loaded[1]["verify"])

        self.assertTrue(loaded[1]["versionPresent"])
        self.assertEqual(loaded[1]["softwareVersion"], "7.19.0.0")
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", loaded[1]["fileMeta"])

    def test_a_workflow_page_past_one_mebibyte_is_not_a_probe_time(self):
        """A successful workflow page past 1 MiB is not the last probe time.

        The live page asks for one successful mirror run. That page is a few
        kilobytes. response.json() still reads a larger body, and a prefix
        that is a workflow object would become the probe time. A page inside
        the limit still sets it. Past the limit, the version line stays and
        the probe time stays blank.
        """
        newer = {
            "tag_name": "muse-app-9.9.9.9",
            "published_at": "2026-12-21T00:00:00Z",
            "assets": [
                {
                    "name": "Facebook.Muse_9.9.9.9_neutral_~_x.msixbundle",
                    "size": 222633742,
                    "browser_download_url": "https://example.test/muse-app-9.9.9.9.msixbundle",
                }
            ],
        }
        small = {"workflow_runs": [{"created_at": "2026-12-21T05:49:38Z", "conclusion": "success"}]}
        huge = '{"workflow_runs":[{"created_at":"2099-01-01T00:00:00Z"}]}' + (" " * (1024 * 1024))
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": newer},
                {"status": 200, "body": small},
                {"status": 200, "body": newer},
                {"status": 200, "body": huge, "raw": True},
            ]
        )
        self.assertEqual(loaded[0]["softwareVersion"], "9.9.9.9")
        self.assertEqual(loaded[0]["href"], "https://example.test/muse-app-9.9.9.9.msixbundle")
        self.assertIn("2026-12-21", loaded[0]["meta"])
        self.assertEqual(loaded[1]["softwareVersion"], "9.9.9.9")
        self.assertEqual(loaded[1]["href"], "https://example.test/muse-app-9.9.9.9.msixbundle")
        self.assertNotIn("2099-01-01", loaded[1]["meta"])
        self.assertNotIn("最近一次成功探测", loaded[1]["meta"])
        self.assertNotIn("Last successful probe", loaded[1]["meta"])

    def test_a_latest_release_past_one_mebibyte_keeps_the_saved_version(self):
        """A latest Release body past 1 MiB is not this version.

        The live page reads /releases/latest and replaces the saved package.
        That body is a few dozen kilobytes. response.json() still reads a
        larger body, and a prefix that is a Release object would become the
        download. A body inside the limit still replaces it. Past the limit,
        the button returns to the version saved in the page.
        """
        newer = {
            "tag_name": "muse-app-9.9.9.9",
            "published_at": "2026-12-21T00:00:00Z",
            "assets": [
                {
                    "name": "Facebook.Muse_9.9.9.9_neutral_~_x.msixbundle",
                    "size": 222633742,
                    "browser_download_url": "https://example.test/muse-app-9.9.9.9.msixbundle",
                }
            ],
        }
        huge = (
            '{"tag_name":"muse-app-8.8.8.8","assets":[{"name":"Facebook.Muse_8.8.8.8.msixbundle",'
            '"browser_download_url":"https://example.test/huge.msixbundle","size":1}]}'
            + (" " * (1024 * 1024))
        )
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": newer},
                {"status": 200, "body": {"workflow_runs": []}},
                {"status": 200, "body": huge, "raw": True},
            ]
        )
        self.assertEqual(loaded[0]["softwareVersion"], "9.9.9.9")
        self.assertEqual(loaded[0]["href"], "https://example.test/muse-app-9.9.9.9.msixbundle")
        self.assertIn("9.9.9.9", loaded[0]["meta"])
        self.assertIn("下载钮改用页面记下的最近一版", loaded[1]["status"])
        self.assertNotIn("8.8.8.8", loaded[1]["meta"])
        self.assertNotIn("8.8.8.8", loaded[1]["label"])
        self.assertNotIn("8.8.8.8", loaded[1]["href"])
        self.assertIn("7.19.0.0", loaded[1]["meta"])
        self.assertIn("/releases/download/muse-app-7.19.0.0/", loaded[1]["href"])
        self.assertEqual(loaded[1]["softwareVersion"], "7.19.0.0")
        self.assertEqual(loaded[1]["fileSize"], "227714195")
        self.assertEqual(loaded[1]["downloadUrl"], loaded[1]["href"])

    def test_operations_records_the_latest_release_page_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M572（2026-12-29，最新 Release 正文超过 1 MiB 不再换成这一版）", 1)[1]
        self.assertIn("2026-12-28T18:47:20Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)

    def test_a_rate_limit_shows_the_bundled_release_instead_of_an_unread_version(self):
        """GitHub API 403 still shows the version saved in the page.

        The live page used to print that the version was not read and point
        the button at /releases/latest. A visitor then never sees a version.
        The saved package is shown instead. JSON-LD uses that same saved
        version and byte size. A successful API response still replaces it.
        """
        saved = self.run_page_fetch(
            [
                {"status": 403, "body": {"message": "API rate limit exceeded"}},
            ]
        )
        shown = saved[0]
        self.assertIn("下载钮改用页面记下的最近一版", shown["status"])
        self.assertNotIn("最新 Release", shown["status"])
        self.assertNotIn("HTTP 403", shown["status"])
        self.assertIn("7.19.0.0", shown["meta"])
        self.assertIn("版本 7.19.0.0", shown["meta"])
        self.assertIn("2026-12-25", shown["meta"])
        self.assertIn("页面记下的最近一版", shown["meta"])
        self.assertNotIn("版本没读到", shown["meta"])
        self.assertIn("下载 Muse 7.19.0.0", shown["label"])
        self.assertEqual(
            shown["href"],
            "https://github.com/fixture/mirror/releases/download/muse-app-7.19.0.0/"
            "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
        )
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", shown["fileMeta"])
        self.assertIn("217.2 MB", shown["fileMeta"])
        saved_name = "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle"
        self.assertIn("'.\\" + saved_name, shown["verify"])
        self.assertEqual(shown["verify"].count(saved_name), 2)
        self.assertNotIn("<主包文件名>", shown["verify"])
        self.assertNotIn("<package file name>", shown["verify"])
        self.assertTrue(shown["versionPresent"])
        self.assertEqual(shown["softwareVersion"], "7.19.0.0")
        self.assertEqual(shown["fileSize"], "227714195")
        self.assertEqual(
            shown["downloadUrl"],
            "https://github.com/fixture/mirror/releases/download/muse-app-7.19.0.0/"
            "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle",
        )
        self.assertEqual(
            shown["releaseHref"],
            "https://github.com/fixture/mirror/releases/tag/muse-app-7.19.0.0",
        )
        self.assertEqual(
            shown["checksumHref"],
            "https://github.com/fixture/mirror/releases/download/muse-app-7.19.0.0/SHA256SUMS-windows.txt",
        )
        self.assertEqual(
            shown["manualHref"],
            "https://github.com/fixture/mirror/releases/tag/muse-app-7.19.0.0",
        )
        self.assertNotIn("/releases/latest", shown["checksumHref"])
        self.assertNotIn("/releases/latest", shown["manualHref"])
        self.assertEqual(shown["links"], [{"text": "版本号没读到，这一版的依赖和校验链接已清掉。", "href": ""}])
        newer = {
            "tag_name": "muse-app-9.1.0.0",
            "published_at": "2026-12-26T01:02:03Z",
            "assets": [
                {
                    "name": "Facebook.Muse_9.1.0.0_neutral_~_x.msixbundle",
                    "size": 1000,
                    "browser_download_url": "https://example.test/muse-app-9.1.0.0.msixbundle",
                }
            ],
        }
        replaced = self.run_page_fetch(
            [
                {"status": 200, "body": newer},
                {"status": 200, "body": {"workflow_runs": []}},
            ]
        )
        live = replaced[0]
        self.assertEqual(live["softwareVersion"], "9.1.0.0")
        self.assertEqual(live["href"], "https://example.test/muse-app-9.1.0.0.msixbundle")
        self.assertNotIn("7.19.0.0", live["meta"])
        self.assertNotIn("页面记下的最近一版", live["meta"])

    def test_bundled_release_matches_the_latest_published_package(self):
        """The saved page version is the GitHub latest package, not an older one.

        Publishing does not rewrite the page. This reads the public latest
        release and its release-manifest.json, with no token, and fails when
        the saved version, package name, or byte size lags that release.
        CI has no GH_TOKEN, so this does not call gh. The manifest keeps the
        store tilde; GitHub stores that character as a dot, and so does the page.
        """
        import urllib.request

        def read_public(url):
            request = urllib.request.Request(url, headers={"User-Agent": "muse-app-mirror-tests"})
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    if response.status == 429:
                        self.fail("GitHub HTTP 429; stop and do not retry")
                    return response.read(), response.geturl()
            except urllib.error.HTTPError as error:
                if error.code == 429:
                    self.fail("GitHub HTTP 429; stop and do not retry")
                raise

        _page, final_url = read_public("https://github.com/Happiness-J/muse-app-mirror/releases/latest")
        tag = final_url.rstrip("/").rsplit("/", 1)[-1]
        self.assertTrue(tag.startswith("muse-app-"), final_url)
        manifest_bytes, _manifest_url = read_public(
            "https://github.com/Happiness-J/muse-app-mirror/releases/download/"
            + tag
            + "/release-manifest.json"
        )
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        windows = manifest["windows"]
        published_name = str(windows["fileName"]).replace("~", ".")
        bundle = json.loads(
            (ROOT / "web" / "app.js").read_text(encoding="utf-8").split("var bundledRelease = ", 1)[1].split(";", 1)[0]
        )
        self.assertEqual(bundle["version"], tag.removeprefix("muse-app-"))
        self.assertEqual(bundle["version"], windows["version"])
        self.assertEqual(bundle["name"], published_name)
        self.assertEqual(bundle["size"], windows["contentLength"])
        self.assertNotIn("~", bundle["name"])
        release_page, _release_url = read_public(
            "https://github.com/Happiness-J/muse-app-mirror/releases/tag/" + tag
        )
        published = re.search(
            rb'datetime="(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)"',
            release_page,
        )
        self.assertIsNotNone(published, "latest release page has no publish time")
        self.assertEqual(bundle["published_at"][:16], published.group(1).decode("ascii")[:16])

    def test_documented_latest_matches_the_bundled_release(self):
        """README and the share note name the same latest as the page fallback.

        Publishing a release updates bundledRelease in web/app.js. These three
        documents must name that version as latest in the same change, or this
        test fails. Older rows may stay. The disclaimer text is not touched.
        """
        bundle = json.loads(
            (ROOT / "web" / "app.js").read_text(encoding="utf-8").split("var bundledRelease = ", 1)[1].split(";", 1)[0]
        )
        version = bundle["version"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+\.\d+$")
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        share = (ROOT / "docs" / "share.md").read_text(encoding="utf-8")
        section_zh = readme_zh.split("## 版本与发布规则", 1)[1].split("\n## ", 1)[0]
        section_en = readme_en.split("## Version and release rules", 1)[1].split("\n## ", 1)[0]
        share_zh, share_en = share.split("## English", 1)
        self.assertIn(f"的 latest 是 `muse-app-{version}`", section_zh)
        self.assertIn(f"| {version} |", section_zh)
        self.assertIn(f"{bundle['size']} 字节，是 latest", section_zh)
        self.assertEqual(section_zh.count("是 latest"), 1)
        self.assertIn(f"latest is `muse-app-{version}`", section_en)
        self.assertIn(f"| {version} |", section_en)
        self.assertIn(f"{bundle['size']} bytes, and is latest", section_en)
        self.assertEqual(section_en.count("and is latest"), 1)
        self.assertIn(f"最新版是 `{version}`", share_zh)
        self.assertIn(f"the latest build was `{version}`", share_en)
        for stale in ("7.17.0.0", "7.16.0.0", "6.39.200.0"):
            if stale == version:
                continue
            self.assertNotIn(f"的 latest 是 `muse-app-{stale}`", section_zh)
            self.assertNotIn(f"latest is `muse-app-{stale}`", section_en)
            self.assertNotIn(f"最新版是 `{stale}`", share_zh)
            self.assertNotIn(f"the latest build was `{stale}`", share_en)

    def test_failed_reload_clears_the_previous_file_list_and_an_empty_checksum_has_no_link(self):
        def asset(name, size, url):
            body = {"name": name, "browser_download_url": url}
            if size is not None:
                body["size"] = size
            return body

        ready = {
            "tag_name": "muse-app-6.36.100.0",
            "published_at": "2026-12-19T01:48:20Z",
            "assets": [
                asset("Facebook.Muse_6.36.100.0_neutral_~_x.msixbundle", 222633742, "https://example.test/main"),
                asset("Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx", 1048576, "https://example.test/x64"),
                asset("SHA256SUMS-windows.txt", 400, "https://example.test/sums"),
                asset("release-manifest.json", 800, "https://example.test/manifest"),
                asset("Install-Muse.ps1", 12000, "https://example.test/script"),
            ],
        }
        empty_checksum = {
            "tag_name": "muse-app-6.36.100.0",
            "published_at": "2026-12-19T01:48:20Z",
            "assets": [
                asset("Facebook.Muse_6.36.100.0_neutral_~_x.msixbundle", 222633742, "https://example.test/main"),
                asset("SHA256SUMS-windows.txt", 0, "https://example.test/sums"),
                asset("release-manifest.json", None, "https://example.test/manifest"),
                asset("Install-Muse.ps1", 12000, "https://example.test/script"),
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": [{"created_at": "2026-12-21T06:27:27Z", "event": "schedule"}]}},
                {"status": 200, "body": empty_checksum},
                {"status": 200, "body": {"workflow_runs": []}},
                {"status": 500, "body": {"message": "unavailable"}},
            ]
        )
        self.assertEqual(loaded[0]["links"][0]["href"], "https://example.test/sums")
        self.assertEqual(loaded[1]["softwareVersion"], "6.36.100.0")
        self.assertEqual(loaded[1]["fileSize"], "222633742")
        self.assertEqual(loaded[1]["links"][0]["text"], "SHA-256 校验和 · 0 字节，未提供下载")
        self.assertEqual(loaded[1]["links"][0]["href"], "")
        self.assertEqual(loaded[1]["links"][1]["text"], "release-manifest.json · 0 字节，未提供下载")
        self.assertNotIn("https://example.test/sums", str(loaded[1]["links"]))
        self.assertNotIn("https://example.test/manifest", str(loaded[1]["links"]))
        self.assertEqual(loaded[1]["links"][2]["href"], "https://example.test/script")
        self.assertEqual(loaded[2]["softwareVersion"], "7.19.0.0")
        self.assertEqual(loaded[2]["fileSize"], "227714195")
        self.assertEqual(loaded[2]["downloadUrl"], loaded[2]["href"])
        self.assertIn("下载钮改用页面记下的最近一版", loaded[2]["status"])
        self.assertNotIn("最新 Release", loaded[2]["status"])
        self.assertNotIn("HTTP 500", loaded[2]["status"])
        self.assertEqual(loaded[2]["links"], [{"text": "版本号没读到，这一版的依赖和校验链接已清掉。", "href": ""}])
        self.assertEqual(loaded[2]["deps"], [{"text": "版本号没读到，这一版的依赖和校验链接已清掉。", "href": ""}])
        self.assertNotIn("example.test", loaded[2]["status"])
        self.assertNotIn("https://example.test", str(loaded[2]["links"] + loaded[2]["deps"]))


    def test_a_main_package_without_https_is_not_ready_and_a_failed_reload_clears_its_name(self):
        main = "Facebook.Muse_6.39.200.0_neutral_~_x.msixbundle"
        unlinked = {
            "tag_name": "muse-app-6.39.200.0",
            "published_at": "2026-12-22T12:11:40Z",
            "assets": [
                {"name": main, "size": 222738263},
                {
                    "name": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
                    "size": 1048576,
                    "browser_download_url": "http://example.test/runtime",
                },
                {"name": "SHA256SUMS-windows.txt", "size": 400, "browser_download_url": "https://example.test/sums"},
            ],
        }
        plain_http = {
            "tag_name": "muse-app-6.39.200.0",
            "assets": [
                {"name": main, "size": 222738263, "browser_download_url": "http://example.test/main"},
            ],
        }
        ready = {
            "tag_name": "muse-app-6.39.200.0",
            "published_at": "2026-12-22T12:11:40Z",
            "assets": [
                {"name": main, "size": 222738263, "browser_download_url": "https://example.test/main"},
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": unlinked},
                {"status": 200, "body": {"workflow_runs": []}},
                {"status": 200, "body": plain_http},
                {"status": 200, "body": {"workflow_runs": []}},
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": [{"created_at": "2026-12-22T19:40:04Z"}]}},
                {"status": 403, "body": {"message": "API rate limit exceeded"}},
                {"status": 200, "body": "<html>rate limit</html>"},
                {"status": 200, "body": None},
            ]
        )
        self.assertEqual(loaded[0]["href"], "#")
        self.assertIsNone(loaded[0]["buttonDisabled"] and None)
        self.assertEqual(loaded[0]["buttonDisabled"], "true")
        self.assertIn("disabled", loaded[0]["buttonClass"])
        self.assertNotIn("已就绪", loaded[0]["status"])
        self.assertIn("没有 https 下载地址", loaded[0]["status"])
        self.assertNotIn("undefined", loaded[0]["href"])
        self.assertEqual(loaded[0]["hash"], "读取 Release 后显示主包文件名。SHA-256 在下方校验文件里，一行一个。")
        self.assertIn("<主包文件名>.msixbundle", loaded[0]["verify"])
        self.assertIn(".Hash.ToLowerInvariant()", loaded[0]["verify"])
        self.assertNotIn("6.36.100.0", loaded[0]["verify"])
        self.assertNotIn("6.39.200.0", loaded[0]["verify"])
        self.assertEqual(loaded[0]["verify"].count("-LiteralPath"), 2)
        self.assertEqual(loaded[0]["deps"][0]["href"], "")
        self.assertIn("0 字节，未提供下载", loaded[0]["deps"][0]["text"])
        self.assertNotIn("http://example.test/runtime", str(loaded[0]["deps"]))
        self.assertEqual(loaded[0]["links"][0]["href"], "https://example.test/sums")
        self.assertEqual(loaded[1]["href"], "#")
        self.assertIn("没有 https 下载地址", loaded[1]["status"])
        self.assertNotIn("http://example.test/main", loaded[1]["href"])
        self.assertEqual(loaded[2]["href"], "https://example.test/main")
        self.assertEqual(loaded[2]["status"], "")
        self.assertIn(main, loaded[2]["hash"])
        self.assertIn(main, loaded[2]["verify"])
        self.assertEqual(loaded[2]["verify"].count("(Get-FileHash -Algorithm SHA256 -LiteralPath"), 1)
        self.assertEqual(loaded[2]["verify"].count(".Hash.ToLowerInvariant()"), 1)
        self.assertEqual(loaded[2]["verify"].count("Get-AuthenticodeSignature -LiteralPath"), 1)
        self.assertEqual(loaded[2]["verify"].count(main), 2)
        self.assertLess(loaded[2]["verify"].index("Get-FileHash"), loaded[2]["verify"].index("Get-AuthenticodeSignature"))
        self.assertIn("/releases/download/muse-app-7.19.0.0/", loaded[3]["href"])
        self.assertNotEqual(loaded[3]["href"], "https://github.com/fixture/mirror/releases/latest")
        self.assertIn("下载钮改用页面记下的最近一版", loaded[3]["status"])
        self.assertNotIn("最新 Release", loaded[3]["status"])
        self.assertNotIn("HTTP 403", loaded[3]["status"])
        self.assertNotIn(main, loaded[3]["hash"])
        saved_name = "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle"
        self.assertIn(saved_name, loaded[3]["verify"])
        self.assertNotIn("<主包文件名>", loaded[3]["verify"])
        self.assertNotIn(main, loaded[3]["verify"])
        self.assertNotIn(main, loaded[3]["verify"])
        self.assertNotIn("6.36.100.0", loaded[3]["verify"])
        self.assertEqual(loaded[3]["releaseHref"], "https://github.com/fixture/mirror/releases/tag/muse-app-7.19.0.0")
        self.assertEqual(
            loaded[3]["checksumHref"],
            "https://github.com/fixture/mirror/releases/download/muse-app-7.19.0.0/SHA256SUMS-windows.txt",
        )
        self.assertNotIn("/releases/latest", loaded[3]["checksumHref"])
        self.assertNotIn("6.39.200.0", loaded[3]["meta"])
        self.assertIn("下载钮改用页面记下的最近一版", loaded[4]["status"])
        self.assertNotIn("最新 Release", loaded[4]["status"])
        self.assertNotIn("Unexpected token", loaded[4]["status"])
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", loaded[4]["hash"])
        self.assertEqual(loaded[4]["releaseHref"], "https://github.com/fixture/mirror/releases/tag/muse-app-7.19.0.0")
        self.assertIn("下载钮改用页面记下的最近一版", loaded[5]["status"])
        self.assertNotIn("最新 Release", loaded[5]["status"])
        self.assertNotIn("reading 'assets'", loaded[5]["status"])
        self.assertEqual(loaded[5]["softwareVersion"], "7.19.0.0")
        self.assertEqual(loaded[5]["fileSize"], "227714195")
        self.assertEqual(loaded[5]["downloadUrl"], loaded[5]["href"])
        self.assertIn("/releases/download/muse-app-7.19.0.0/", loaded[5]["href"])
        self.assertEqual(loaded[5]["links"][0]["href"], "")

    def run_page_fetch(self, responses, english=False, switch_language=""):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        start = page.rfind("  bindTheme();")
        page = page[:start] + (
            "  window.__reloadDownload = load;\n"
            "  window.__switchDownloadLanguage = function (code) {\n"
            "    var button = byId(code === \"en\" ? \"lang-en\" : \"lang-zh\");\n"
            "    if (button && button.click) button.click();\n"
            "  };\n"
            "  bindTheme();\n"
            "  bindHashCopy();\n"
            "  bindLanguage();\n"
            "  load();\n"
            "})();\n"
        )
        if english:
            page = page.replace(
                'fetch("https://api.github.com/repos/" + repo + "/releases/latest", {',
                'window.__waitingMeta = byId("release-meta") ? byId("release-meta").textContent : "";\n'
                '    window.__waitingFile = byId("main-download-meta") ? byId("main-download-meta").textContent : "";\n'
                '    fetch("https://api.github.com/repos/" + repo + "/releases/latest", {',
                1,
            )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            response_path = root / "responses.json"
            page_path.write_text(page, encoding="utf-8")
            response_path.write_text(json.dumps(responses), encoding="utf-8")
            env = os.environ.copy()
            env["M223_PAGE"] = str(page_path)
            env["M223_RESPONSES"] = str(response_path)
            if english:
                env["M339_LANG"] = "en"
            if switch_language:
                env["M342_SWITCH"] = switch_language
            env["M339_CSS"] = str(ROOT / "web" / "styles.css")
            completed = subprocess.run(
                [node, str(ROOT / "tests" / "fixtures" / "download_page_freshness.js")],
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def run_page(self, releases):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        start = page.rfind("  bindTheme();")
        page = page[:start] + (
            "  window.__renderRelease = renderRelease;\n"
            "  window.__prepareDownload = function () { latestRelease = null; loadError = null; load(); };\n"
            "  window.__page = { set latestRelease(value) { latestRelease = value; } };\n"
            "  bindTheme();\n"
            "  bindHashCopy();\n"
            "  bindLanguage();\n"
            "})();\n"
        )
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M202_PAGE, "utf8");
const releases = JSON.parse(fs.readFileSync(process.env.M202_RELEASES, "utf8"));

function element(id) {
  const node = {
    id: id,
    _text: "",
    className: "",
    href: "",
    firstChild: null,
    nextSibling: null,
    dataset: {},
    children: [],
    attributes: {},
    set textContent(value) {
      this._text = String(value);
      this.children = [];
      this.firstChild = { textContent: this._text, nextSibling: null };
    },
    get textContent() {
      if (this.firstChild) {
        const parts = [];
        let child = this.firstChild;
        while (child) { parts.push(child.textContent || ""); child = child.nextSibling; }
        return parts.join("");
      }
      if (this.children.length) return this.children.map((child) => child.textContent || "").join("");
      return this._text || "";
    },
    set href(value) { this.attributes.href = String(value); },
    get href() { return this.attributes.href || ""; },
    classList: null,
    appendChild(child) {
      this.children.push(child);
      this.firstChild = this.children[0];
      this.children.forEach((item, index) => { item.nextSibling = this.children[index + 1] || null; });
      this._text = "";
      return child;
    },
    removeChild(child) {
      this.children = this.children.filter((item) => item !== child);
      this.firstChild = this.children[0] || null;
      this.children.forEach((item, index) => { item.nextSibling = this.children[index + 1] || null; });
      return child;
    },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    dispatch(type) {
      const event = { type: type, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
      this.listeners[type](event);
      return event;
    }
  };
  node.listeners = {};
  return node;
}

const elements = {};
function make(id) {
  const node = element(id);
  node.listeners = {};
  node.classList = {
    names: new Set(),
    add(...values) { values.forEach((value) => this.names.add(value)); node.className = Array.from(this.names).join(" "); },
    remove(...values) { values.forEach((value) => this.names.delete(value)); node.className = Array.from(this.names).join(" "); },
    contains(value) { return this.names.has(value); }
  };
  elements[id] = node;
  return node;
}
["status", "release-meta", "main-download", "main-download-label", "main-download-meta", "dependencies", "verification-links", "release-page-link", "hash-value", "verify-command", "copy-hash", "lang-zh", "lang-en"].forEach(make);
const button = elements["main-download"];
button.classList.add("is-pending");
button.setAttribute("aria-disabled", "true");

const document = {
  getElementById(id) { return elements[id] || null; },
  createElement() { return element(""); },
  createDocumentFragment() { return element("fragment"); },
  createTextNode(text) { return { textContent: String(text), nextSibling: null }; },
  documentElement: { getAttribute() { return null; }, hasAttribute() { return false; }, setAttribute() {} },
  querySelector() { return { setAttribute() {}, getAttribute() { return ""; } }; },
  querySelectorAll() { return []; }
};
const windowObject = {
  MUSE_MIRROR_CONFIG: { repo: "fixture/mirror" },
  location: { hostname: "example.test", pathname: "/", search: "" },
  localStorage: { getItem() { return ""; }, setItem() {} },
  matchMedia() { return { matches: false }; },
  setTimeout() { return 0; },
  addEventListener() {}
};
windowObject.window = windowObject;
const context = vm.createContext({ window: windowObject, document: document, console: console, fetch() { return Promise.reject(new Error("fixture fetch blocked")); } });
vm.runInContext(pageSource, context, { filename: "app.js" });
const api = windowObject.__page;
const render = windowObject.__renderRelease;
windowObject.__prepareDownload();
const seen = [];
for (const release of releases) {
  api.latestRelease = release;
  render("fixture/mirror", release);
  const click = button.dispatch("click");
  const meta = elements["main-download-meta"];
  const metaText = meta.textContent;
  seen.push({
    href: button.getAttribute("href"),
    className: button.className,
    prevented: click.defaultPrevented,
    status: elements.status.textContent,
    meta: metaText,
    deps: elements.dependencies.children.map((child) => child.textContent).join("|")
  });
}
process.stdout.write(JSON.stringify(seen));
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            release_path = root / "releases.json"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            release_path.write_text(json.dumps(releases), encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M202_PAGE"] = str(page_path)
            env["M202_RELEASES"] = str(release_path)
            completed = subprocess.run(
                [node, str(harness_path)],
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_missing_main_package_stays_distinct_from_an_empty_one(self):
        missing = {
            "tag_name": "muse-app-1.2.3.4",
            "assets": [
                {
                    "name": "Microsoft.WindowsAppRuntime.2_2.7.2.0_arm__8wekyb3d8bbwe.appx",
                    "size": 0,
                    "browser_download_url": "https://example.test/arm",
                }
            ],
        }
        empty = {
            "tag_name": "muse-app-1.2.3.4",
            "assets": [
                {
                    "name": "Facebook.Muse_1.2.3.4_neutral_~_x.msixbundle",
                    "size": 0,
                    "browser_download_url": "https://example.test/bundle",
                }
            ],
        }
        ready = {
            "tag_name": "muse-app-1.2.3.4",
            "assets": [
                {
                    "name": "Facebook.Muse_1.2.3.4_neutral_~_x.msixbundle",
                    "size": 230686720,
                    "browser_download_url": "https://example.test/bundle",
                },
                {
                    "name": "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx",
                    "size": 1048576,
                    "browser_download_url": "https://example.test/x64",
                },
            ],
        }
        missing_result, empty_result, ready_result = self.run_page([missing, empty, ready])
        self.assertEqual(missing_result["href"], "#")
        self.assertIn("disabled", missing_result["className"])
        self.assertTrue(missing_result["prevented"])
        self.assertIn("没有 .msixbundle 主包", missing_result["status"])
        self.assertNotIn("0 字节", missing_result["status"])
        self.assertIn("Windows App Runtime (arm64)", missing_result["deps"])
        self.assertNotIn("https://example.test/arm", missing_result["deps"])
        self.assertEqual(empty_result["href"], "#")
        self.assertTrue(empty_result["prevented"])
        self.assertIn("主包是 0 字节", empty_result["status"])
        self.assertNotIn("没有 .msixbundle 主包", empty_result["status"])
        self.assertIn("Facebook.Muse_1.2.3.4_neutral_~_x.msixbundle", empty_result["meta"])
        self.assertEqual(ready_result["href"], "https://example.test/bundle")
        self.assertNotIn("disabled", ready_result["className"])
        self.assertFalse(ready_result["prevented"])
        self.assertEqual(ready_result["status"], "")
        self.assertIn("1.2.3.4", ready_result["meta"])
        self.assertNotIn("已找到", ready_result["status"])
        self.assertIn("Windows App Runtime (x64)", ready_result["deps"])


    def test_failed_read_keeps_the_release_page_after_a_language_switch(self):
        main = "Facebook.Muse_7.16.0.0_neutral_~_x.msixbundle"
        ready = {
            "tag_name": "muse-app-7.16.0.0",
            "published_at": "2026-12-23T14:27:12Z",
            "assets": [
                {"name": main, "size": 226692270, "browser_download_url": "https://example.test/main-7.16.msixbundle"},
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": [{"created_at": "2026-12-23T14:26:06Z"}]}},
                {"status": 403, "body": {"message": "API rate limit exceeded"}},
            ],
            switch_language="en",
        )
        ready_page, failed, switched = loaded[0], loaded[1], loaded[2]
        self.assertEqual(ready_page["href"], "https://example.test/main-7.16.msixbundle")
        self.assertIn("7.16.0.0", ready_page["label"])
        self.assertIn("216.2 MB", ready_page["fileMeta"])
        self.assertIn("/releases/download/muse-app-7.19.0.0/", failed["href"])
        self.assertEqual(failed["label"], "下载 Muse 7.19.0.0")
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", failed["fileMeta"])
        self.assertNotIn("216.2 MB", failed["fileMeta"])
        self.assertNotIn(main, failed["fileMeta"])
        self.assertIn("7.19.0.0", failed["meta"])
        self.assertNotIn("7.16.0.0", failed["meta"])
        self.assertEqual(failed["softwareVersion"], "7.19.0.0")
        self.assertEqual(failed["fileSize"], "227714195")
        self.assertEqual(failed["downloadUrl"], failed["href"])
        self.assertIn("/releases/download/muse-app-7.19.0.0/", switched["href"])
        self.assertEqual(switched["label"], "Download Muse 7.19.0.0")
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle", switched["fileMeta"])
        self.assertIn("last version saved in this page", switched["meta"])
        self.assertNotIn("216.2 MB", switched["fileMeta"])
        self.assertNotIn(main, switched["fileMeta"])
        self.assertNotIn("7.16.0.0", switched["label"])
        self.assertNotIn("7.16.0.0", switched["meta"])
        self.assertEqual(switched["softwareVersion"], "7.19.0.0")
        self.assertEqual(switched["fileSize"], "227714195")
        self.assertEqual(switched["downloadUrl"], switched["href"])
        self.assertIn("The download button uses the last version saved in this page", switched["status"])
        self.assertNotIn("latest Release", switched["status"])
        self.assertNotIn("HTTP 403", switched["status"])
        cleared = "The version did not load. This version's dependency and checksum links were cleared."
        self.assertEqual(switched["links"], [{"text": cleared, "href": ""}])
        self.assertEqual(switched["deps"], [{"text": cleared, "href": ""}])
        self.assertNotIn("版本号没读到", str(switched["links"] + switched["deps"]))

    def test_language_switch_restores_the_placeholder_instead_of_an_old_package(self):
        main = "Facebook.Muse_7.16.0.0_neutral_~_x.msixbundle"
        ready = {
            "tag_name": "muse-app-7.16.0.0",
            "published_at": "2026-12-23T14:27:12Z",
            "assets": [
                {"name": main, "size": 226692270, "browser_download_url": "https://example.test/main"},
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": []}},
                {"status": 403, "body": {"message": "API rate limit exceeded"}},
            ]
        )
        self.assertEqual(loaded[0]["href"], "https://example.test/main")
        self.assertIn(main, loaded[0]["verify"])
        self.assertNotIn("<主包文件名>", loaded[0]["verify"])
        saved_name = "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle"
        self.assertIn("'.\\" + saved_name, loaded[1]["verify"])
        self.assertEqual(loaded[1]["verify"].count(saved_name), 2)
        self.assertNotIn("<主包文件名>", loaded[1]["verify"])
        self.assertNotIn("7.16.0.0", loaded[1]["verify"])
        self.assertNotIn("6.36.100.0", loaded[1]["verify"])

    def test_english_loading_line_and_loaded_panel_keep_their_height(self):
        main = "Facebook.Muse_7.16.0.0_neutral_~_x.msixbundle"
        ready = {
            "tag_name": "muse-app-7.16.0.0",
            "published_at": "2026-12-23T14:27:12Z",
            "assets": [
                {"name": main, "size": 226692270, "browser_download_url": "https://example.test/main"},
            ],
        }
        seen = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": []}},
            ],
            english=True,
        )
        waiting, loaded = seen[0], seen[1]
        self.assertIn("The version waits for this page's script", waiting["meta"])
        self.assertNotIn("The version is not loaded yet", waiting["meta"])
        self.assertNotIn("还没有读到版本号", waiting["meta"])
        self.assertIn("Without that script, the button below opens the latest Release", waiting["meta"])
        self.assertIn("This button waits for the version", waiting["fileMeta"])
        self.assertEqual(waiting["versionMinHeight"], "1.5em")
        self.assertEqual(waiting["fileMetaMinHeight"], "1.4em")
        self.assertIn("Version 7.16.0.0", loaded["meta"])
        self.assertNotIn("probe", loaded["meta"].lower())
        self.assertEqual(loaded["versionMinHeight"], "1.5em")
        self.assertEqual(loaded["fileMetaMinHeight"], "1.4em")
        self.assertIn("216.2 MB", loaded["fileMeta"])
        self.assertIn(main, loaded["fileMeta"])
        verify_source = (ROOT / "web" / "app.js").read_text(encoding="utf-8").split("function renderRelease", 1)[1].split("function setStructuredVersion", 1)[0]
        self.assertIn("writeVerifyCommand(verifyCommand, mainAsset.name)", verify_source)
        writer = (ROOT / "web" / "app.js").read_text(encoding="utf-8").split("function writeVerifyCommand", 1)[1].split("function placeholderVerifyCommand", 1)[0]
        self.assertIn("appendVerifyLine(node, \"(Get-FileHash -Algorithm SHA256 -LiteralPath\", name)", writer)
        self.assertNotIn("LiteralPath '.", verify_source)
        self.assertNotIn("LiteralPath '.", writer)
        self.assertIn("').Hash.ToLowerInvariant()", writer)
        built = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        glued = "createTextNode(" + chr(34) + " '." + chr(92) + chr(92) + chr(34) + ")"
        self.assertEqual(built.count(glued), 1)

    def test_printed_verify_path_keeps_the_backslash_with_the_file_name(self):
        """A printed check command must not leave the backslash behind the quote.

        The paper wraps the long package name. A break after '.\\' prints a
        line that ends at LiteralPath '.\\' and starts the file name on the
        next line. Pasting those lines is not the path shown on screen.
        The break now sits after the publisher, so '.\\Facebook.Muse_' stays together.
        """
        main = "Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt.msixbundle"
        ready = {
            "tag_name": "muse-app-7.17.0.0",
            "published_at": "2026-12-24T15:58:22Z",
            "assets": [
                {"name": main, "size": 227432582, "browser_download_url": "https://example.test/main"},
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": []}},
            ]
        )
        verify = loaded[0]["verify"]
        self.assertIn("'.\\" + main, verify)
        self.assertNotIn("<主包文件名>", verify)
        built = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        line = built.split("function appendVerifyLine", 1)[1].split("function appendBrokenPackageName", 1)[0]
        glued = "createTextNode(" + chr(34) + " '." + chr(92) + chr(92) + chr(34) + ")"
        broken = "createTextNode(" + chr(34) + " '" + chr(34) + ")"
        self.assertEqual(line.count(glued), 1)
        self.assertNotIn(broken, line)
        name = built.split("function appendBrokenPackageName", 1)[1].split("function fillWrapped", 1)[0]
        self.assertNotIn("tail.slice", name)
        self.assertLess(name.index('pieces[1] + "_"'), name.index("createElement(" + chr(34) + "wbr" + chr(34) + ")"))
        self.assertLess(name.index("createElement(" + chr(34) + "wbr" + chr(34) + ")"), name.index("pieces[index]"))

    def test_shown_package_name_keeps_the_tilde(self):
        """The name under the button and the check command keep the published tilde.

        A break that only knows dots and underscores drops the tilde, so the
        page shows neutral_._ and a copied name is not the file that downloaded.
        The tilde stays in the visible name, and the line can still break there.
        """
        main = "Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt.msixbundle"
        ready = {
            "tag_name": "muse-app-7.17.0.0",
            "published_at": "2026-12-24T15:58:22Z",
            "assets": [
                {"name": main, "size": 227432582, "browser_download_url": "https://example.test/main"},
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": []}},
            ]
        )
        shown = loaded[0]
        self.assertIn(main, shown["fileMeta"])
        self.assertNotIn("neutral_.", shown["fileMeta"])
        self.assertIn("'.\\" + main, shown["verify"])
        self.assertNotIn("neutral_.", shown["verify"])
        self.assertEqual(shown["hash"], main)
        built = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        breaker = built.split("function breakableName", 1)[1].split("function fillBreakable", 1)[0]
        self.assertIn("/([._~])/", breaker)
        name = built.split("function appendBrokenPackageName", 1)[1].split("function fillWrapped", 1)[0]
        self.assertNotIn('mark = "._"', name)
        self.assertIn("pieces[index]", name)

    def test_verify_wrap_does_not_open_a_line_with_dot_underscore(self):
        """A narrow check command must not print the publisher id as its own token.

        The live package is named neutral_._8xx8rvfyw5nnt. A break on "._"
        puts "._8xx8rvfyw5nnt.msixbundle" on the next line, which is not a
        path a reader can paste. Breaks stay on "_" only.
        """
        main = "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle"
        ready = {
            "tag_name": "muse-app-7.19.0.0",
            "published_at": "2026-12-25T03:05:00Z",
            "assets": [
                {"name": main, "size": 227714195, "browser_download_url": "https://example.test/main"},
            ],
        }
        loaded = self.run_page_fetch(
            [
                {"status": 200, "body": ready},
                {"status": 200, "body": {"workflow_runs": []}},
            ]
        )
        verify = loaded[0]["verify"]
        self.assertIn("'.\\" + main, verify)
        self.assertEqual(verify.count(main), 2)
        built = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        name = built.split("function appendBrokenPackageName", 1)[1].split("function fillWrapped", 1)[0]
        self.assertNotIn('mark = "._"', name)
        self.assertNotIn("tail.slice", name)
        self.assertIn('pieces[index]', name)
        self.assertLess(name.index('pieces[0] + "_" + pieces[1] + "_"'), name.index('createElement("wbr")'))


class DownloadPageThemeLinkTests(unittest.TestCase):
    """A shared theme query has to paint before the system preference, and the 404 link keeps it."""

    def test_theme_query_beats_a_stored_theme_and_the_missing_page_keeps_lang_theme_and_anchor(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        cut = page.rfind("  bindTheme();")
        page = page[:cut] + "  bindTheme();\n  bindLanguage();\n})();\n"
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M350_PAGE, "utf8");
const missingSource = fs.readFileSync(process.env.M350_MISSING, "utf8");
function element(tag) {
  const node = {
    tagName: tag, id: "", children: [], attributes: {}, dataset: {}, style: {}, listeners: {}, parentNode: null, _text: "", className: "", firstChild: null, nextSibling: null,
    set textContent(value) { this._text = String(value); this.children = []; this.firstChild = null; },
    get textContent() { return this.children.length ? this.children.map((child) => child.textContent || "").join("") : (this._text || ""); },
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      this.firstChild = this.children[0];
      this.children.forEach((item, index) => { item.nextSibling = this.children[index + 1] || null; });
      return child;
    },
    setAttribute(name, value) { this.attributes[name] = String(value); if (name === "data-theme") this.dataset.theme = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    hasAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name); },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    click() { if (this.listeners.click) this.listeners.click({ preventDefault() {} }); },
    focus() {}, select() {},
    querySelector() { return null; },
    querySelectorAll() { return []; }
  };
  node.classList = { names: new Set(), add(){}, remove(){}, contains(){ return false; }, toggle(){ return false; } };
  return node;
}
const elements = {};
function make(id, tag) { const node = element(tag || "button"); node.id = id; elements[id] = node; return node; }
["theme-toggle","lang-zh","lang-en","status","release-meta"].forEach((id) => make(id));
const root = element("html");
const storage = { "muse-mirror-theme": "light", "muse-mirror-lang": "zh" };
const locationState = { search: "?lang=en&theme=dark", hash: "#install" };
const document = {
  documentElement: root,
  title: "",
  body: element("body"),
  getElementById(id) { return elements[id] || null; },
  createElement(tag) { return element(tag); },
  querySelector() { return null; },
  querySelectorAll() { return []; }
};
const windowObject = {
  MUSE_MIRROR_CONFIG: { repo: "fixture/mirror" },
  location: locationState,
  navigator: { language: "zh-CN", languages: ["zh-CN"] },
  localStorage: {
    getItem(key) { return Object.prototype.hasOwnProperty.call(storage, key) ? storage[key] : null; },
    setItem(key, value) { storage[key] = String(value); }
  },
  history: {
    replaceState(_s, _t, url) {
      const value = String(url);
      const at = value.indexOf("#");
      locationState.search = at === -1 ? value : value.slice(0, at);
      locationState.hash = at === -1 ? "" : value.slice(at);
    }
  },
  matchMedia() { return { matches: false }; },
  setTimeout() { return 0; },
  addEventListener() {}
};
windowObject.window = windowObject;
const context = vm.createContext({
  window: windowObject,
  document,
  navigator: windowObject.navigator,
  console,
  fetch() { return Promise.reject(new Error("fixture fetch blocked")); }
});
vm.runInContext(pageSource, context, { filename: "app.js" });
const painted = {
  theme: root.getAttribute("data-theme"),
  search: locationState.search,
  hash: locationState.hash,
  storedTheme: storage["muse-mirror-theme"],
  lang: root.getAttribute("lang") || document.documentElement.lang,
  pressed: elements["theme-toggle"].getAttribute("aria-pressed"),
  label: elements["theme-toggle"].textContent
};
elements["theme-toggle"].click();
const flipped = {
  theme: root.getAttribute("data-theme"),
  search: locationState.search,
  hash: locationState.hash,
  storedTheme: storage["muse-mirror-theme"]
};
const backLink = { href: "./", textContent: "" };
const brandLink = { href: "./", attributes: {}, setAttribute(name, value) { this.attributes[name] = String(value); }, getAttribute(name) { return this.attributes[name] || null; } };
const skipLink = { textContent: "跳到主内容", dataset: {}, listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; } };
const missingRoot = { lang: "zh-CN", setAttribute() {} };
const missingWindow = {};
const missingDescription = { attributes: { content: "这个地址不在 Muse Windows 下载页上。回到非官方镜像首页再安装。手机和平板不能装。" }, setAttribute(name, value) { this.attributes[name] = String(value); }, getAttribute(name) { return this.attributes[name] || null; } };
const missingDocument = {
    documentElement: missingRoot,
    title: "",
    getElementById(id) {
      if (id === "back-to-download") return backLink;
      if (id === "brand-home") return brandLink;
      if (id === "missing-skip") return skipLink;
      return null;
    },
    querySelector(selector) { return selector === 'meta[name="description"]' ? missingDescription : null; }
  };
const missing = vm.createContext({
  window: missingWindow,
  document: missingDocument
});
missingWindow.location = { search: "?lang=en&theme=dark&extra=1", hash: "#verify" };
missingWindow.window = missingWindow;
const scriptStart = missingSource.indexOf('<script id="missing-page">');
const scriptEnd = missingSource.indexOf("</script>", scriptStart);
const script = missingSource.slice(scriptStart + '<script id="missing-page">'.length, scriptEnd);
vm.runInContext(script, missing, { filename: "404.html" });
const fragmentTitle = { textContent: "找不到这一页" };
const fragmentLink = { href: "./", textContent: "回到下载页" };
const fragmentBrand = { href: "./", attributes: {}, setAttribute(name, value) { this.attributes[name] = String(value); }, getAttribute(name) { return this.attributes[name] || null; } };
const fragmentSkip = { textContent: "跳到主内容", dataset: {}, addEventListener() {} };
const fragmentRoot = { lang: "zh-CN" };
const fragmentDescription = { attributes: { content: "这个地址不在 Muse Windows 下载页上。回到非官方镜像首页再安装。手机和平板不能装。" }, setAttribute(name, value) { this.attributes[name] = String(value); }, getAttribute(name) { return this.attributes[name] || null; } };
const fragmentWindow = {};
const fragmentDocument = {
  documentElement: fragmentRoot,
  title: "找不到这一页 · Muse App Mirror",
  getElementById(id) {
    if (id === "missing-title") return fragmentTitle;
    if (id === "back-to-download") return fragmentLink;
    if (id === "brand-home") return fragmentBrand;
    if (id === "missing-skip") return fragmentSkip;
    return null;
  },
  querySelector(selector) { return selector === 'meta[name="description"]' ? fragmentDescription : null; }
};
const fragment = vm.createContext({ window: fragmentWindow, document: fragmentDocument });
fragmentWindow.location = { search: "", hash: "#missing-lang-en" };
fragmentWindow.window = fragmentWindow;
vm.runInContext(script, fragment, { filename: "404-fragment.html" });
const skipEvent = { defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
let skipFocused = "";
const skipHistory = [];
missingWindow.history = { replaceState(state, title, url) { skipHistory.push(String(url)); } };
missingDocument.getElementById = function (id) {
  if (id === "content") return { id: "content", getAttribute() { return "-1"; }, setAttribute() {}, focus() { skipFocused = "content"; } };
  if (id === "back-to-download") return backLink;
  if (id === "brand-home") return brandLink;
  if (id === "missing-skip") return skipLink;
  return null;
};
if (skipLink.listeners.click) skipLink.listeners.click(skipEvent);
const droppedLink = { href: "./" };
const droppedWindow = {};
const dropped = vm.createContext({
  window: droppedWindow,
  document: { getElementById(id) { return id === "back-to-download" ? droppedLink : null; } }
});
droppedWindow.location = { search: "?lang=fr&theme=blue", hash: "#not a place" };
droppedWindow.window = droppedWindow;
vm.runInContext(script, dropped, { filename: "404.html" });
const legacyLink = { href: "./" };
const legacyWindow = {};
const legacy = vm.createContext({
  window: legacyWindow,
  document: { getElementById(id) { return id === "back-to-download" ? legacyLink : null; } }
});
legacyWindow.location = { search: "", hash: "#faq-uninstall&lang=en&theme=dark" };
legacyWindow.window = legacyWindow;
vm.runInContext(script, legacy, { filename: "404.html" });
const queryWinsLink = { href: "./" };
const queryWinsWindow = {};
const queryWins = vm.createContext({
  window: queryWinsWindow,
  document: { getElementById(id) { return id === "back-to-download" ? queryWinsLink : null; } }
});
queryWinsWindow.location = { search: "?lang=zh&theme=light", hash: "#manual&lang=en&theme=dark" };
queryWinsWindow.window = queryWinsWindow;
vm.runInContext(script, queryWins, { filename: "404.html" });
const zhOnlyLink = { href: "./", textContent: "" };
const zhOnlyWindow = {};
const zhOnlyRoot = { lang: "zh-CN", setAttribute() {} };
const zhDescription = { attributes: { content: "这个地址不在 Muse Windows 下载页上。回到非官方镜像首页再安装。手机和平板不能装。" }, setAttribute(name, value) { this.attributes[name] = String(value); }, getAttribute(name) { return this.attributes[name] || null; } };
const zhOnly = vm.createContext({
  window: zhOnlyWindow,
  document: {
    getElementById(id) { return id === "back-to-download" ? zhOnlyLink : null; },
    documentElement: zhOnlyRoot,
    title: "",
    querySelector(selector) { return selector === 'meta[name="description"]' ? zhDescription : null; }
  }
});
zhOnlyWindow.location = { search: "?lang=zh&theme=dark", hash: "#install" };
zhOnlyWindow.window = zhOnlyWindow;
vm.runInContext(script, zhOnly, { filename: "404.html" });
process.stdout.write(JSON.stringify({
  painted,
  flipped,
  back: backLink.href,
  brand: brandLink.href,
  skip: skipLink.textContent,
  skipBound: skipLink.dataset.bound || "",
  skipFocus: skipFocused,
  skipHash: skipHistory[0] || "",
  skipPrevented: skipEvent.defaultPrevented,
  brandLabel: brandLink.getAttribute("aria-label"),
  missingLang: missingRoot.lang,
  missingTitle: missingDocument.title,
  missingDescription: missingDescription.getAttribute("content"),
  fragmentLang: fragmentRoot.lang,
  fragmentTitle: fragmentTitle.textContent,
  fragmentPageTitle: fragmentDocument.title,
  fragmentLink: fragmentLink.textContent,
  fragmentHref: fragmentLink.href,
  fragmentBrand: fragmentBrand.getAttribute("aria-label"),
  fragmentSkip: fragmentSkip.textContent,
  fragmentDescription: fragmentDescription.getAttribute("content"),
  dropped: droppedLink.href,
  legacy: legacyLink.href,
  queryWins: queryWinsLink.href,
  zhOnly: zhOnlyLink.href,
  zhTitle: zhOnlyRoot.lang,
  zhDescription: zhDescription.getAttribute("content")
}));
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M350_PAGE"] = str(page_path)
            env["M350_MISSING"] = str(ROOT / "web" / "404.html")
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        seen = json.loads(completed.stdout)
        self.assertEqual(seen["painted"]["theme"], "dark")
        self.assertEqual(seen["painted"]["storedTheme"], "dark")
        self.assertEqual(seen["painted"]["pressed"], "true")
        self.assertEqual(seen["painted"]["label"], "Light")
        self.assertIn("lang=en", seen["painted"]["search"])
        self.assertIn("theme=dark", seen["painted"]["search"])
        self.assertEqual(seen["painted"]["hash"], "#install")
        self.assertEqual(seen["flipped"]["theme"], "light")
        self.assertIn("theme=light", seen["flipped"]["search"])
        self.assertNotIn("theme=dark", seen["flipped"]["search"])
        self.assertIn("lang=en", seen["flipped"]["search"])
        self.assertEqual(seen["flipped"]["hash"], "#install")
        self.assertEqual(seen["flipped"]["storedTheme"], "light")
        self.assertEqual(seen["back"], "./?lang=en&theme=dark#verify")
        self.assertEqual(seen["brand"], "./?lang=en&theme=dark#verify")
        self.assertEqual(seen["skip"], "Skip to content")
        self.assertEqual(seen["skipBound"], "1")
        self.assertEqual(seen["skipFocus"], "content")
        self.assertEqual(seen["skipHash"], "#content")
        self.assertTrue(seen["skipPrevented"])
        self.assertEqual(seen["brandLabel"], "Back to the download page")
        self.assertEqual(seen["missingLang"], "en")
        self.assertEqual(seen["missingTitle"], "Page not found · Muse App Mirror")
        self.assertEqual(seen["missingDescription"], "This address is not on the Muse Windows download page. Go back to the unofficial mirror to install. A phone or tablet cannot.")
        self.assertEqual(seen["fragmentLang"], "en")
        self.assertEqual(seen["fragmentTitle"], "Page not found")
        self.assertEqual(seen["fragmentPageTitle"], "Page not found · Muse App Mirror")
        self.assertEqual(seen["fragmentLink"], "Back to the download page")
        self.assertEqual(seen["fragmentHref"], "./#missing-lang-en")
        self.assertEqual(seen["fragmentBrand"], "Back to the download page")
        self.assertEqual(seen["fragmentSkip"], "Skip to content")
        self.assertEqual(seen["fragmentDescription"], "This address is not on the Muse Windows download page. Go back to the unofficial mirror to install. A phone or tablet cannot.")
        self.assertNotIn("非官方镜像", seen["missingDescription"])
        self.assertEqual(seen["zhDescription"], "这个地址不在 Muse Windows 下载页上。回到非官方镜像首页再安装。手机和平板不能装。")
        self.assertEqual(seen["dropped"], "./")
        self.assertEqual(seen["legacy"], "./?lang=en&theme=dark#faq-uninstall")
        self.assertEqual(seen["queryWins"], "./?theme=light#manual")
        self.assertEqual(seen["zhOnly"], "./?theme=dark#install")
        self.assertEqual(seen["zhTitle"], "zh-CN")
        missing_page = (ROOT / "web" / "404.html").read_text(encoding="utf-8")
        self.assertLess(len(missing_page), 8000)
        self.assertIn('id="missing-copy-zh"', missing_page)
        self.assertIn('id="missing-copy-en"', missing_page)
        self.assertIn("Windows 电脑才能装", missing_page)
        self.assertIn("Only a Windows PC can install it.", missing_page)
        self.assertIn("不是微软商店入口", missing_page)
        self.assertIn("not the Microsoft Store entry", missing_page)
        self.assertNotIn("官方下载", missing_page)
        self.assertEqual(missing_page.count("This address is not on the Muse Windows download page."), 1)
        self.assertIn('id="missing-skip"', missing_page)
        self.assertIn('<main id="content" class="container missing-main" tabindex="-1">', missing_page)
        self.assertIn('aria-label="回到下载页"', missing_page)
        self.assertIn("Skip to content", missing_page)
        self.assertIn("跳到主内容", missing_page)
        self.assertIn('skip.textContent = english ? "Skip to content" : "跳到主内容"', missing_page)
        self.assertIn('html[data-theme="dark"], html:has(#missing-theme-dark:target)', missing_page)
        self.assertIn('html[data-theme="light"], html:has(#missing-theme-light:target)', missing_page)
        self.assertIn('document.documentElement.lang = lang[1] === "en" ? "en" : "zh-CN"', missing_page)
        self.assertLess(missing_page.index('document.documentElement.lang = lang[1] === "en" ? "en" : "zh-CN"'), missing_page.index('<body>'))
        self.assertIn('missing-lang-en', missing_page.split("<body>", 1)[0])
        self.assertIn("root.setAttribute(\"data-theme\", theme[1])", missing_page)


class DownloadPageLanguageSwitchTests(unittest.TestCase):
    """Switching language keeps the anchor and rewrites copy feedback and the share query."""

    def test_language_switch_keeps_the_anchor_and_translates_copy_feedback(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        cut = page.rfind("  bindTheme();")
        page = page[:cut] + "  bindTheme();\n  bindHashCopy();\n  bindLanguage();\n  load();\n  window.__renderRelease = renderRelease;\n})();\n"
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M282_PAGE, "utf8");
function element(tag) {
  const node = {
    tagName: tag, id: "", children: [], attributes: {}, dataset: {}, style: {}, listeners: {}, parentNode: null, _text: "",
    set textContent(value) { this._text = String(value); this.children = []; },
    get textContent() { return this.children.length ? this.children.map((child) => child.textContent || "").join("") : (this._text || ""); },
    appendChild(child) { child.parentNode = this; this.children.push(child); this.firstChild = this.children[0]; return child; },
    removeChild(child) { this.children = this.children.filter((item) => item !== child); this.firstChild = this.children[0] || null; return child; },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    click() { if (this.listeners.click) this.listeners.click({ preventDefault() {} }); },
    focus() {}, select() {},
    querySelector(selector) { return selector === "summary" ? (this.children[0] || null) : null; },
    querySelectorAll() { return []; }
  };
  node.classList = { names: new Set(), add(...v){v.forEach((x)=>this.names.add(x));}, remove(...v){v.forEach((x)=>this.names.delete(x));}, contains(x){return this.names.has(x);}, toggle(x,on){const next=on===undefined?!this.names.has(x):!!on; if(next)this.names.add(x); else this.names.delete(x); return next;} };
  if (tag === "details") {
    Object.defineProperty(node, "open", { get(){return node.getAttribute("open")!==null;}, set(v){ if(v) node.setAttribute("open",""); else node.removeAttribute("open"); } });
  }
  return node;
}
const elements = {};
function make(id, tag) { const node = element(tag || "button"); node.id = id; elements[id] = node; return node; }
["status","release-meta","main-download","main-download-label","main-download-meta","dependencies","verification-links","release-page-link","hash-value","hash-label","copy-hash","copy-command","copy-status","copy-name-status","install-command","lang-zh","lang-en","lang-status","nav-faq","hero-title","guide-errors","verify-command","verify-note","faq-3-a","nav-store","meta-description","og-locale","og-locale-alternate","og-url","canonical","og-title","og-description","twitter-title","twitter-description","twitter-url","og-image-alt","twitter-image-alt","structured","hreflang-zh","hreflang-en","hreflang-x"].forEach((id)=>make(id));
elements["og-locale"].setAttribute("content", "zh_CN");
elements["og-locale-alternate"].setAttribute("content", "en_US");
elements["og-url"].setAttribute("content", "https://happiness-j.github.io/muse-app-mirror/");
elements["twitter-url"].setAttribute("content", "https://happiness-j.github.io/muse-app-mirror/");
elements["canonical"].setAttribute("href", "https://happiness-j.github.io/muse-app-mirror/");
elements["structured"].textContent = JSON.stringify({"@context":"https://schema.org","@type":"SoftwareApplication","url":"https://happiness-j.github.io/muse-app-mirror/"});
elements["hreflang-zh"].setAttribute("hreflang", "zh-CN");
elements["hreflang-en"].setAttribute("hreflang", "en");
elements["hreflang-x"].setAttribute("hreflang", "x-default");
elements["hreflang-zh"].setAttribute("href", "https://happiness-j.github.io/muse-app-mirror/");
elements["hreflang-en"].setAttribute("href", "https://happiness-j.github.io/muse-app-mirror/?lang=en");
elements["hreflang-x"].setAttribute("href", "https://happiness-j.github.io/muse-app-mirror/");
elements["verify-command"].textContent = "(Get-FileHash -Algorithm SHA256 -LiteralPath '.\\Facebook.Muse_6.36.100.0_neutral.msixbundle').Hash.ToLowerInvariant()";
["feature-row","feature-cards","install-info","notice"].forEach((id)=>make(id, "section"));
elements["copy-command"].setAttribute("aria-describedby","copy-status");
elements["copy-hash"].setAttribute("aria-describedby","copy-name-status");
elements["nav-faq"].setAttribute("href","#faq-uninstall");
elements["nav-store"].setAttribute("href","https://apps.microsoft.com/detail/9PPFK9B2FP5M");
elements["nav-store"].focus = function(){ document.activeElement = elements["nav-store"]; };
elements["guide-errors"].querySelectorAll = function(selector){
  if (selector !== "details") return [];
  return this.children.filter((child)=>child.tagName==="details");
};
elements["guide-errors"].querySelector = function(){ return null; };
const storage = {};
const locationState = { hostname:"example.test", pathname:"/", search:"?utm=share", hash:"#faq-uninstall" };
const document = {
  getElementById(id){ return elements[id] || null; },
  createElement(tag){ return element(tag || "div"); },
  createDocumentFragment(){ return element("fragment"); },
  createTextNode(text){ return { textContent:String(text), children:[] }; },
  documentElement: { lang:"zh-CN", setAttribute(name,value){ if(name==="lang") this.lang=String(value); }, getAttribute(name){ return name==="lang"?this.lang:null; }, hasAttribute(){ return false; } },
  title: "",
  body: element("body"),
  querySelector(selector){
    if (selector === '[aria-describedby="copy-status"]') return elements["copy-command"];
    if (selector === '[aria-describedby="copy-name-status"]') return elements["copy-hash"];
    if (selector === ".lang-switch") return { setAttribute(){} };
    if (selector === ".feature-row") return elements["feature-row"];
    if (selector === ".grid.four") return elements["feature-cards"];
    if (selector === ".grid.two") return elements["install-info"];
    if (selector === ".notice") return elements["notice"];
    if (selector === 'meta[name="description"]') return elements["meta-description"];
    if (selector === 'meta[property="og:locale"]') return elements["og-locale"];
    if (selector === 'meta[property="og:locale:alternate"]') return elements["og-locale-alternate"];
    if (selector === 'meta[property="og:url"]') return elements["og-url"];
    if (selector === 'meta[name="twitter:url"]') return elements["twitter-url"];
    if (selector === 'link[rel="canonical"]') return elements["canonical"];
    if (selector === 'script[type="application/ld+json"]') return [elements["structured"]];
    if (selector === 'meta[property="og:title"]') return elements["og-title"];
    if (selector === 'meta[property="og:description"]') return elements["og-description"];
    if (selector === 'meta[name="twitter:title"]') return elements["twitter-title"];
    if (selector === 'meta[name="twitter:description"]') return elements["twitter-description"];
    if (selector === 'meta[property="og:image:alt"]') return elements["og-image-alt"];
    if (selector === 'meta[name="twitter:image:alt"]') return elements["twitter-image-alt"];
    return { setAttribute(){}, getAttribute(){ return ""; } };
  },
  querySelectorAll(selector){
    if (selector === 'link[rel="alternate"][hreflang]') return [elements["hreflang-zh"], elements["hreflang-en"], elements["hreflang-x"]];
    if (selector === 'script[type="application/ld+json"]') return [elements["structured"]];
    return [];
  },
  execCommand(){ return false; },
  activeElement: null
};
document.body.removeChild = function(child){ this.children = this.children.filter((item)=>item!==child); return child; };
const windowObject = {
  MUSE_MIRROR_CONFIG: { repo:"fixture/mirror" },
  location: locationState,
  navigator: { language:"zh-CN", languages:["zh-CN"], clipboard:{ writeText(){ return Promise.reject(new Error("blocked")); } } },
  localStorage: { getItem(key){ return Object.prototype.hasOwnProperty.call(storage,key)?storage[key]:null; }, setItem(key,value){ storage[key]=String(value); } },
  history: { replaceState(_s,_t,url){ const value=String(url); const at=value.indexOf("#"); locationState.search=at===-1?value:value.slice(0,at); locationState.hash=at===-1?"":value.slice(at); } },
  matchMedia(){ return { matches:false }; },
  setTimeout(){ return 0; },
  addEventListener(){}
};
windowObject.window = windowObject;
const context = vm.createContext({ window: windowObject, document, navigator: windowObject.navigator, console, fetch(){ return Promise.reject(new Error("fixture fetch blocked")); } });
vm.runInContext(pageSource, context, { filename:"app.js" });
const guide = elements["guide-errors"];
const rows = guide.children.filter((child)=>child.tagName==="details");
if (rows[1]) rows[1].open = true;
elements["copy-command"].click();
setImmediate(() => {
  const failed = elements["copy-command"].textContent;
  const live = elements["copy-status"].textContent;
  document.activeElement = elements["nav-store"];
  elements["lang-en"].click();
  const englishRegions = {
    features: elements["feature-row"].getAttribute("aria-label"),
    cards: elements["feature-cards"].getAttribute("aria-label"),
    info: elements["install-info"].getAttribute("aria-label"),
    notice: elements["notice"].getAttribute("aria-label")
  };
  const english = { lang: document.documentElement.lang, title: document.title, locale: elements["og-locale"].getAttribute("content"), localeAlternate: elements["og-locale-alternate"].getAttribute("content"), ogUrl: elements["og-url"].getAttribute("content"), twitterUrl: elements["twitter-url"].getAttribute("content"), canonical: elements["canonical"].getAttribute("href"), structuredUrl: JSON.parse(elements["structured"].textContent).url, hreflangZh: elements["hreflang-zh"].getAttribute("href"), hreflangEn: elements["hreflang-en"].getAttribute("href"), hreflangX: elements["hreflang-x"].getAttribute("href"), description: elements["meta-description"].getAttribute("content"), ogTitle: elements["og-title"].getAttribute("content"), ogDescription: elements["og-description"].getAttribute("content"), twitterTitle: elements["twitter-title"].getAttribute("content"), twitterDescription: elements["twitter-description"].getAttribute("content"), imageAlt: elements["og-image-alt"].getAttribute("content"), twitterImageAlt: elements["twitter-image-alt"].getAttribute("content"), search: locationState.search, hash: locationState.hash, copy: elements["copy-command"].textContent, live: elements["copy-status"].textContent, nav: elements["nav-faq"].getAttribute("href"), verify: elements["verify-command"].textContent, note: elements["verify-note"].textContent, faqStore: elements["faq-3-a"].textContent, storeHref: elements["nav-store"].getAttribute("href"), storeFocused: document.activeElement && document.activeElement.id, zhCurrent: elements["lang-zh"].getAttribute("aria-current"), enCurrent: elements["lang-en"].getAttribute("aria-current"), zhLabel: elements["lang-zh"].getAttribute("aria-label"), enLabel: elements["lang-en"].getAttribute("aria-label"), open: rows.map((row,index)=>({index, open: guide.children.filter((child)=>child.tagName==="details")[index] ? guide.children.filter((child)=>child.tagName==="details")[index].open : null})), langLive: elements["lang-status"].textContent };
  const fresh = guide.children.filter((child)=>child.tagName==="details");
  english.open = fresh.filter((row)=>row.open).map((row)=>row.children[0] ? row.children[0].textContent : "");
  windowObject.__renderRelease("Happiness-J/muse-app-mirror", { tag_name: "muse-app-7.19.0.0", assets: [{ name: "Facebook.Muse_7.19.0.0.msixbundle", size: 8, browser_download_url: "https://github.com/Happiness-J/muse-app-mirror/releases/download/muse-app-7.19.0.0/Facebook.Muse_7.19.0.0.msixbundle" }] });
  english.afterReleaseUrl = JSON.parse(elements["structured"].textContent).url;
  english.afterReleaseVersion = JSON.parse(elements["structured"].textContent).softwareVersion;
  document.activeElement = elements["nav-store"];
  elements["lang-zh"].click();
  const chineseRegions = {
    features: elements["feature-row"].getAttribute("aria-label"),
    cards: elements["feature-cards"].getAttribute("aria-label"),
    info: elements["install-info"].getAttribute("aria-label"),
    notice: elements["notice"].getAttribute("aria-label")
  };
  const chinese = { lang: document.documentElement.lang, title: document.title, locale: elements["og-locale"].getAttribute("content"), localeAlternate: elements["og-locale-alternate"].getAttribute("content"), ogUrl: elements["og-url"].getAttribute("content"), twitterUrl: elements["twitter-url"].getAttribute("content"), canonical: elements["canonical"].getAttribute("href"), structuredUrl: JSON.parse(elements["structured"].textContent).url, hreflangZh: elements["hreflang-zh"].getAttribute("href"), hreflangEn: elements["hreflang-en"].getAttribute("href"), hreflangX: elements["hreflang-x"].getAttribute("href"), description: elements["meta-description"].getAttribute("content"), imageAlt: elements["og-image-alt"].getAttribute("content"), twitterImageAlt: elements["twitter-image-alt"].getAttribute("content"), search: locationState.search, hash: locationState.hash, copy: elements["copy-command"].textContent, live: elements["copy-status"].textContent, verify: elements["verify-command"].textContent, faqStore: elements["faq-3-a"].textContent, storeHref: elements["nav-store"].getAttribute("href"), storeFocused: document.activeElement && document.activeElement.id, zhCurrent: elements["lang-zh"].getAttribute("aria-current"), enCurrent: elements["lang-en"].getAttribute("aria-current"), zhLabel: elements["lang-zh"].getAttribute("aria-label"), enLabel: elements["lang-en"].getAttribute("aria-label"), langLive: elements["lang-status"].textContent };
  process.stdout.write(JSON.stringify({ failed, live, english, chinese, regions: { en: englishRegions, zh: chineseRegions }, stored: storage["muse-mirror-lang"] || "", rowCount: rows.length }));
});
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M282_PAGE"] = str(page_path)
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        seen = json.loads(completed.stdout)
        self.assertLessEqual(seen["rowCount"], 4)
        self.assertEqual(seen["failed"], "复制")
        self.assertEqual(seen["live"], "没复制上。用鼠标选中上面这一整行，再复制。")
        self.assertEqual(seen["english"]["lang"], "en")
        self.assertEqual(seen["english"]["title"], "Muse download: Windows install (unofficial mirror, not the Microsoft Store entry)")
        self.assertEqual(seen["english"]["locale"], "en_US")
        self.assertEqual(seen["english"]["localeAlternate"], "zh_CN")
        self.assertEqual(seen["english"]["ogUrl"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["english"]["twitterUrl"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["english"]["canonical"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["english"]["structuredUrl"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["english"]["structuredUrl"], seen["english"]["canonical"])
        self.assertEqual(seen["english"]["structuredUrl"], seen["english"]["ogUrl"])
        self.assertEqual(seen["english"]["afterReleaseUrl"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["english"]["afterReleaseVersion"], "7.19.0.0")
        self.assertEqual(seen["english"]["hreflangZh"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(seen["english"]["hreflangEn"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["english"]["hreflangX"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertNotEqual(seen["english"]["hreflangZh"], seen["english"]["canonical"])
        self.assertIn("Muse for Windows download and install", seen["english"]["description"])
        self.assertIn("Not affiliated with Meta or Microsoft", seen["english"]["description"])
        self.assertEqual(seen["english"]["ogTitle"], "Muse for Windows PCs, direct download (a phone cannot install it)")
        self.assertIn("One Windows PowerShell command installs the official package.", seen["english"]["ogDescription"])
        self.assertLess(seen["english"]["ogDescription"].index("Windows PowerShell"), 80)
        self.assertEqual(seen["english"]["twitterTitle"], seen["english"]["ogTitle"])
        self.assertEqual(seen["english"]["twitterDescription"], seen["english"]["ogDescription"])
        self.assertEqual(seen["english"]["imageAlt"], "Muse App Mirror, an unofficial mirror. One Windows PowerShell command installs the official package. Not affiliated with Meta or Microsoft.")
        self.assertNotIn("非官方镜像", seen["english"]["imageAlt"])
        self.assertEqual(seen["english"]["twitterImageAlt"], seen["english"]["imageAlt"])
        self.assertEqual(seen["chinese"]["imageAlt"], "Muse App Mirror, an unofficial mirror. One Windows PowerShell command installs the official package. Not affiliated with Meta or Microsoft. 非官方镜像。一条 Windows PowerShell 命令。")
        self.assertEqual(seen["chinese"]["twitterImageAlt"], seen["chinese"]["imageAlt"])
        self.assertEqual(seen["chinese"]["locale"], "zh_CN")
        self.assertEqual(seen["chinese"]["localeAlternate"], "en_US")
        self.assertEqual(seen["chinese"]["ogUrl"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(seen["chinese"]["twitterUrl"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(seen["chinese"]["canonical"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(seen["chinese"]["structuredUrl"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(seen["chinese"]["structuredUrl"], seen["chinese"]["canonical"])
        self.assertEqual(seen["chinese"]["hreflangZh"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertEqual(seen["chinese"]["hreflangEn"], "https://happiness-j.github.io/muse-app-mirror/?lang=en")
        self.assertEqual(seen["chinese"]["hreflangX"], "https://happiness-j.github.io/muse-app-mirror/")
        self.assertIn("Muse Windows 下载与安装页", seen["chinese"]["description"])
        self.assertEqual(seen["english"]["faqStore"], "No. This is an unofficial mirror, not the Microsoft Store entry. Use the Microsoft Store when it works.")
        self.assertEqual(seen["english"]["storeHref"], "https://apps.microsoft.com/detail/9PPFK9B2FP5M")
        self.assertEqual(seen["chinese"]["faqStore"], "不是。这是非官方镜像，不是微软商店入口。商店能用时请用 Microsoft Store。")
        self.assertEqual(seen["chinese"]["storeHref"], "https://apps.microsoft.com/detail/9PPFK9B2FP5M")
        self.assertEqual(seen["english"]["storeFocused"], "nav-store")
        self.assertEqual(seen["chinese"]["storeFocused"], "nav-store")
        self.assertEqual(seen["chinese"]["title"], "Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）")
        self.assertEqual(seen["english"]["search"], "?utm=share&lang=en")
        self.assertEqual(seen["english"]["hash"], "#faq-uninstall")
        self.assertEqual(seen["english"]["copy"], "Copy")
        self.assertEqual(seen["english"]["live"], "Not copied. Select the whole line above and copy it.")
        self.assertEqual(seen["english"]["nav"], "#faq-uninstall")
        saved_name = "Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle"
        self.assertIn(saved_name, seen["english"]["verify"])
        self.assertIn("| Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate", seen["english"]["verify"])
        self.assertIn("The second line uses Format-List", seen["english"]["note"])
        self.assertIn("Status still Valid", seen["english"]["note"])
        self.assertNotIn("<package file name>", seen["english"]["verify"])
        self.assertNotIn("6.36.100.0", seen["english"]["verify"])
        self.assertIn("Valid", seen["english"]["note"])
        self.assertIn(saved_name, seen["chinese"]["verify"])
        self.assertNotIn("<主包文件名>", seen["chinese"]["verify"])
        self.assertNotIn("6.36.100.0", seen["chinese"]["verify"])
        self.assertEqual(seen["english"]["open"], [])
        self.assertEqual(seen["chinese"]["lang"], "zh-CN")
        self.assertEqual(seen["chinese"]["search"], "?utm=share&lang=zh")
        self.assertEqual(seen["chinese"]["hash"], "#faq-uninstall")
        self.assertEqual(seen["chinese"]["copy"], "复制")
        self.assertEqual(seen["chinese"]["live"], "没复制上。用鼠标选中上面这一整行，再复制。")
        self.assertEqual(seen["stored"], "zh")
        self.assertEqual(seen["regions"]["en"]["notice"], "Disclaimer")
        self.assertEqual(seen["regions"]["zh"]["notice"], "免责声明")
        self.assertIsNone(seen["english"]["zhCurrent"])
        self.assertEqual(seen["english"]["enCurrent"], "true")
        self.assertEqual(seen["english"]["zhLabel"], "中文")
        self.assertEqual(seen["english"]["enLabel"], "English, current language")
        self.assertEqual(seen["chinese"]["zhCurrent"], "true")
        self.assertIsNone(seen["chinese"]["enCurrent"])
        self.assertEqual(seen["chinese"]["zhLabel"], "中文，当前语言")
        self.assertEqual(seen["chinese"]["enLabel"], "English")
        self.assertEqual(seen["english"]["langLive"], "Language changed to English")
        self.assertEqual(seen["chinese"]["langLive"], "语言已切换为中文")
        lang_status = (ROOT / "web" / "index.html").read_text(encoding="utf-8").split('id="lang-status"', 1)[1].split(">", 1)[0]
        self.assertIn('role="status"', lang_status)
        self.assertIn('aria-live="polite"', lang_status)


    def test_rejected_clipboard_copies_one_line_without_a_break(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        cut = page.rfind("  bindTheme();")
        page = page[:cut] + "  bindTheme();\n  bindHashCopy();\n  bindLanguage();\n  load();\n})();\n"
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M478_PAGE, "utf8");
function element(tag) {
  const node = {
    tagName: tag, id: "", children: [], attributes: {}, dataset: {}, style: {}, listeners: {}, _text: "",
    set textContent(value) { this._text = String(value); this.children = []; },
    get textContent() { return this.children.length ? this.children.map((child) => child.textContent || "").join("") : (this._text || ""); },
    appendChild(child) { this.children.push(child); return child; },
    removeChild(child) { this.children = this.children.filter((item) => item !== child); return child; },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    click() { if (this.listeners.click) this.listeners.click(); },
    focus() {}, select() {}
  };
  node.classList = { names: new Set(), add(...v){v.forEach((x)=>this.names.add(x));}, remove(...v){v.forEach((x)=>this.names.delete(x));}, contains(x){return this.names.has(x);}, toggle(x,on){const next=on===undefined?!this.names.has(x):!!on; if(next)this.names.add(x); else this.names.delete(x);} };
  return node;
}
const elements = {};
function make(id) { const node = element("span"); node.id = id; elements[id] = node; return node; }
["copy-command","copy-status","copy-hash","copy-name-status","install-command","hash-value","lang-zh","lang-en","status","release-meta","main-download","main-download-label","main-download-meta","theme-toggle"].forEach(make);
elements["copy-command"].setAttribute("aria-describedby", "copy-status");
elements["copy-hash"].setAttribute("aria-describedby", "copy-name-status");
const copied = [];
const document = {
  getElementById(id) { return elements[id] || null; },
  createElement() { return element("textarea"); },
  createTextNode(text) { return { textContent: String(text) }; },
  createDocumentFragment() { return element("fragment"); },
  body: element("body"),
  activeElement: null,
  documentElement: { lang: "zh-CN", getAttribute() { return null; }, hasAttribute() { return false; }, setAttribute() {}, style: { setProperty() {} } },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  title: "",
  execCommand() { return false; }
};
const windowObject = {
  MUSE_MIRROR_CONFIG: { repo: "fixture/mirror" },
  location: { hostname: "example.test", pathname: "/", search: "", hash: "" },
  history: { replaceState() {} },
  localStorage: { getItem() { return ""; }, setItem() {} },
  navigator: { language: "zh-CN", clipboard: { writeText(value) { copied.push(value); return Promise.reject(new Error("denied")); } } },
  matchMedia() { return { matches: false, addEventListener() {} }; },
  setTimeout(fn) { if (fn) fn(); return 0; },
  addEventListener() {},
  fetch() { return new Promise(function () {}); }
};
windowObject.window = windowObject;
vm.runInContext(pageSource, vm.createContext({ window: windowObject, document: document, navigator: windowObject.navigator, console: console, fetch: windowObject.fetch }), { filename: "app.js" });
elements["install-command"].appendChild({ textContent: "alpha\nbeta" });
elements["copy-command"].click();
Promise.resolve().then(function () { return Promise.resolve(); }).then(function () {
  process.stdout.write(JSON.stringify({
    copied: copied,
    live: elements["copy-status"].textContent
  }));
});
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M478_PAGE"] = str(page_path)
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        seen = json.loads(completed.stdout)
        self.assertEqual(len(seen["copied"]), 1)
        self.assertTrue(seen["copied"][0].endswith("alpha beta"))
        self.assertNotIn("\n", seen["copied"][0])
        self.assertNotIn("\\n", seen["copied"][0])
        self.assertEqual(seen["live"], "没复制上。用鼠标选中上面这一整行，再复制。")
        self.assertNotIn("删掉中间的换行", seen["live"])


class DownloadPageFaqLinkLanguageTests(unittest.TestCase):
    """The screen-reader FAQ link follows the language both ways."""

    def test_nav_faq_returns_to_chinese_after_english(self):
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        apply = script.split("function applyLanguage()", 1)[1].split("function appendVerifyLine", 1)[0]
        self.assertIn('textOf("nav-faq", lang === "en" ? strings.faqTitle : copy.zh.faqTitle)', apply)
        self.assertNotIn('textOf("nav-faq", "FAQ")', apply)
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M689_PAGE, "utf8");
function element(tag) {
  return {
    tagName: tag, id: "", children: [], attributes: {}, dataset: {}, style: {}, listeners: {}, parentNode: null, _text: "", hidden: false,
    set textContent(value) { this._text = String(value); this.children = []; },
    get textContent() { return this.children.length ? this.children.map((child) => child.textContent || "").join("") : (this._text || ""); },
    appendChild(child) { child.parentNode = this; this.children.push(child); return child; },
    removeChild(child) { this.children = this.children.filter((item) => item !== child); return child; },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    hasAttribute() { return false; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    click() { if (this.listeners.click) this.listeners.click({ preventDefault() {} }); },
    focus() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    classList: { add() {}, remove() {}, contains() { return false; }, toggle() {} }
  };
}
const elements = {};
function make(id, tag) { const node = element(tag || "span"); node.id = id; elements[id] = node; return node; }
["nav-faq","lang-zh","lang-en","status","release-meta","theme-toggle","main-download","main-download-label","main-download-meta","copy-command","copy-hash"].forEach((id) => make(id, id.indexOf("lang-") === 0 || id === "theme-toggle" || id.indexOf("copy-") === 0 ? "button" : "span"));
elements["nav-faq"].textContent = "常见问题";
const storage = {};
const document = {
  getElementById(id) { return elements[id] || null; },
  createElement(tag) { return element(tag || "span"); },
  createTextNode(text) { return { textContent: String(text) }; },
  createDocumentFragment() { return element("fragment"); },
  body: element("body"),
  activeElement: null,
  documentElement: { lang: "zh-CN", style: { setProperty() {} }, setAttribute() {}, getAttribute() { return null; }, hasAttribute() { return false; }, removeAttribute() {} },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  title: ""
};
const windowObject = {
  MUSE_MIRROR_CONFIG: { repo: "fixture/mirror" },
  location: { hostname: "example.test", pathname: "/", search: "", hash: "" },
  history: { replaceState(_state, _title, url) { if (typeof url === "string") { const query = url.indexOf("?"); windowObject.location.search = query >= 0 ? url.slice(query).split("#")[0] : ""; } } },
  localStorage: { getItem(key) { return Object.prototype.hasOwnProperty.call(storage, key) ? storage[key] : null; }, setItem(key, value) { storage[key] = String(value); } },
  navigator: { language: "zh-CN" },
  matchMedia() { return { matches: false, addEventListener() {}, addListener() {} }; },
  setTimeout() { return 0; },
  addEventListener() {},
  fetch() { return new Promise(function () {}); }
};
windowObject.window = windowObject;
vm.runInContext(pageSource, vm.createContext({ window: windowObject, document: document, navigator: windowObject.navigator, console: console, fetch: windowObject.fetch }), { filename: "app.js" });
elements["lang-en"].click();
const english = elements["nav-faq"].textContent;
elements["lang-zh"].click();
process.stdout.write(JSON.stringify({ english: english, chinese: elements["nav-faq"].textContent, lang: document.documentElement.lang }));
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(script, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M689_PAGE"] = str(page_path)
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        seen = json.loads(completed.stdout)
        self.assertEqual(seen["english"], "FAQ")
        self.assertEqual(seen["chinese"], "常见问题")
        self.assertEqual(seen["lang"], "zh-CN")


class DownloadPageSystemThemeLabelTests(unittest.TestCase):
    """A system theme change updates the toggle before the visitor picks one."""

    def test_unpinned_theme_follows_a_system_change(self):
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        bind = script.split("  function bindTheme()", 1)[1].split("  function bindHashCopy()", 1)[0]
        self.assertIn('media.addEventListener("change", follow)', bind)
        self.assertIn("media.addListener(follow)", bind)
        self.assertIn('if (!root.hasAttribute("data-theme")) syncLabel();', bind)
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = script
        cut = page.rfind("  bindTheme();")
        page = page[:cut] + "  bindTheme();\n})();\n"
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M720_PAGE, "utf8");
function element(tag) {
  const node = {
    tagName: tag, id: "", children: [], attributes: {}, dataset: {}, listeners: {}, _text: "",
    set textContent(value) { this._text = String(value); },
    get textContent() { return this._text || ""; },
    setAttribute(name, value) { this.attributes[name] = String(value); if (name === "data-theme") this.dataset.theme = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    hasAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name); },
    removeAttribute(name) { delete this.attributes[name]; if (name === "data-theme") delete this.dataset.theme; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    click() { if (this.listeners.click) this.listeners.click(); }
  };
  return node;
}
const button = element("button");
button.id = "theme-toggle";
const root = element("html");
const storage = {};
let dark = false;
const media = {
  get matches() { return dark; },
  addEventListener(type, handler) { this.change = handler; },
  addListener(handler) { this.legacy = handler; }
};
const locationState = { search: "", hash: "" };
const document = {
  documentElement: root,
  title: "",
  getElementById(id) { return id === "theme-toggle" ? button : null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement() { return element("span"); }
};
const windowObject = {
  location: locationState,
  navigator: { language: "zh-CN" },
  localStorage: {
    getItem(key) { return Object.prototype.hasOwnProperty.call(storage, key) ? storage[key] : null; },
    setItem(key, value) { storage[key] = String(value); }
  },
  history: { replaceState(_s, _t, url) { locationState.search = String(url).split("#")[0]; } },
  matchMedia() { return media; },
  setTimeout() { return 0; },
  addEventListener() {}
};
windowObject.window = windowObject;
vm.runInContext(pageSource, vm.createContext({ window: windowObject, document, navigator: windowObject.navigator, console }), { filename: "app.js" });
const before = { text: button.textContent, pressed: button.getAttribute("aria-pressed"), label: button.getAttribute("aria-label") };
dark = true;
media.change();
const followed = { text: button.textContent, pressed: button.getAttribute("aria-pressed"), label: button.getAttribute("aria-label"), theme: root.getAttribute("data-theme") };
button.click();
const pinned = { text: button.textContent, pressed: button.getAttribute("aria-pressed"), theme: root.getAttribute("data-theme"), search: locationState.search };
dark = false;
if (media.change) media.change();
const stayed = { text: button.textContent, theme: root.getAttribute("data-theme"), search: locationState.search };
process.stdout.write(JSON.stringify({ before, followed, pinned, stayed, legacy: typeof media.legacy }));
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M720_PAGE"] = str(page_path)
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        seen = json.loads(completed.stdout)
        self.assertEqual(seen["before"], {"text": "深色", "pressed": "false", "label": "切换为深色"})
        self.assertEqual(seen["followed"], {"text": "浅色", "pressed": "true", "label": "切换为浅色", "theme": None})
        self.assertEqual(seen["pinned"]["theme"], "light")
        self.assertIn("theme=light", seen["pinned"]["search"])
        self.assertEqual(seen["pinned"]["text"], "深色")
        self.assertEqual(seen["stayed"]["theme"], "light")
        self.assertEqual(seen["stayed"]["text"], "深色")
        self.assertEqual(seen["legacy"], "function")


class DownloadPageUnscriptedSystemThemeTests(unittest.TestCase):
    """Before script, a dark system theme shows the light-theme action."""

    def test_dark_system_shows_the_light_action_before_script(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        button = page.split('id="theme-toggle"', 1)[1].split("</button>", 1)[0]
        self.assertIn("theme-word-light", button)
        self.assertIn(">深色</span>", button)
        self.assertIn("theme-word-dark", button)
        self.assertIn(">浅色</span>", button)
        self.assertIn("theme-name-light", button)
        self.assertIn("切换为深色", button)
        self.assertIn("theme-name-dark", button)
        self.assertIn("切换为浅色", button)
        self.assertNotIn('aria-label="切换为深色"', page.split('id="theme-toggle"', 1)[0] + page.split('id="theme-toggle"', 1)[1].split(">", 1)[0])
        rule = css.split("html:not([data-theme]) :is(.theme-word-dark, .theme-name-dark)", 1)[1].split(":root[data-theme]", 1)[0]
        self.assertIn("prefers-color-scheme: dark", rule)
        self.assertIn(".theme-word-light", rule)
        self.assertIn(".theme-name-light", rule)
        self.assertIn("display: none", rule)
        self.assertIn(".theme-word-dark { display: inline; }", rule)
        self.assertIn(".theme-name-dark { display: inline; }", rule)
        pinned = css.split(":root[data-theme] :is(.theme-word-dark, .theme-name-dark)", 1)[1].split("#theme-toggle", 1)[0]
        self.assertIn("display: none", pinned)
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn('button.querySelector(".theme-word-light")', script)
        self.assertIn('button.querySelector(".theme-name-light")', script)
        self.assertIn('themeButton.querySelector(".theme-word-light")', script)


class DownloadPageReturnVisitTests(unittest.TestCase):
    """A return visit keeps the remembered theme in the address, the same way English is kept."""

    def test_remembered_theme_is_written_back_without_a_theme_query(self):
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        bind = script.split("  function bindTheme()", 1)[1].split("  function bindHashCopy()", 1)[0]
        stored = bind.split('getItem("muse-mirror-theme")', 1)[1].split("function syncLabel()", 1)[0]
        self.assertIn('root.setAttribute("data-theme", stored)', stored)
        self.assertIn("writeThemeLocation(stored)", stored)
        self.assertLess(stored.index('root.setAttribute("data-theme", stored)'), stored.index("writeThemeLocation(stored)"))
        link = bind.split("if (fromLink === \"dark\" || fromLink === \"light\")", 1)[1].split("else if", 1)[0]
        self.assertNotIn("writeThemeLocation(fromLink)", link)


class DownloadPageStoreFocusTests(unittest.TestCase):
    """The operations log names the store link that keeps keyboard focus."""

    def test_operations_records_the_store_link_focus_after_language_switch(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M418（2026-12-26，语言切换后商店链接仍留住键盘焦点）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("https://apps.microsoft.com/detail/9PPFK9B2FP5M", section)
        self.assertIn("商店链接", section)
        self.assertIn("焦点", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        store_render = script.split('var faqStore = byId("faq-3-a");', 1)[1].split('textOf("faq-4-q"', 1)[0]
        self.assertIn("document.activeElement === storeLink", store_render)
        self.assertIn("store.focus()", store_render)


class DownloadPageChecksumFocusTests(unittest.TestCase):
    """The checksum link keeps keyboard focus when the language switch rebuilds it."""

    def test_language_switch_returns_focus_to_the_checksum_link(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M499（2026-12-27，语言切换后校验链接仍留住键盘焦点）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("SHA256SUMS-windows.txt", section)
        self.assertIn("校验链接", section)
        self.assertIn("焦点", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        checksum_render = script.split('var verifyLine = byId("verify-line") || byId("verify-note");', 1)[1].split('textOf("manual-summary"', 1)[0]
        self.assertIn("document.activeElement === checksum", checksum_render)
        self.assertLess(checksum_render.index("link.focus()"), checksum_render.index("textOf") if "textOf" in checksum_render else len(checksum_render))
        self.assertIn("link.focus()", checksum_render)
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        page = script
        cut = page.rfind("  bindTheme();")
        page = page[:cut] + "  bindLanguage();\n})();\n"
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M499_PAGE, "utf8");
const registry = {};
function element(tag) {
  const node = {
    tagName: tag, children: [], attributes: {}, dataset: {}, listeners: {}, _id: "", _text: "",
    set textContent(value) { this._text = String(value); this.children = []; },
    get textContent() { return this.children.length ? this.children.map((child) => child.textContent || "").join("") : (this._text || ""); },
    appendChild(child) { child.parentNode = this; this.children.push(child); return child; },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    focus() { document.activeElement = this; }
  };
  Object.defineProperty(node, "id", {
    get() { return node._id; },
    set(value) {
      if (node._id && registry[node._id] === node) delete registry[node._id];
      node._id = String(value || "");
      if (node._id) registry[node._id] = node;
    }
  });
  Object.defineProperty(node, "href", {
    get() { return node.getAttribute("href"); },
    set(value) { node.setAttribute("href", value); }
  });
  node.classList = { names: new Set(), add() {}, remove() {}, contains() { return false; }, toggle() { return false; } };
  return node;
}
const elements = {};
function make(id, tag) { const node = element(tag || "span"); node.id = id; elements[id] = node; return node; }
["verify-line","checksum-link","lang-zh","lang-en","faq-3-a","nav-store","manual-summary","manual-release"].forEach((id) => make(id));
elements["checksum-link"].setAttribute("href", "https://example.test/SHA256SUMS-windows.txt");
elements["nav-store"].setAttribute("href", "https://apps.microsoft.com/detail/9PPFK9B2FP5M");
const document = {
  activeElement: elements["checksum-link"],
  getElementById(id) { return registry[id] || null; },
  createElement(tag) { return element(tag || "a"); },
  createTextNode(text) { return { textContent: String(text), children: [] }; },
  documentElement: { lang: "zh-CN", setAttribute(name, value) { if (name === "lang") this.lang = String(value); }, getAttribute(name) { return name === "lang" ? this.lang : null; }, hasAttribute() { return false; } },
  title: "",
  querySelector(selector) {
    if (selector === ".lang-switch") return { setAttribute() {} };
    if (selector === ".notice") return { setAttribute() {} };
    if (selector === ".skip-link") return null;
    if (selector === 'meta[name="description"]') return { setAttribute() {} };
    if (selector.indexOf("meta") === 0) return { setAttribute() {} };
    return null;
  },
  querySelectorAll() { return []; }
};
const windowObject = {
  location: { hostname: "example.test", pathname: "/", search: "", hash: "" },
  history: { replaceState() {} },
  localStorage: { getItem() { return "zh"; }, setItem() {} },
  navigator: { language: "zh-CN" },
  matchMedia() { return { matches: false, addEventListener() {} }; },
  addEventListener() {}
};
windowObject.window = windowObject;
vm.runInContext(pageSource, vm.createContext({ window: windowObject, document: document, navigator: windowObject.navigator, console: console }), { filename: "app.js" });
elements["lang-en"].listeners.click();
const focused = document.activeElement;
process.stdout.write(JSON.stringify({
  id: focused && focused.id,
  href: focused && focused.getAttribute("href"),
  sameNode: focused === elements["checksum-link"],
  text: elements["verify-line"].textContent.indexOf("SHA256SUMS-windows.txt") >= 0
}));
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page_path = root / "app.js"
            harness_path = root / "harness.js"
            page_path.write_text(page, encoding="utf-8")
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M499_PAGE"] = str(page_path)
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        seen = json.loads(completed.stdout)
        self.assertEqual(seen["id"], "checksum-link")
        self.assertEqual(seen["href"], "https://example.test/SHA256SUMS-windows.txt")
        self.assertFalse(seen["sameNode"])
        self.assertTrue(seen["text"])


class OfflineInstallFileListTests(unittest.TestCase):
    """The next release file list does not call the offline script optional."""

    def test_operations_records_the_offline_script_is_not_optional(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M423（2026-12-26，离线安装脚本在文件清单里不再写成可选）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("可选的校验与安装脚本", section)
        self.assertIn("离线核对与安装要用", section)
        self.assertIn("已发布的 `release-notes.md` 没有改", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        self.assertIn("离线核对与安装要用；只双击安装可以不下", notes)
        self.assertIn("needed for the offline check and install; a double-click install can leave it out", notes)
        self.assertNotIn("可选的校验与安装脚本", notes)
        self.assertNotIn("optional verify and install script", notes)


class UninstallCleanupNextStepTests(unittest.TestCase):
    """Removing Muse leaves the download folder until that next step says to delete it."""

    def test_operations_records_the_uninstall_folder_cleanup(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M425（2026-12-26，卸掉之后再删下载文件夹）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("Get-AppxPackage Facebook.Muse | Remove-AppxPackage", section)
        self.assertIn("装好后可以删掉", section)
        self.assertIn("卸完要清掉下载", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `release-notes.md` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        self.assertIn("卸完要清掉下载，再删掉整个 `MuseAppMirror` 文件夹", notes)
        self.assertIn("After it is removed, delete the whole `MuseAppMirror` folder", notes)
        self.assertNotIn("装好后可以删掉整个 `MuseAppMirror` 文件夹", notes)
        self.assertNotIn("After Muse is installed, you can delete the whole `MuseAppMirror` folder", notes)


class ArchitectureHintNextStepTests(unittest.TestCase):
    """Exit codes 10 and 16 name the architecture hint the published script prints."""

    def test_readme_and_notes_match_the_published_architecture_hint(self):
        published = (ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1").read_text(encoding="utf-8")
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertIn("Do not change -Architecture.", published)
        self.assertIn("Do not add -Architecture x64", published)
        self.assertIn("Do not change -Architecture.", script)
        self.assertIn("Do not add -Architecture x64", script)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        line16 = [line for line in readme.splitlines() if line.startswith("- 16 是内部版本")]
        line16_en = [line for line in readme_en.splitlines() if line.startswith("- 16 is a Windows build")]
        self.assertEqual(len(line16), 1)
        self.assertEqual(len(line16_en), 1)
        self.assertIn("红字写出 `Do not change -Architecture`", line16[0])
        self.assertNotIn("没有写出不要改", line16[0])
        self.assertIn("The red text says `Do not change -Architecture`", line16_en[0])
        self.assertNotIn("does not say to leave", line16_en[0])
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        self.assertIn("红字写出 `Do not change -Architecture`", notes)
        self.assertIn("红字写出 `Do not add -Architecture x64`", notes)
        self.assertIn("the red text says `Do not change -Architecture`", notes)
        self.assertIn("the red text says `Do not add -Architecture x64`", notes)
        self.assertNotIn("没有写出不要改 `-Architecture`", notes)
        self.assertNotIn("没有写出不要加 `-Architecture x64`", notes)
        self.assertNotIn("does not say to leave `-Architecture` unchanged", notes)
        self.assertNotIn("does not say to leave off `-Architecture x64`", notes)

    def test_readme_names_the_proxy_next_step_for_exit_30(self):
        published = (ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1").read_text(encoding="utf-8")
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertIn("407 means this PC's proxy refused the download.", published)
        self.assertIn("HTTP 407). This PC's proxy refused the download.", script)
        self.assertIn("Sign in to this network's proxy, or ask whoever runs it to allow github.com", published)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        line30 = [line for line in readme.splitlines() if line.startswith("- 30 是安装包下载中断")]
        line30_en = [line for line in readme_en.splitlines() if line.startswith("- 30 is a package download")]
        self.assertEqual(len(line30), 1)
        self.assertEqual(len(line30_en), 1)
        self.assertIn("红字写 `proxy refused`", line30[0])
        self.assertIn("退出码 22，不是这一码", line30[0])
        self.assertIn("When the red text says `proxy refused`", line30_en[0])
        self.assertIn("exit code 22, not this code", line30_en[0])
        self.assertNotIn("下一步是再跑同一条命令。", line30[0])
        self.assertNotIn("the next step is to run the same command again.", line30_en[0])

    def test_operations_records_the_architecture_hint_next_step(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M426（2026-12-26，架构提示和下一步与已发布脚本一致）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("Do not change -Architecture", section)
        self.assertIn("Do not add -Architecture x64", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


    def test_operations_records_the_proxy_download_next_step(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M427（2026-12-26，下载被代理拒绝时 README 不再只写再跑）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("proxy refused", section)
        self.assertIn("退出码 22", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class SignatureStatusNextStepTests(unittest.TestCase):
    """The download page names the issuer and the next step when the signature does not match."""

    def test_verify_line_names_the_issuer_and_stops_on_a_mismatch(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        line = page.split('id="verify-line"', 1)[1].split("</p>", 1)[0]
        self.assertIn("签发者 CN 是 Microsoft Marketplace CA（后面是结尾、逗号或空格，CAB 不算）", line)
        self.assertIn("不要关掉证书检查。对不上就不要安装。", line)
        self.assertIn("the issuer CN is Microsoft Marketplace CA (then the end, a comma, or a space; CAB does not count)", script)
        self.assertIn("Do not turn certificate checking off. If it does not match, do not install.", script)
        self.assertNotIn("签名状态应为 Valid", page)

    def test_operations_records_the_signature_status_next_step(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M428（2026-12-26，签名状态说明补上签发者和对不上就不要安装）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("CN=Microsoft Marketplace CA", section)
        self.assertIn("对不上就不要安装", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class ReadmeAboutPhraseTests(unittest.TestCase):
    def test_operations_records_the_readme_about_phrases(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M429（2026-12-26，README 补上商店搜不到和不改系统地区）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("stars 仍是 4，forks 仍是 2", section)
        self.assertIn("商店里搜不到", section)
        self.assertIn("也不改系统地区", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)




class DownloadPageAboutPhraseTests(unittest.TestCase):
    def test_download_page_matches_the_readme_about_phrases(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        english = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("商店里搜不到", readme)
        self.assertIn("也不改系统地区", readme)
        self.assertIn("when search in the Store finds nothing", english)
        self.assertIn("does not change the Windows region", english)
        self.assertIn("商店里搜不到时也能用，也不改系统地区。先二选一：点下面的下载钮直接下安装包，或复制那一行 PowerShell 命令，贴进 Windows PowerShell 回车。", page)
        self.assertIn("商店里搜不到时用这一页，也不改系统地区。一条 Windows PowerShell 命令安装官方包，字节不改，带 SHA-256。", page)
        self.assertIn("商店里搜不到时也能用，也不改系统地区。先二选一：点下面的下载钮直接下安装包，或复制那一行 PowerShell 命令，贴进 Windows PowerShell 回车。", script)
        self.assertIn("商店里搜不到时用这一页，也不改系统地区。一条 Windows PowerShell 命令安装官方包，字节不改，带 SHA-256。", script)
        self.assertIn("One Windows PowerShell command installs the official package.", script)
        self.assertIn("Install either way: click the download button below to get the package, or copy the one-liner on this page into PowerShell and press Enter.", script)
        lead = page.split('id="hero-lead"', 1)[1].split("</p>", 1)[0]
        self.assertLess(lead.index("先二选一"), 180)
        self.assertLess(page.index('id="hero-lead"'), page.index('id="install"'))
        self.assertIn("商店里搜不到时用这一页，也不改系统地区。", script)
        self.assertIn(
            "Store search can miss it, and this page does not change the Windows region.",
            script,
        )
        self.assertIn(
            "when search in the Store finds nothing. It does not change the Windows region.",
            script,
        )
        self.assertNotIn("微软商店打不开时，用这一页安装官方包", page)
        self.assertNotIn("微软商店打不开时，用这一页安装官方包", script)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = operations.split("## M435（2026-12-26，下载页补上商店搜不到和不改系统地区）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("stars 仍是 4，forks 仍是 2", section)
        self.assertIn("代码索引没有这一仓", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class FirstOpenJourneyTests(unittest.TestCase):
    def test_first_open_says_the_welcome_page_on_every_install_path(self):
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        welcome = "第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。"
        english = "The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram)."
        self.assertEqual(notes.count(welcome), 6)
        self.assertEqual(notes.count(english), 6)
        confirm = notes.split("### 怎么确认装好了", 1)[1].split("### 已经装过", 1)[0]
        self.assertIn(welcome, confirm)
        confirm_en = notes.split("### How to tell it installed", 1)[1].split("### Already installed", 1)[0]
        self.assertIn(english, confirm_en)
        command = notes.split("打开开始菜单，搜索 `Muse`。", 1)[1]
        self.assertTrue(command.startswith(welcome))
        offline = notes.split("打开开始菜单，搜索 `Muse`。", 2)[2]
        self.assertTrue(offline.startswith(welcome))
        manual = notes.split("通过后只装和这台电脑匹配的那个运行库，再装 Muse。", 1)[1]
        self.assertTrue(manual.startswith(
            "普通窗口成功时绿色的一行同样是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`"
        ))
        self.assertIn(welcome, manual.split("4. 不想用脚本", 1)[0])
        manual_en = notes.split("It then installs only the runtime that matches this PC, then Muse.", 1)[1]
        self.assertIn(english, manual_en.split("4. Without the script", 1)[0])
        self.assertIn("从开始菜单打开 Muse。第一次打开会停在欢迎页，要点登录。", page)
        self.assertIn("从开始菜单打开 Muse。第一次打开会停在欢迎页，要点登录。", script)
        self.assertIn(
            "Open Muse from the Start menu. The first launch stops on a welcome page and asks you to sign in.",
            script,
        )
        self.assertNotIn(">从开始菜单打开 Muse。</span>", page)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = operations.split("## M436（2026-12-26，首次打开说明在每条安装路径上都写欢迎页）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        m437 = operations.split("## M437（2026-12-26，确认装好了也写第一次打开停在欢迎页）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", m437)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", m437)
        self.assertIn("怎么确认装好了", m437)
        self.assertIn("stars 仍是 4，forks 仍是 2", m437)
        self.assertIn("代码索引没有这一仓", m437)
        self.assertIn("已发布的 `release-notes.md` 没有改", m437)
        self.assertNotIn("closes #", m437)
        m438 = operations.split("## M438（2026-12-26，手动脚本装完也写第一次打开要登录）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", m438)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", m438)
        self.assertIn("手动下载第 3 步", m438)
        self.assertIn("已发布的 `release-notes.md` 没有改", m438)
        self.assertIn("安装脚本没有改", m438)
        self.assertIn("免责声明原文没有改", m438)
        self.assertIn("样式没有改", m438)
        self.assertNotIn("closes #", m438)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        success = readme.split("普通窗口成功时有", 1)[1].split("只卸当前账户", 1)[0]
        self.assertIn(welcome, success)
        success_en = readme_en.split("A normal window includes `Success:", 1)[1].split("Remove it for this account only", 1)[0]
        self.assertIn(english, success_en)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        m439 = operations.split("## M439（2026-12-26，README 成功句也写第一次打开停在欢迎页）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", m439)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", m439)
        self.assertIn("stars 仍是 4，forks 仍是 2", m439)
        self.assertIn("代码索引没有这一仓", m439)
        self.assertIn("安装脚本没有改", m439)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", m439)
        self.assertIn("免责声明原文没有改", m439)
        self.assertIn("样式没有改", m439)
        self.assertNotIn("closes #", m439)
        m440 = operations.split("## M440（2026-12-26，换新版之后也写出成功行）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", m440)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", m440)
        self.assertIn("已经装过：换新版", m440)
        self.assertIn("安装脚本没有改", m440)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", m440)
        self.assertIn("免责声明原文没有改", m440)
        self.assertIn("样式没有改", m440)
        self.assertNotIn("closes #", m440)
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        chinese, english_notes = notes.split("## English", 1)
        chinese_upgrade = chinese.split("### 已经装过：换新版、再跑一次、卸掉", 1)[1].split("### 手动下载这一版", 1)[0]
        english_upgrade = english_notes.split("### Already installed: a newer version, running it again, or removing it", 1)[1].split("### Download this version yourself", 1)[0]
        self.assertIn(welcome, chinese_upgrade)
        self.assertIn(english, english_upgrade)
        m441 = operations.split("## M441（2026-12-26，换新版之后也写第一次打开停在欢迎页）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", m441)
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt", m441)
        self.assertIn("已经装过：换新版", m441)
        self.assertIn("stars 仍是 4，forks 仍是 2", m441)
        self.assertIn("代码索引没有这一仓", m441)
        self.assertIn("安装脚本没有改", m441)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", m441)
        self.assertIn("免责声明原文没有改", m441)
        self.assertIn("样式没有改", m441)
        self.assertNotIn("closes #", m441)

        removed = chinese_upgrade.split("只卸当前这个 Windows 账户里的 Muse", 1)[1]
        self.assertIn("卸完要再装，把上面那一整行再贴一次。", removed)
        self.assertIn(welcome, removed)
        removed_en = english_upgrade.split("To remove Muse for the current Windows account only", 1)[1]
        self.assertIn("To install it again after that, paste the same whole line again.", removed_en)
        self.assertIn(english, removed_en)
        m442 = operations.split("## M442（2026-12-26，卸掉后再装也写成功行和欢迎页）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", m442)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", m442)
        self.assertIn("Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt", m442)
        self.assertIn("卸掉后再装", m442)
        self.assertIn("安装脚本没有改", m442)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", m442)
        self.assertIn("已发布的 `release-notes.md` 没有改", m442)
        self.assertIn("免责声明原文没有改", m442)
        self.assertIn("样式没有改", m442)
        self.assertNotIn("closes #", m442)


class CancelDuringDownloadRecordTests(unittest.TestCase):
    def test_operations_records_ctrl_c_removes_that_partial(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M432（2026-12-26，下载中途取消会删掉这一次的临时文件）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("The confirmation was canceled, so nothing was installed", section)
        self.assertIn("muse-app-mirror-part-", section)
        self.assertIn("Ctrl+C", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        self.assertIn("下载还在走时按了 Ctrl+C，窗口没有红字", notes)
        self.assertIn("Pressing Ctrl+C while the download is still moving leaves no red line", notes)





class SuccessCloseNoteRecordTests(unittest.TestCase):
    def test_operations_records_the_success_close_note(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M618（2026-12-29，成功关闭说明里的运行链接不再另起一行）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("52428405217", section)
        self.assertIn("84857", section)
        self.assertIn("83427", section)
        self.assertIn("issue_field", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "scripts" / "report_workflow.py").read_text(encoding="utf-8")
        self.assertNotIn('f"{run_url}', script)
        self.assertEqual(script.count("+ issue_field(run_url)"), 4)


class EnglishOpenGraphLocaleRecordTests(unittest.TestCase):
    def test_operations_records_the_english_open_graph_locale(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M454（2026-12-27，英文页的 Open Graph 语言仍写着中文）", 1)[1]
        self.assertIn("2026-12-26T17:59:52Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("og:locale", section)
        self.assertIn("en_US", section)
        self.assertIn("zh_CN", section)
        self.assertIn("206f76e8ba46", section)
        self.assertIn("lastmod", section)
        self.assertIn("2026-12-25", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class EnglishImageAltRecordTests(unittest.TestCase):
    def test_operations_records_the_english_image_alt(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M589（2026-12-29，英文分享图说明仍带中文）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("og:image:alt", section)
        self.assertIn("twitter:image:alt", section)
        self.assertIn("e442ec6f3e2d", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        english = page.split("pageTitle: \"Muse download:", 1)[1].split("imageAlt:", 1)[1]
        english = english.split("\n", 1)[0]
        self.assertIn("Not affiliated with Meta or Microsoft.", english)
        self.assertNotIn("非官方镜像", english)


class EnglishShareUrlRecordTests(unittest.TestCase):
    def test_english_share_url_uses_the_english_page(self):
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        apply = page.split("function applyLanguage()", 1)[1].split("textOf(\"repo-link\"", 1)[0]
        self.assertIn('meta[property="og:url"]', apply)
        self.assertIn('meta[name="twitter:url"]', apply)
        self.assertIn('link[rel="canonical"]', apply)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/?lang=en", apply)
        self.assertLess(apply.index('lang === "en"'), apply.index("og:url"))
        self.assertLess(apply.index("og:url"), apply.index("twitter:url"))

    def test_operations_records_the_english_share_url(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M617（2026-12-29，英文分享地址仍指向中文页）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("og:url", section)
        self.assertIn("?lang=en", section)
        self.assertIn("580f548799ba", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class EyebrowPhoneNoteRecordTests(unittest.TestCase):
    def test_operations_records_the_eyebrow_phone_note(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M612（2026-12-29，中文眉题补上手机和平板不能装）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("只在 Windows 电脑上安装。手机和平板不能装。", section)
        self.assertIn("Installs on a Windows PC only. Phones and tablets cannot.", section)
        self.assertIn("23b491b9073e", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class MissingPageSkipFocusTests(unittest.TestCase):
    def test_missing_page_skip_link_focuses_content(self):
        page = (ROOT / "web" / "404.html").read_text(encoding="utf-8")
        self.assertIn('id="missing-skip"', page)
        self.assertIn('target.focus()', page)
        self.assertIn('event.preventDefault()', page)
        self.assertIn('window.history.replaceState(null, "", "#content")', page)
        self.assertLess(len(page.encode("utf-8")), 8000)

    def test_operations_records_the_missing_page_skip_focus(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M613（2026-12-29，找不到这一页的跳过链接没有把焦点放进正文）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("Skip to content", section)
        self.assertIn("#content", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class MissingPageEarlyThemeTests(unittest.TestCase):
    def test_operations_records_the_early_missing_theme(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M715（2026-12-31，404 的深色地址在正文脚本前仍是浅色）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("2026-12-31T04:17:48Z", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("data-theme", section)
        self.assertIn("rgb(18, 23, 28)", section)
        self.assertIn("本轮没有改 `scripts/install-windows.ps1`", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("`web/styles.css` 没有改", section)
        self.assertNotIn("closes #", section)


class MissingPageSkipLabelTests(unittest.TestCase):

    def test_missing_page_sets_english_lang_before_body(self):
        page = (ROOT / "web" / "404.html").read_text(encoding="utf-8")
        head, body = page.split("<body>", 1)
        assignment = 'document.documentElement.lang = lang[1] === "en" ? "en" : "zh-CN"'
        self.assertIn(assignment, head)
        self.assertIn("missing-lang-en", head)
        self.assertIn('lang="zh-CN"', head)
        self.assertLess(head.index(assignment), head.index("<style>"))
        self.assertIn('root.setAttribute("data-theme", theme[1])', head)
        self.assertLess(head.index('root.setAttribute("data-theme", theme[1])'), head.index("<style>"))
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH")
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const page = fs.readFileSync(process.env.M700_PAGE, "utf8");
const start = page.indexOf("<script>");
const end = page.indexOf("</script>", start);
const script = page.slice(start + 8, end);
function run(search, hash) {
  const root = { lang: "zh-CN" };
  const context = vm.createContext({
    location: { search, hash },
    document: { documentElement: root }
  });
  vm.runInContext(script, context, { filename: "404-lang.html" });
  return root.lang;
}
process.stdout.write(JSON.stringify({
  en: run("?lang=en", ""),
  zh: run("?lang=zh", ""),
  fragment: run("", "#missing-lang-en"),
  plain: run("", ""),
  theme: run("?theme=dark", "#missing-lang-en")
}));
function theme(search, hash) {
  const root = { lang: "zh-CN", theme: "", setAttribute(name, value) { if (name === "data-theme") this.theme = String(value); } };
  const context = vm.createContext({ location: { search, hash }, document: { documentElement: root } });
  vm.runInContext(script, context, { filename: "404-theme.html" });
  return root.theme;
}
process.stdout.write("\n" + JSON.stringify({
  dark: theme("?theme=dark", ""),
  light: theme("?lang=en&theme=light", ""),
  fragment: theme("", "#missing-theme-dark"),
  queryWins: theme("?theme=light", "#missing-theme-dark&theme=dark"),
  plain: theme("", "")
}));
"""
        with tempfile.TemporaryDirectory() as directory:
            harness_path = Path(directory) / "harness.js"
            harness_path.write_text(harness, encoding="utf-8")
            env = os.environ.copy()
            env["M700_PAGE"] = str(ROOT / "web" / "404.html")
            completed = subprocess.run([node, str(harness_path)], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        seen = json.loads(lines[0])
        self.assertEqual(seen["en"], "en")
        self.assertEqual(seen["zh"], "zh-CN")
        self.assertEqual(seen["fragment"], "en")
        self.assertEqual(seen["plain"], "zh-CN")
        self.assertEqual(seen["theme"], "en")
        themes = json.loads(lines[1])
        self.assertEqual(themes["dark"], "dark")
        self.assertEqual(themes["light"], "light")
        self.assertEqual(themes["fragment"], "dark")
        self.assertEqual(themes["queryWins"], "light")
        self.assertEqual(themes["plain"], "")

    def test_operations_records_the_missing_page_lang(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M700（2026-12-31，404 的英文地址在画出页面前仍是中文语言）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("2026-12-30T23:36:55Z", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("missing-lang-en", section)
        self.assertIn("documentElement.lang", section)
        self.assertIn("本轮没有改 `scripts/install-windows.ps1`", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("`web/styles.css` 没有改", section)
        self.assertNotIn("样式没有改", section)
        self.assertNotIn("closes #", section)

    def test_operations_records_the_missing_page_skip_label(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M586（2026-12-29，英文 404 的跳过链接仍是中文）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("Skip to content", section)
        self.assertIn("跳到主内容", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        page = (ROOT / "web" / "404.html").read_text(encoding="utf-8")
        self.assertIn('id="missing-skip"', page)
        self.assertIn('<main id="content" class="container missing-main" tabindex="-1">', page)
        self.assertIn("Skip to content", page)
        self.assertIn("Back to the download page", page)


class SitemapDateRecordTests(unittest.TestCase):
    def test_operations_records_the_sitemap_date(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M584（2026-12-29，渠道核对里的 sitemap 日期仍停在 12-25）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-29", section)
        self.assertIn("2026-12-25", section)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/sitemap.xml", section)
        channels = (ROOT / "docs" / "distribution-channels.md").read_text(encoding="utf-8")
        row = channels.split("## 2026-12-28 再核对", 1)[1].split("## ", 1)[0]
        self.assertIn("`lastmod` 都是 `2026-12-29`", row)
        self.assertNotIn("`lastmod` 都是 `2026-12-25`", row)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)



class AssetListCapRecordTests(unittest.TestCase):
    def test_operations_records_the_asset_list_cap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M573（2026-12-29，资产清单超过 1 MiB 不再拿来排发布）", 1)[1]
        self.assertIn("2026-12-28T18:59:22Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("1 MiB", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class StepListLabelTests(unittest.TestCase):
    def test_step_heading_precedes_the_labelled_list(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        heading = page.index('<h2 id="steps-title"')
        labelled = page.index('<ol class="steps" aria-labelledby="steps-title">')
        self.assertLess(heading, labelled)
        self.assertLess(labelled, page.index('id="step-1"'))
        self.assertIn(">三步</h2>", page[heading:labelled])
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        english = script.split("en: {", 1)[1].split("function t()", 1)[0]
        self.assertIn('stepsTitle: "Three steps"', english)
        self.assertIn('stepsTitle: "三步"', script.split("en: {", 1)[0])
        apply = script.split("function applyLanguage()", 1)[1]
        self.assertLess(apply.index('textOf("steps-title", strings.stepsTitle);'), apply.index('textOf("step-1-body"'))

    def test_operations_records_the_step_list_label(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M574（2026-12-29，三步列表的标题改到列表前面）", 1)[1]
        self.assertIn("2026-12-28T19:04:27Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("aria-labelledby", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)



class SameVersionScopeRecordTests(unittest.TestCase):
    def test_operations_records_the_same_version_administrator_scope(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M448（2026-12-27，已装同版时管理员窗口不再说只登记当前账户）", 1)[1]
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("every account on this PC", section)
        self.assertIn("退出码 43", section)
        self.assertIn("退出码 51", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)



class ExitCode18NextStepTests(unittest.TestCase):
    def test_exit_code_18_names_the_next_step_and_the_published_script(self):
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        message = (
            "This PC's processor architecture was not recognized. This Muse package "
            "only has x64 and arm64, so it cannot be installed until the architecture "
            "is known. Nothing was downloaded and nothing was installed. Use a PC that "
            "reports x64 or arm64, then run the same command again. Do not add -Architecture."
        )
        self.assertEqual(script.count(message), 1)
        published = (ROOT / "tests" / "fixtures" / "published-install-muse-7.19.0.0.ps1").read_text(encoding="utf-8")
        self.assertIn("# ScriptVersion: 2026-12-24", published)
        self.assertIn("Stop-Install -Code 18", published)
        self.assertNotIn("Use a PC that reports x64 or arm64", published)
        table = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8").split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("| 18 | 认不出这台电脑是 x64 还是 arm64。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装 |", table)
        self.assertIn("换一台报出 x64 或 arm64 的电脑，再跑同一条命令。不要加 `-Architecture`", table)
        self.assertNotIn("2026-12-20 没有这一码", table)
        self.assertNotIn("不会停在这句", table)
        self.assertIn("latest `muse-app-7.19.0.0` 的 `Install-Muse.ps1` 现在是 89515 字节、CRLF、`ScriptVersion: 2026-12-28`", table)
        self.assertIn("换行归一后是 88046 字节，与仓库 `scripts/install-windows.ps1` 逐字节相同。", table)
        self.assertIn("仓库脚本现在是 88046 字节、LF。", table)
        self.assertNotIn("和这一份不同。", table)
        self.assertNotIn("换行归一后仍是 85756 字节，和仓库脚本不同。", table)
        self.assertNotIn("latest `muse-app-7.16.0.0`", table)
        self.assertIn("已发布脚本（ScriptVersion 2026-12-28，89515 字节，CRLF，换行归一后是 88046 字节）红字已经写出这一句下一步，与仓库脚本相同。", table)
        self.assertIn("2026-12-29 早些时候的记录是已发布脚本 83652 字节、CRLF，换行归一后 82240 字节", table)
        self.assertIn("2026-12-28 的记录是 82104 字节、LF，换行归一后与当时的已发布脚本逐字节相同。", table)
        self.assertNotIn("没有这句下一步", table)
        section = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8").split("## M463（2026-12-27，退出码 18 的下一步和已发布脚本对上）", 1)[1]
        self.assertIn("## M710（2026-12-31，已发布安装脚本字节数与仓库脚本对上）", section)
        current = section.split("## M710（2026-12-31，已发布安装脚本字节数与仓库脚本对上）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("89515", current)
        self.assertIn("88046", current)
        self.assertIn("CRLF", current)
        self.assertIn("逐字节相同", current)
        self.assertNotIn("closes #", current)
        self.assertIn("## M713（2026-12-31，同一分支的 CI 不再叠跑）", section)
        current_ci = section.split("## M713（2026-12-31，同一分支的 CI 不再叠跑）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("52810390967", current_ci)
        self.assertIn("52810416829", current_ci)
        self.assertIn("cancel-in-progress: false", current_ci)
        self.assertIn("免责声明原文没有改", current_ci)
        self.assertNotIn("closes #", current_ci)
        self.assertIn("2026-12-26T19:45:28Z", section)
        self.assertIn("`shouldRelease` 是 false", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


    def test_operations_records_the_published_exit_18_next_step(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M580（2026-12-29，已发布脚本的退出码 18 已经写出下一步）", 1)[1]
        self.assertIn("2026-12-28T19:32:19Z", section)
        self.assertIn("83513", section)
        self.assertIn("82104", section)
        self.assertIn("ScriptVersion: 2026-12-28", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertIn("# ScriptVersion: 2026-12-28", script)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)


class SignatureErrorPathTests(unittest.TestCase):
    def test_operations_records_the_signature_error_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M581（2026-12-29，退出码 46 的红字不再带上包路径）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("82152", section)
        self.assertIn("[local path]", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", script)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)


class ManifestReadErrorPathTests(unittest.TestCase):
    def test_operations_records_the_manifest_read_error_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M582（2026-12-29，退出码 45 的红字不再带上清单路径）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("82240", section)
        self.assertIn("[local path]", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        window = script.split("so this script cannot tell which .msixbundle is Muse", 1)[1].split("function ", 1)[0]
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", window)
        self.assertNotIn("Windows reported: $($_.Exception.Message)", window)
        build = script.split("function Test-MinimumWindowsBuild", 1)[1].split("function ConvertTo-DottedVersion", 1)[0]
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", build)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)


class InstallFailurePathTests(unittest.TestCase):
    def test_operations_records_the_install_failure_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M584（2026-12-29，退出码 50 和 52 的红字不再带上包路径）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("82707", section)
        self.assertIn("[local path]", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        runtime = script.split("Installing dependency", 1)[1].split("function ", 1)[0]
        bundle = script.split("Installing $($bundle.Name)", 1)[1].split("function ", 1)[0]
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", runtime)
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", bundle)
        self.assertNotIn("$reason = $_.Exception.Message", runtime)
        self.assertNotIn("$reason = $_.Exception.Message", bundle)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)



class DownloadFailurePathTests(unittest.TestCase):
    def test_operations_records_the_download_failure_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M588（2026-12-29，没有 curl 时下载失败的红字不再带上临时文件路径）", 1)[1]
        self.assertIn("2026-12-28T22:38:28Z", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("82953", section)
        self.assertIn("[local path]", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        window = script.split("Invoke-WebRequest -Uri $Url -OutFile $partPath -UseBasicParsing", 1)[1].split("Get-Item -LiteralPath $partPath", 1)[0]
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", window)
        self.assertNotIn("$reason = $_.Exception.Message", window)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)


class SaveFailurePathTests(unittest.TestCase):
    def test_operations_records_the_save_failure_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M614（2026-12-29，保存下载文件失败的红字不再带上目标路径）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("[local path]", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        first = script.split("Move-Item -LiteralPath $partPath -Destination $TargetPath", 1)[1].split("function ", 1)[0]
        second = script.split("Move-Item -LiteralPath $incoming -Destination $TargetPath", 1)[1].split("function ", 1)[0]
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", first)
        self.assertIn("Hide-LocalPath -Text $_.Exception.Message", second)
        self.assertNotIn("$reason = $_.Exception.Message", first)
        self.assertNotIn("$reason = $_.Exception.Message", second)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)



class PublishedInstallScriptNextSizeTests(unittest.TestCase):
    def test_operations_records_the_next_published_install_script_size(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M615（2026-12-29，已发布安装脚本再换成仓库这一份）", 1)[1].split("## ", 1)[0]
        self.assertIn("31a3aedd270d0f2b4fcfa5403f1ad7af7c1de632567b4f5f694182d5809a698a", section)
        self.assertIn("eafaf689910e484df0dadd99d283ec193520661b2c535605e39a061c719e22a2", section)
        self.assertIn("84857", section)
        self.assertIn("83427", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script)))), 85607)


class PublishedInstallScriptCurrentSizeTests(unittest.TestCase):
    def test_operations_records_the_current_published_install_script_size(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M587（2026-12-29，已发布安装脚本已换成仓库这一份）", 1)[1].split("## ", 1)[0]
        self.assertIn("84128", section)
        current = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("84377", current)
        current_record = text.split("## M590（2026-12-29，已发布安装脚本又换成仓库这一份）", 1)[1]
        self.assertIn("1bf49a7c31b7c754249531bac3ee862fe81198b0e3a7f901666d280644c89c69", current_record)
        self.assertIn("c0c2442530551e270ad5e893a2f9e2364d01f12f50d5934e85964631b4dfd05f", current_record)
        self.assertIn("84377", current_record)
        self.assertIn("82953", current_record)
        self.assertIn("shouldRelease", current_record)
        self.assertIn("false", current_record)
        self.assertIn("安装脚本没有改", current_record)
        self.assertIn("免责声明原文没有改", current_record)
        self.assertIn("样式没有改", current_record)
        self.assertNotIn("closes #", current_record)
        self.assertIn("382ac1aca2a8943981d7837c48ead8b034e05a253d7adb7ce38796c88850e8b1", section)
        self.assertIn("d8b96ed6f223d79836f71a46f62fb50b9c49c15031f928d87da84b686d18fce5", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        self.assertNotIn("已发布的 `Install-Muse.ps1` 没有改", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script)))), 85607)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script)))), 85607)


class PublishedInstallScriptSizeTests(unittest.TestCase):
    def test_operations_records_the_published_install_script_size(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M583（2026-12-29，已发布安装脚本的字节数和仓库对上）", 1)[1].split("## ", 1)[0]
        self.assertIn("83652", section)
        self.assertIn("025de266e039bce5e764d6152268655f11b5b12a494780e61c273a7bd0b6be1e", section)
        self.assertIn("00428ff7718dbf562a1c579d14cb0395007a4371bc8ec95fab8af8299c3bec73", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script)))), 85607)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script)))), 85607)


class MissingRuntimeWarningTests(unittest.TestCase):
    """The yellow missing-runtime line names two underscores, matching the selector."""

    def test_release_notes_name_two_underscores_after_the_architecture(self):
        notes = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        chinese = "但这个文件夹里没有和这台电脑匹配的运行库（名字里要有 `_x64__` 或 `_arm64__`，架构后面是两个下划线）。"
        english = "but this folder has no runtime whose name matches this PC (`_x64__` or `_arm64__`, two underscores after the architecture)."
        self.assertEqual(notes.count(chinese), 1)
        self.assertEqual(notes.count(english), 1)
        self.assertNotIn("匹配的运行库（名字里要有 `_x64_` 或 `_arm64_`）", notes)
        self.assertNotIn("matches this PC (`_x64_` or `_arm64_`)", notes)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        warning = script.split("No dependency packages for architecture", 1)[1].split("Write-Warning", 1)[0]
        self.assertIn("_${architectureName}__", warning)
        self.assertNotIn("contains _${architectureName}_ into", warning)
        section = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8").split(
            "## M472（2026-12-27，缺运行库的黄字要写成两个下划线）", 1
        )[1]
        self.assertIn("2026-12-26T21:48:00Z", section)
        self.assertIn("`shouldRelease` 是 false", section)
        self.assertIn("_x64__", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("已发布的 `release-notes.md` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class RecordedSignatureStatusTests(unittest.TestCase):
    """A recorded signature that did not pass must not reach Add-AppxPackage."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_folder(self, main_status, dependency_status, dependency_issuer):
        payload = b"muse-fixture-not-a-package"
        digest = hashlib.sha256(payload).hexdigest()
        bundle = "Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle"
        dependency = "Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx"
        (self.root / bundle).write_bytes(payload)
        (self.root / dependency).write_bytes(payload)
        (self.root / "SHA256SUMS-windows.txt").write_text(
            f"{digest}  {bundle}\n{digest}  {dependency}\n",
            encoding="utf-8",
        )
        manifest = {
            "product": {"packageIdentity": "Facebook.Muse"},
            "windows": {
                "packageMoniker": "Facebook.Muse_9.9.9.9_neutral_~_fixture",
                "fileName": bundle,
                "sha256": digest,
                "minWindowsVersion": "10.0.17763.0",
                "verification": {
                    "authenticodeStatus": main_status,
                    "signature": {
                        "status": main_status,
                        "signerIssuer": "CN=Microsoft Marketplace CA G 026",
                    },
                },
                "dependencies": [
                    {
                        "fileName": dependency,
                        "sha256": digest,
                        "signature": {
                            "status": dependency_status,
                            "signerIssuer": dependency_issuer,
                        },
                    }
                ],
            },
        }
        (self.root / "release-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def run_install(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
$script:installed = New-Object System.Collections.Generic.List[string]
function global:Get-AppxPackage { return @() }
function global:Add-AppxPackage {
    param([string]$Path)
    $script:installed.Add($Path)
    Write-Host "INSTALLED $Path"
}
& $env:M527_SCRIPT -Destination $env:M527_ROOT
Write-Host ("INSTALLED-COUNT " + $script:installed.Count)
"""
        env = os.environ.copy()
        env["M527_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M527_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        return completed.returncode, completed.stdout + completed.stderr

    def test_not_signed_dependency_stops_before_install(self):
        self.write_folder("Valid", "NotSigned", "CN=Microsoft Marketplace CA G 026")
        code, output = self.run_install()
        self.assertEqual(code, 46, output)
        self.assertNotIn("INSTALLED ", output)
        self.assertNotIn("Installing dependency", output)
        self.assertIn("Nothing was installed", output)
        self.assertTrue(
            "NotSigned" in output
            or "Get-AuthenticodeSignature is not available" in output
            or "not Valid" in output,
            output,
        )

    def test_wrong_signer_stops_before_install(self):
        self.write_folder("Valid", "Valid", "CN=Someone Else")
        code, output = self.run_install()
        self.assertEqual(code, 46, output)
        self.assertNotIn("INSTALLED ", output)
        self.assertNotIn("Installing dependency", output)
        self.assertIn("Nothing was installed", output)
        self.assertTrue(
            "not Microsoft Marketplace CA" in output
            or "Get-AuthenticodeSignature is not available" in output
            or "not Valid" in output,
            output,
        )

    def test_missing_signature_tool_stops_before_install(self):
        self.write_folder("Valid", "Valid", "CN=Microsoft Marketplace CA G 026")
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param(
        [Parameter(Position = 0)]
        [string]$Name
    )
    if ($Name -eq 'Get-AuthenticodeSignature') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Add-AppxPackage {
    param([string]$Path)
    Write-Host "INSTALLED $Path"
}
& $env:M527_SCRIPT -Destination $env:M527_ROOT
"""
        env = os.environ.copy()
        env["M527_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M527_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 46, output)
        self.assertNotIn("INSTALLED ", output)
        self.assertNotIn("Installing dependency", output)
        self.assertIn("Get-AuthenticodeSignature is not available", output)
        self.assertIn("Nothing was installed", output)

    def test_authenticode_error_stops_before_install(self):
        self.write_folder("Valid", "Valid", "CN=Microsoft Marketplace CA G 026")
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AuthenticodeSignature {
    param([string]$LiteralPath)
    throw "signature tool failed for $LiteralPath"
}
function global:Add-AppxPackage {
    param([string]$Path)
    Write-Host "INSTALLED $Path"
}
& $env:M527_SCRIPT -Destination $env:M527_ROOT
"""
        env = os.environ.copy()
        env["M527_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M527_ROOT"] = str(self.root)
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 46, output)
        self.assertNotIn("INSTALLED ", output)
        self.assertNotIn("Installing dependency", output)
        self.assertIn("could not check", output)
        self.assertIn("Nothing was installed", output)

    def test_authenticode_error_does_not_share_a_local_path(self):
        """A signature tool error names the package path. That path stays off the red line.

        Get-AuthenticodeSignature includes the file it was asked to check.
        Exit 46 still says the check failed and nothing was installed. The
        red text does not repeat the path or the account name inside it.
        """
        self.write_folder("Valid", "Valid", "CN=Microsoft Marketplace CA G 026")
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        leaked = r"C:\Users\alice\AppData\Local\MuseAppMirror\Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle"
        runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-AuthenticodeSignature {
    param([string]$LiteralPath)
    throw ("Could not open " + $env:M581_LEAK)
}
function global:Add-AppxPackage {
    param([string]$Path)
    Write-Host "INSTALLED $Path"
}
& $env:M581_SCRIPT -Destination $env:M581_ROOT
"""
        env = os.environ.copy()
        env["M581_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
        env["M581_ROOT"] = str(self.root)
        env["M581_LEAK"] = leaked
        completed = subprocess.run(
            [pwsh, "-NoProfile", "-Command", runner],
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )
        output = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 46, output)
        self.assertIn("could not check", output)
        self.assertIn("[local path]", output)
        self.assertIn("Nothing was installed", output)
        self.assertNotIn("INSTALLED ", output)
        self.assertNotIn(leaked, output)
        self.assertNotIn("alice", output)
        self.assertNotIn("AppData", output)




class EmptyReleaseAssetRecordTests(unittest.TestCase):
    def test_operations_records_the_empty_release_stop(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M627（2026-12-30，没有资产的公开标签不再被当成已经发布）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("资产", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class UploadingReleaseAssetRecordTests(unittest.TestCase):
    def test_operations_records_the_uploading_release_stop(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M628（2026-12-30，还在上传的公开标签不再被当成已经发布）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("uploading-", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)



class CurlNativePreferenceRecordTests(unittest.TestCase):
    def test_operations_records_the_curl_native_preference(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M633（2026-12-30，PowerShell 7 不再把 curl 的失败变成退出码 1）", 1)[1].split("## M634", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("PSNativeCommandUseErrorActionPreference", section)
        self.assertIn("84403", section)
        self.assertIn("85850", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script)))), 85607)


class SitemapLastmodRecordTests(unittest.TestCase):
    def test_operations_records_the_sitemap_lastmod(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M634（2026-12-30，站点地图的最后修改日仍停在 12-29）", 1)[1].split("## M635", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-30", section)
        self.assertIn("2026-12-29", section)
        self.assertIn("https://happiness-j.github.io/muse-app-mirror/sitemap.xml", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ScriptRefreshUploadGuardRecordTests(unittest.TestCase):
    def test_operations_records_the_script_refresh_upload_guard(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M635（2026-12-30，同版本脚本替换的上传不再接受 http 或 302 正文）", 1)[1].split("## M636", 1)[0]
        self.assertIn("2026-12-29T20:05:00Z", section)
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("--proto =https", section)
        self.assertIn("85850", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Refresh published install script\n", 1)[1].split("      - name: Download and verify installers\n", 1)[0]
        self.assertIn("--proto =https --proto-redir =https", step)


class SearchSnippetInstallMethodTests(unittest.TestCase):
    def test_static_search_metadata_names_powershell_and_languages(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        head = page.split("</head>", 1)[0]
        description = head.split('name="description" content="', 1)[1].split('"', 1)[0]
        self.assertIn("一条 Windows PowerShell 命令安装官方包", description)
        self.assertLess(description.index("Windows PowerShell"), 120)
        data = json.loads(head.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["inLanguage"], ["zh-CN", "en"])
        self.assertIn("One Windows PowerShell command installs it.", data["description"])
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        structured = script.split("function setStructuredVersion", 1)[1].split("function applyLanguage", 1)[0]
        self.assertLess(structured.index("data.inLanguage"), structured.index("JSON.stringify"))

    def test_operations_records_the_search_snippet_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M637（2026-12-30，没有脚本时搜索摘要和 JSON-LD 没写出安装方法）", 1)[1].split("## M638", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("inLanguage", section)
        self.assertIn("Windows PowerShell", section)
        self.assertIn("7aa397eb2e87", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)



class StructuredDataShareImageTests(unittest.TestCase):
    def test_operations_records_the_structured_data_share_image(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M761（2027-01-01，JSON-LD 没带上分享图）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("og.png", section)
        self.assertIn("image", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class DnsRetryMessageRecordTests(unittest.TestCase):
    def test_operations_records_the_dns_retry_message(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M638（2026-12-30，DNS 失败不再写成已经试了 6 次）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("curl 7.55.1", section)
        self.assertIn("84668", section)
        self.assertIn("86115", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        generic = script.split("curl.exe did not retry this failure", 1)[0][-80:] + "curl.exe did not retry this failure"
        self.assertIn("did not retry this failure", generic)
        self.assertNotIn("after 6 attempts", script.split("curl.exe did not retry this failure", 1)[1][:700])
        self.assertNotIn("Exit 6 is a name that could not be resolved", script)
        dns = script.split("curl.exe exit 6)", 1)[0][-80:]
        self.assertIn("after 6 attempts", dns)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_tls_and_disk_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85607)


class Http408RetryMessageRecordTests(unittest.TestCase):
    def test_operations_records_the_http_408_retry_message(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M640（2026-12-30，HTTP 408 不再写成已经试了 6 次）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("curl 7.55.1", section)
        self.assertIn("7.76.0", section)
        self.assertIn("85607", section)
        self.assertIn("87061", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        once = script.split("HTTP 408, 429, 522, or 524", 1)[1][:220]
        self.assertIn("does not retry this response", once)
        self.assertIn("one try", once)
        self.assertNotIn("after 6 attempts", once)
        retried = script.split("HTTP 500, 502, 503, or 504", 1)[0].rsplit("Stop-Install", 1)[-1]
        self.assertIn("after 6 attempts", retried)






class CurlExit60And23RetryMessageRecordTests(unittest.TestCase):
    def test_operations_records_the_tls_and_disk_retry_messages(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M642（2026-12-30，证书失败和磁盘写满不再写成已经试了 6 次）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("curl 7.55.1", section)
        self.assertIn("CURLE_SSL_CACERT", section)
        self.assertIn("CURLE_WRITE_ERROR", section)
        self.assertIn("85756", section)
        self.assertIn("87210", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这两句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        tls = script.split("curl.exe exit 60", 1)[1][:240]
        disk = script.split("curl.exe exit 23", 1)[1][:280]
        self.assertIn("does not retry a TLS certificate check", tls)
        self.assertIn("one try", tls)
        self.assertNotIn("after 6 attempts", tls)
        self.assertIn("does not retry a write that the disk could not finish", disk)
        self.assertIn("one try", disk)
        self.assertNotIn("after 6 attempts", disk)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_dns_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 85756)


def script_before_dns_retry_wording(script: str) -> str:
    """Restore the installer text from before exit 6 stopped saying one try."""
    start = script.index('if ($curlExit -eq 6) {')
    end = script.index('Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit $curlExit). curl.exe did not retry this failure.', start)
    previous = 'Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit $curlExit). curl.exe did not retry this failure. Windows 10 curl 7.55.1 retries a timeout, a refused connection, and an HTTP 500, 502, 503, or 504 response. It does not retry HTTP 408, 429, 522, or 524. Exit 6 is a name that could not be resolved, and this curl leaves that at one try. Check the network connection and run the same command again. This is not a proxy refusal, a rate limit, or a full disk. The unfinished download was removed. Files that already match are kept. No package was installed."\n'
    return script[:start] + previous + script[end + len(script[end:script.index('\n', end)+1]):]


class DnsHostRetryMessageRecordTests(unittest.TestCase):
    def test_operations_records_the_dns_host_retry_message(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M644（2026-12-30，DNS 失败不再写成只试了一次）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("curl 7.55.1", section)
        self.assertIn("CURLE_COULDNT_RESOLVE_HOST", section)
        self.assertIn("86817", section)
        self.assertIn("88277", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这三句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        dns = script.split("curl.exe exit 6)", 1)[0][-90:]
        self.assertIn("after 6 attempts", dns)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script_before_proxy_and_timeout_retry_wording(script_before_missing_download_file(script))).encode("utf-8")), 86817)


class SearchCardInstallMethodRecordTests(unittest.TestCase):
    def test_operations_records_the_search_card_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M641（2026-12-30，仓库搜索卡片在 PowerShell 之前被截断）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("138", section)
        self.assertIn("241", section)
        self.assertIn("253", section)
        self.assertIn("Windows PowerShell", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ShareCardInstallMethodRecordTests(unittest.TestCase):
    def test_operations_records_the_share_card_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M643（2026-12-30，分享卡说明没写出 PowerShell）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("Windows PowerShell", section)
        self.assertIn("og:description", section)
        self.assertIn("twitter:description", section)
        self.assertIn("c4a4302c08f0", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        card = page.split('property="og:description" content="', 1)[1].split('"', 1)[0]
        twitter = page.split('name="twitter:description" content="', 1)[1].split('"', 1)[0]
        self.assertEqual(card, twitter)
        self.assertIn("一条 Windows PowerShell 命令安装官方包", card)
        self.assertLess(card.index("Windows PowerShell"), 40)



class ReadmeOpeningInstallMethodRecordTests(unittest.TestCase):
    def test_operations_records_the_readme_opening_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M645（2026-12-30，README 首段没写出 Windows PowerShell）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("Windows PowerShell", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        opening = readme.split("[English](README.en.md)", 1)[0]
        opening_en = readme_en.split("[中文](README.md)", 1)[0]
        self.assertIn("一条 Windows PowerShell 命令", opening)
        self.assertLess(opening.index("一条 Windows PowerShell 命令"), 180)
        self.assertIn("One Windows PowerShell command", opening_en)
        self.assertLess(opening_en.index("One Windows PowerShell command"), 320)





class ReleaseUploadRetryRecordTests(unittest.TestCase):
    def test_operations_records_the_release_upload_retry(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M646（2026-12-30，发布上传一次断线就留下 uploading- 名字）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("--retry 5 --retry-all-errors --retry-delay 2", section)
        self.assertIn("uploading-", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        publish = workflow.split("      - name: Publish GitHub Release\n", 1)[1].split("\n      - name:", 1)[0]
        refresh = workflow.split("      - name: Refresh published install script\n", 1)[1].split("      - name: Download and verify installers\n", 1)[0]
        self.assertIn("--retry-all-errors", publish)
        self.assertIn("--retry-all-errors", refresh)



class ReleaseLatestMarkRetryTests(unittest.TestCase):
    def test_publish_retries_marking_latest_after_assets_are_complete(self):
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        publish = workflow.split("      - name: Publish GitHub Release\n", 1)[1].split("\n      - name:", 1)[0]
        ready = publish.index("--require-complete")
        loop = publish.index("foreach ($markAttempt in 1..3)", ready)
        edit = publish.index("gh release edit $env:RELEASE_TAG --prerelease=false --latest", loop)
        sleep = publish.index("Start-Sleep -Seconds (5 * $markAttempt)", edit)
        stop = publish.index("if (-not $marked) { exit 1 }", sleep)
        self.assertLess(ready, loop)
        self.assertLess(loop, edit)
        self.assertLess(edit, sleep)
        self.assertLess(sleep, stop)
        self.assertEqual(publish.count("gh release edit $env:RELEASE_TAG --prerelease=false --latest"), 1)
        self.assertIn("if ($markAttempt -lt 3)", publish[edit:stop])

    def test_operations_records_the_latest_mark_retry(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M694（2026-12-31，标成 latest 一次失败就停在预发布）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("gh release edit", section)
        self.assertIn("3", section)
        self.assertIn("预发布", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)
        architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        publish = architecture.split("## 发布", 1)[1].split("## 定时与失败", 1)[0]
        self.assertIn("标成 latest 的 `gh release edit` 最多试 3 次", publish)


class DownloadStepInstallMethodTests(unittest.TestCase):
    def test_first_screen_step_names_windows_powershell(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        step = page.split('id="step-2-body">', 1)[1].split("</span>", 1)[0]
        self.assertEqual(step, "在 Windows PowerShell 里回车。")
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        chinese = script.split("en: {", 1)[0]
        english = script.split("en: {", 1)[1].split("function t()", 1)[0]
        self.assertIn('step2: "在 Windows PowerShell 里回车。"', chinese)
        self.assertIn('step2: "Press Enter in Windows PowerShell."', english)
        self.assertNotIn('step2: "在 PowerShell 里回车。"', chinese)
        self.assertNotIn('step2: "Press Enter in PowerShell."', english)

    def test_operations_records_the_download_step_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M647（2026-12-30，下载页第二步没写出 Windows PowerShell）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("Windows PowerShell", section)
        self.assertIn("2026-12-29T23:31:50Z", section)
        self.assertIn("53a2772971c2", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ReleaseAssetPickTests(unittest.TestCase):
    def test_operations_records_the_asset_name_not_the_first_row(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M651（2026-12-30，Release 说明把主包说成 Assets 第一行）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("uploading-", section)
        self.assertIn("0cea357157dd", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ShareImageInstallMethodTests(unittest.TestCase):
    def test_operations_records_the_share_image_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M649（2026-12-30，分享图没写出 Windows PowerShell）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("og.png", section)
        self.assertIn("一条 Windows PowerShell 命令", section)
        self.assertIn("2026-12-29T23:52:25Z", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ScriptRefreshUploadRetryTests(unittest.TestCase):
    def test_script_refresh_retries_a_dropped_connection_before_the_rename(self):
        """One HTTP 500 must not be the only try for the script refresh.

        A same-version probe uploads Install-Muse.ps1 under an uploading-
        name, then renames it. curl --retry-all-errors repeats that response.
        The workflow posts to https://uploads.github.com, so this stand-in is
        cleartext and does not send the install script.
        """
        curl = shutil.which("curl")
        if curl is None:
            self.skipTest("curl is not installed")
        workflow = (ROOT / ".github" / "workflows" / "mirror.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Refresh published install script\n", 1)[1].split("      - name: Download and verify installers\n", 1)[0]
        curl_at = step.index("curl.exe --fail-with-body")
        command = step[curl_at:step.index("($uploadRoot", curl_at)]
        self.assertIn("--retry 5 --retry-all-errors --retry-delay 2", command)
        self.assertNotIn("--location", command)
        self.assertIn("foreach ($uploadAttempt in 1..3)", step)
        self.assertLess(step.index("foreach ($uploadAttempt in 1..3)"), curl_at)
        self.assertLess(curl_at, step.index("if ($uploadExit -ne 0) { exit $uploadExit }"))
        self.assertLess(
            step.index("Remove-Item -LiteralPath $createdFile -Force"),
            curl_at,
        )

        class RetryHandler(BaseHTTPRequestHandler):
            calls = 0

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                RetryHandler.calls += 1
                if RetryHandler.calls == 1:
                    self.send_response(500)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = b'{"state":"uploaded","size":3}'
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), RetryHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as temp_dir:
            payload = Path(temp_dir) / "payload.bin"
            body = Path(temp_dir) / "body.json"
            payload.write_bytes(b"abc")
            completed = subprocess.run(
                [
                    curl,
                    "--fail-with-body",
                    "--silent",
                    "--show-error",
                    "--request",
                    "POST",
                    "--retry",
                    "5",
                    "--retry-all-errors",
                    "--retry-delay",
                    "0",
                    "--output",
                    str(body),
                    "--write-out",
                    "%{http_code}",
                    "--data-binary",
                    f"@{payload}",
                    f"http://127.0.0.1:{port}/upload?name=uploading-script",
                ],
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertEqual(completed.stdout, "201")
            self.assertEqual(body.read_bytes(), b'{"state":"uploaded","size":3}')
            self.assertGreaterEqual(RetryHandler.calls, 2)

    def test_operations_records_the_script_refresh_upload_retry(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M648（2026-12-30，脚本刷新一次断线就留下 uploading- 名字）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("--retry 5 --retry-all-errors --retry-delay 2", section)
        self.assertIn("uploading-", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)



def script_before_proxy_and_timeout_retry_wording(script: str) -> str:
    """Restore the installer text from before exit 5 and 28 stopped saying one try."""
    old = (
        'Stop-Install -Code 30 -Message "Could not download $FileName after 6 attempts (curl.exe exit $curlExit). '
        'Windows 10 curl 7.55.1 retries a proxy name it could not resolve and a transfer that timed out. '
        'Exit 5 means it could not resolve the proxy name, and exit 28 means the whole operation timed out. '
        'curl.exe already retried this failure. Check the network connection and run the same command again. '
        'This is not a proxy refusal, a rate limit, or a full disk. The unfinished download was removed. '
        'Files that already match are kept. No package was installed."'
    )
    previous = (
        'Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit $curlExit). '
        'Windows 10 curl 7.55.1 retries a name that could not be resolved and a connection that timed out. '
        'Exit 5 means it could not talk to the proxy, and exit 28 means the whole operation timed out. '
        'This curl leaves those at one try. Check the network connection and run the same command again. '
        'This is not a proxy refusal, a rate limit, or a full disk. The unfinished download was removed. '
        'Files that already match are kept. No package was installed."'
    )
    if old not in script:
        raise AssertionError("current exit 5 and 28 message is missing")
    return script.replace(old, previous, 1)


class ProxyAndTimeoutRetryMessageRecordTests(unittest.TestCase):
    def test_operations_records_the_proxy_and_timeout_retry_message(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M653（2026-12-30，代理名和整次超时不再写成只试了一次）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("curl 7.55.1", section)
        self.assertIn("CURLE_COULDNT_RESOLVE_PROXY", section)
        self.assertIn("CURLE_OPERATION_TIMEDOUT", section)
        self.assertIn("86841", section)
        self.assertIn("88301", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step(script_before_missing_download_file((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")))
        message = script.split("curl.exe exit $curlExit). Windows 10 curl 7.55.1 retries a proxy name", 1)[0][-80:]
        self.assertIn("after 6 attempts", message)
        self.assertIn("already retried this failure", script)
        self.assertNotIn("leaves those at one try", script)
        self.assertEqual(len(script_before_checksum_mismatch_removal(script).encode("utf-8")), 86841)



class ChecksumMismatchRemovesThatFileTests(unittest.TestCase):
    def test_operations_records_the_checksum_mismatch_removal(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M654（2026-12-30，校验对不上的那一份会删掉）", 1)[1].split("## M655", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("87557", section)
        self.assertIn("89023", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_save_fallback_next_step((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        mismatch = script.split("if ($actualHash -ne $expectedHash)", 1)[1].split("Write-Host \"  OK  $fileName\"", 1)[0]
        self.assertIn("Remove-Item -LiteralPath $filePath -Force", mismatch)
        self.assertIn("That file was removed.", mismatch)
        self.assertIn("That file is still in this folder because it could not be removed.", mismatch)
        self.assertLess(mismatch.index("Remove-Item -LiteralPath $filePath"), mismatch.index("That file was removed."))
        self.assertNotIn("Delete that file, download it again, and run this script again.", mismatch)
        self.assertEqual(len(script_before_missing_download_file(script).encode("utf-8")), 87557)




def script_before_trailing_dot_checksum_name(script: str | bytes) -> str | bytes:
    """Restore the installer from before a trailing dot stopped at exit 41."""
    if isinstance(script, bytes):
        return script_before_trailing_dot_checksum_name(script.decode("utf-8")).encode("utf-8")
    script = script_before_other_tag_status_certificate(script)
    comment = (
        "        # Windows drops a trailing dot before the hash. \"package.\" then names\n"
        "        # \"package\", and a mismatch removes that other file. Stop first.\n"
    )
    guard = " -or $fileName.EndsWith('.')"
    if script.count(comment) == 0 and script.count(guard) == 0:
        return script
    if script.count(comment) != 2 or script.count(guard) != 2:
        raise AssertionError("current trailing-dot checksum guard is missing")
    return script.replace(comment, "").replace(guard, "")


def script_before_checksum_list_folder_stop(script: str | bytes) -> str | bytes:
    """Restore the installer from before a checksum folder stopped at exit 40."""
    if isinstance(script, bytes):
        return script_before_checksum_list_folder_stop(script.decode("utf-8")).encode("utf-8")
    script = script_before_trailing_dot_checksum_name(script)
    marker = "\n    # Get-Content throws exit 1 when this name is a directory."
    if marker not in script:
        return script
    start = script.index(marker)
    end = script.index("\n    Write-Host 'Verifying package checksums...' -ForegroundColor Cyan\n", start)
    return script[:start] + script[end:]


def script_before_missing_download_file(script: str | bytes) -> str | bytes:
    """Restore the installer from before a vanished download stopped at exit 32."""
    if isinstance(script, bytes):
        return script_before_missing_download_file(script.decode("utf-8")).encode("utf-8")
    script = script_before_download_target_guard(script)
    start = script.index("        if (-not (Test-Path -LiteralPath $partPath -PathType Leaf))")
    end = script.index("        $downloaded = Get-Item -LiteralPath $partPath", start)
    return script[:start] + script[end:]


def script_before_download_target_guard(script: str | bytes) -> str | bytes:
    """Restore the installer from before a link or folder stopped a download."""
    if isinstance(script, bytes):
        return script_before_download_target_guard(script.decode("utf-8")).encode("utf-8")
    script = script_before_checksum_list_folder_stop(script)
    marker = "\nfunction Test-DownloadTargetStaysInFolder {"
    if marker not in script:
        return script
    start = script.index(marker)
    end = script.index("function Save-ReleaseFile {", start)
    script = script[:start] + script[end:]
    call = "    Test-DownloadTargetStaysInFolder -FileName $FileName -TargetPath $TargetPath\n"
    comment = (
        "    # The destination check also runs before the download, so a link is not fetched first.\n"
    )
    if script.count(call) != 2 or script.count(comment) != 1:
        raise AssertionError("current download target guard is missing")
    return script.replace(comment, "", 1).replace(call, "", 2)


def script_before_save_fallback_next_step(script: str | bytes) -> str | bytes:
    """Restore the installer text from before an unclassified save named a folder."""
    if isinstance(script, bytes):
        return script_before_save_fallback_next_step(script.decode("utf-8")).encode("utf-8")
    script = script.replace(
        "Download that file into this same folder, then run it again. No package was installed.",
        "Download that file into the same folder as this script, then run it again. No package was installed.",
        1,
    )
    old = (
        'Stop-Install -Code 35 -Message "Could not save $FileName into this folder. '
        'Pick a folder you can write, or add -Destination and name that folder, then run the same command again. '
        'No package was installed. Windows reported: $reason"'
    )
    previous = (
        'Stop-Install -Code 35 -Message "Could not save $FileName into this folder. '
        'No package was installed. Windows reported: $reason"'
    )
    if script.count(old) != 2:
        raise AssertionError("current save fallback is missing")
    return script.replace(old, previous)


class SaveFallbackNamesAFolderTests(unittest.TestCase):
    def test_unclassified_save_names_a_writable_folder(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Move-Item {
    param(
        [string]$LiteralPath,
        [string]$Destination,
        [switch]$Force
    )
    throw "Could not move the downloaded file. The device is not ready."
}
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $OutFile -Value 'checksum-new' -Encoding ascii
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M656_SCRIPT -Online -ReleaseTag muse-app-9.9.9.9 -VerifyOnly -Destination $env:M656_ROOT
"""
            env = os.environ.copy()
            env["M656_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M656_ROOT"] = str(folder)
            saved = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            saved_text = saved.stdout + saved.stderr
            self.assertEqual(saved.returncode, 35, saved_text)
            self.assertIn("Pick a folder you can write, or add -Destination and name that folder", saved_text)
            self.assertIn("then run the same command again", saved_text)
            self.assertIn("The device is not ready.", saved_text)
            self.assertNotIn("because this folder refused the write", saved_text)
            self.assertNotIn("because the disk is full", saved_text)
            self.assertNotIn("path is too long", saved_text)
            self.assertNotIn("another program has that file open", saved_text)
            self.assertNotIn("Verifying package checksums", saved_text)
            self.assertEqual(list(folder.iterdir()), [])

    def test_operations_records_the_save_fallback_next_step(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M656（2026-12-30，保存失败的兜底红字没说下一步）", 1)[1].split("## M657", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("87751", section)
        self.assertIn("89217", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一句", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = script_before_download_target_guard((ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8"))
        self.assertEqual(script.count("Pick a folder you can write, or add -Destination and name that folder, then run the same command again."), 2)
        self.assertEqual(script.count("Could not save $FileName into this folder. No package was installed."), 0)
        self.assertEqual(len(script_before_missing_download_file(script).encode("utf-8")), 87751)
        self.assertEqual(len(script_before_save_fallback_next_step(script_before_missing_download_file(script)).encode("utf-8")), 87557)



class MissingDownloadFileTests(unittest.TestCase):
    def test_download_that_leaves_no_file_stops_at_exit_32(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "SHA256SUMS-windows.txt").write_text("already here\n", encoding="utf-8")
            runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $OutFile -Value 'gone' -Encoding ascii
    Remove-Item -LiteralPath $OutFile -Force
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M693_SCRIPT -Online -VerifyOnly -Destination $env:M693_ROOT
"""
            env = os.environ.copy()
            env["M693_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M693_ROOT"] = str(folder)
            completed = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            output = completed.stdout + completed.stderr
            self.assertEqual(completed.returncode, 32, output)
            self.assertIn("did not produce a file", output)
            self.assertIn("The unfinished download was removed.", output)
            self.assertIn("Run the same command again.", output)
            self.assertIn("Files that already match are kept.", output)
            self.assertNotIn("Cannot find path", output)
            self.assertNotIn("Verifying package checksums", output)
            self.assertEqual((folder / "SHA256SUMS-windows.txt").read_text(encoding="utf-8"), "already here\n")

    def test_operations_records_the_missing_download_file(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M693（2026-12-31，下载没留下文件时不再以退出码 1 抛出）", 1)[1].split("## M685", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("88046", section)
        self.assertIn("89515", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一处", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(len(script_before_download_target_guard(script).encode("utf-8")), 88046)
        self.assertEqual(len(script_before_missing_download_file(script_before_download_target_guard(script)).encode("utf-8")), 87751)




class DownloadTargetStaysInFolderTests(unittest.TestCase):
    def test_link_or_folder_stops_before_download_and_leaves_the_target(self):
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("pwsh is not on PATH")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "secret.txt"
            secret.write_text("SECRET-KEEP\n", encoding="utf-8")
            folder = root / "dest"
            folder.mkdir()
            link = folder / "SHA256SUMS-windows.txt"
            link.symlink_to(secret)
            runner = r"""
$ErrorActionPreference = 'Stop'
Set-Item -Path Env:PROCESSOR_ARCHITECTURE -Value 'AMD64'
Set-Item -Path Env:PROCESSOR_ARCHITEW6432 -Value ''
function global:Get-Command {
    param([Parameter(Position = 0)][string]$Name)
    if ($Name -eq 'curl.exe') { return $null }
    return Microsoft.PowerShell.Core\Get-Command @PSBoundParameters
}
function global:Invoke-WebRequest {
    param($Uri, $OutFile)
    Set-Content -LiteralPath $OutFile -Value 'DOWNLOADED-BODY' -Encoding ascii
}
function global:Get-PSDrive { param([string]$Name) return $null }
& $env:M745_SCRIPT -Online -ReleaseTag muse-app-9.9.9.9 -VerifyOnly -Destination $env:M745_ROOT
"""
            env = os.environ.copy()
            env["M745_SCRIPT"] = str(ROOT / "scripts" / "install-windows.ps1")
            env["M745_ROOT"] = str(folder)
            linked = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            linked_text = linked.stdout + linked.stderr
            self.assertEqual(linked.returncode, 39, linked_text)
            self.assertIn("is a folder, link, or junction, not the downloaded file", linked_text)
            self.assertIn("It was left unchanged, including anything it points at.", linked_text)
            self.assertIn("Move that name aside, then run the same command again.", linked_text)
            self.assertIn("Nothing was downloaded over it, and no package was installed.", linked_text)
            self.assertNotIn("Verifying package checksums", linked_text)
            self.assertEqual(secret.read_text(encoding="utf-8"), "SECRET-KEEP\n")
            self.assertTrue(link.is_symlink())

            planted = root / "folder-name"
            planted.mkdir()
            planted_name = planted / "SHA256SUMS-windows.txt"
            planted_name.mkdir()
            marker = planted_name / "keep.txt"
            marker.write_text("FOLDER-KEEP\n", encoding="utf-8")
            env["M745_ROOT"] = str(planted)
            directory = subprocess.run(
                [pwsh, "-NoProfile", "-Command", runner],
                env=env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            directory_text = directory.stdout + directory.stderr
            self.assertEqual(directory.returncode, 39, directory_text)
            self.assertIn("SHA256SUMS-windows.txt in this folder is a folder, link, or junction", directory_text)
            self.assertEqual(marker.read_text(encoding="utf-8"), "FOLDER-KEEP\n")
            self.assertTrue(planted_name.is_dir())

    def test_operations_records_the_download_target_guard(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M745（2026-12-31，下载目标是链接或文件夹时先停）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("89208", section)
        self.assertIn("90700", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一处", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(script.count("Stop-Install -Code 39"), 1)
        self.assertEqual(script.count("function Test-DownloadTargetStaysInFolder"), 1)
        self.assertEqual(len(script_before_checksum_list_folder_stop(script).encode("utf-8")), 89208)
        self.assertEqual(len(script_before_download_target_guard(script).encode("utf-8")), 88046)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertEqual(readme.count("39 是要保存的名字在这个文件夹里是文件夹、链接或联接"), 1)
        self.assertEqual(readme_en.count("39 is a name in this folder that is a folder, link, or junction"), 1)
        self.assertIn("| 39 | 要保存的名字是文件夹、链接或联接 |", table)



class ChecksumListFolderStopTests(unittest.TestCase):
    def test_operations_records_the_checksum_list_folder_stop(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M750（2026-12-31，校验清单这个名字是文件夹时先停）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T17:27:11Z", section)
        self.assertIn("仓库 `scripts/install-windows.ps1` 改了这一处", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(script.count("SHA256SUMS-windows.txt in this folder is a folder, not the checksum file."), 1)
        self.assertEqual(len(script_before_trailing_dot_checksum_name(script).encode("utf-8")), 89828)
        self.assertEqual(len(script_before_checksum_list_folder_stop(script).encode("utf-8")), 89208)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertEqual(readme.count("40 也是 `SHA256SUMS-windows.txt` 这个名字本身是文件夹"), 1)
        self.assertEqual(readme_en.count("40 is also `SHA256SUMS-windows.txt` when that name is a folder"), 1)
        self.assertIn("| 40 | 校验行格式不对，或 `SHA256SUMS-windows.txt` 这个名字是文件夹 |", table)


class ReleaseNotesWildcardParityTests(unittest.TestCase):
    def test_operations_records_the_chinese_wildcard_gap(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M655（2026-12-30，中文核对段没写不要用通配符）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("227714195", section)
        self.assertIn("这一轮没有改安装脚本", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)



class ReadmeLiveSignerExitTests(unittest.TestCase):
    def test_exit_46_names_a_live_signer_that_is_not_marketplace_ca(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        chinese = readme.split("- 46 是", 1)[1].split("\n- ", 1)[0]
        english = readme_en.split("- 46 is", 1)[1].split("\n- ", 1)[0]
        self.assertIn("现场签发者不是 Microsoft Marketplace CA", chinese)
        self.assertIn("a live signer that is not Microsoft Marketplace CA", english)
        operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        table = operations.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("现场签发者不是 Microsoft Marketplace CA", table.split("| 46 |", 1)[1].split("|", 1)[0])
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(script.count("The Authenticode signer for"), 1)
        self.assertEqual(len(script_before_trailing_dot_checksum_name(script).encode("utf-8")), 89828)

    def test_operations_records_the_live_signer_exit(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M752（2026-12-31，退出码 46 补上现场签发者）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T17:57:55Z", section)
        self.assertIn("The Authenticode signer for", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)



class StructuredDataLanguageUrlTests(unittest.TestCase):
    def test_operations_records_the_structured_data_language_url(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M769（2027-01-01，英文 JSON-LD 地址仍指向中文页）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("SoftwareApplication.url", section)
        self.assertIn("403524aeeef3", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class StructuredVersionKeepsLanguageUrlTests(unittest.TestCase):
    def test_operations_records_the_structured_version_language_url(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M777（2027-01-01，读到版本后英文 JSON-LD 地址又指回中文页）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("setStructuredVersion", section)
        self.assertIn("29806c3729dc", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        rewrite = script.split("function setStructuredVersion", 1)[1].split("function applyLanguage", 1)[0]
        self.assertLess(rewrite.index("data.url = lang === \"en\""), rewrite.index("JSON.stringify"))

    def test_operations_records_the_reduced_motion_replay_read(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M778（2027-01-01，减少动态时版本重放不再读空宿主）", 1)[1]
        self.assertIn("2027-01-01T00:01:23Z", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("digit__num", section)
        self.assertIn("de68bf9cf046", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertNotIn("closes #", section)


if __name__ == "__main__":
    unittest.main()


class SocialImageAltInstallMethodTests(unittest.TestCase):
    def test_social_image_alt_names_windows_powershell(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        alts = [line for line in page.splitlines() if "image:alt" in line]
        self.assertEqual(len(alts), 2)
        for line in alts:
            self.assertIn("One Windows PowerShell command installs the official package.", line)
            self.assertIn("一条 Windows PowerShell 命令。", line)
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        chinese = script.split("en: {", 1)[0]
        english = script.split("en: {", 1)[1].split("function t()", 1)[0]
        self.assertIn("一条 Windows PowerShell 命令。", chinese.split("imageAlt:", 1)[1].split("\n", 1)[0])
        english_alt = english.split("imageAlt:", 1)[1].split("\n", 1)[0]
        self.assertIn("One Windows PowerShell command installs the official package.", english_alt)
        self.assertNotIn("非官方镜像", english_alt)

    def test_operations_records_the_social_image_alt_install_method(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M657（2026-12-30，分享图替代文字没写出 Windows PowerShell）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("og:image:alt", section)
        self.assertIn("twitter:image:alt", section)
        self.assertIn("c4e6d1b96a79", section)
        self.assertIn("2026-12-30T06:25:11Z", section)
        self.assertIn("分享图这一轮没有动安装脚本", section)
        self.assertNotIn("安装脚本没有改", section)
        self.assertNotIn("仓库里的安装脚本这一轮没有动", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)



class MissingPageFragmentLanguageTests(unittest.TestCase):
    def test_operations_records_the_missing_page_fragment_language(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M726（2026-12-31，英文 404 锚点的标题和按钮仍是中文）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("HTTP 403", section)
        self.assertIn("missing-lang-en", section)
        self.assertIn("Page not found", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("`web/app.js` 没有改", section)
        self.assertIn("已发布资产没有改", section)
        self.assertNotIn("closes #", section)
        page = (ROOT / "web" / "404.html").read_text(encoding="utf-8")
        self.assertIn('anchorName === "missing-lang-en"', page.split('id="missing-page"', 1)[1])


class ReadmeStartMenuRegistrationTests(unittest.TestCase):
    def test_download_steps_name_the_start_menu_copy_from_this_registration(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        install = readme.split("## 下载与安装", 1)[1].split("## 校验安装包", 1)[0]
        install_en = readme_en.split("## Download and install", 1)[1].split("## Verifying the packages", 1)[0]
        self.assertIn(
            "开始菜单里能看到的 Muse，就是这次登记能打开的那一份。",
            install,
        )
        self.assertIn(
            "Muse in the Start menu is what that registration can see.",
            install_en,
        )

    def test_operations_records_the_start_menu_registration_sentence(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M748（2026-12-31，中文下载步骤补上开始菜单能打开的就是这次登记）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("true", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("中文 README 补上这一句", section)
        self.assertIn("英文 README 没有改", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ReleaseNotesLiveSignerExitTests(unittest.TestCase):
    def test_exit_46_names_a_live_signer_in_release_notes(self):
        source = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        notes = source.split("def render_release_notes", 1)[1].split("\ndef ", 1)[0]
        chinese = notes.split("46 是", 1)[1].split("；44", 1)[0]
        english = notes.split("46 is", 1)[1].split("; 44", 1)[0]
        self.assertIn("现场签发者不是 Microsoft Marketplace CA", chinese)
        self.assertIn("a live signer that is not Microsoft Marketplace CA", english)
        self.assertEqual(notes.count("现场签发者不是 Microsoft Marketplace CA"), 1)
        self.assertEqual(notes.count("a live signer that is not Microsoft Marketplace CA"), 1)

    def test_operations_records_the_release_notes_live_signer(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M759（2027-01-01，发布说明的退出码 46 补上现场签发者）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T19:40:00Z", section)
        self.assertIn("The Authenticode signer for", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ReleaseNotesChecksumNameExitTests(unittest.TestCase):
    def test_exit_41_names_a_checksum_name_that_starts_or_ends_with_a_dot(self):
        source = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        notes = source.split("def render_release_notes", 1)[1].split("\ndef ", 1)[0]
        chinese = notes.split("41 是", 1)[1].split("；42", 1)[0]
        english = notes.split("41 is", 1)[1].split("; 42", 1)[0]
        self.assertIn("或以 `.` 开头、以 `.` 结尾", chinese)
        self.assertIn("or a name that starts or ends with `.`", english)
        self.assertEqual(notes.count("或以 `.` 开头、以 `.` 结尾"), 2)
        self.assertEqual(notes.count("starts or ends with"), 2)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(script.count("EndsWith('.')"), 2)

    def test_operations_records_the_checksum_name_exit_in_release_notes(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M767（2027-01-01，发布说明的退出码 41 补上点开头和点结尾）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T21:24:00Z", section)
        self.assertIn("Checksum entry is not a plain file name", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)


class ReadmeDownloadParagraphGapTests(unittest.TestCase):
    def test_download_steps_keep_one_blank_line_before_account_registration(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        install = readme.split("## 下载与安装", 1)[1].split("## 校验安装包", 1)[0]
        install_en = readme_en.split("## Download and install", 1)[1].split("## Verifying the packages", 1)[0]
        self.assertIn("这台电脑上已经装好的那一份不会改。\n\n普通窗口只登记当前 Windows 账户", install)
        self.assertNotIn("这台电脑上已经装好的那一份不会改。\n\n\n普通窗口只登记当前 Windows 账户", install)
        self.assertIn(
            "The copy already on this PC was left unchanged.\n\nA normal window installs for this Windows account only.",
            install_en,
        )
        self.assertNotIn(
            "The copy already on this PC was left unchanged.\n\n\nA normal window installs for this Windows account only.",
            install_en,
        )

class RepositoryNameErrorPathTests(unittest.TestCase):
    def test_release_notes_name_the_repository_red_text(self):
        source = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        notes = source.split("def render_release_notes", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("-Repository` 加仓库名再加 `is not owner/name", notes)
        self.assertIn("`-Repository`, the repository name, then `is not owner/name`", notes)
        self.assertNotIn("Repository must look like owner/name", notes)
        self.assertEqual(notes.count("-Repository` 加仓库名再加 `is not owner/name"), 1)
        self.assertEqual(notes.count("the repository name, then `is not owner/name`"), 1)

    def test_operations_records_the_repository_name_error_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M765（2027-01-01，发布说明的仓库名红字跟上脚本）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T20:54:52Z", section)
        self.assertIn("is not owner/name", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)



    def test_operations_records_the_other_tag_status(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M773（2027-01-01，查标签的其他 HTTP 状态写出不要关证书检查）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T22:36:56Z", section)
        self.assertIn("退出码 24", section)
        self.assertIn("Do not turn certificate checking off", section)
        self.assertIn("HTTP 500", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        message = script.split("Stop-Install -Code 24 -Message", 1)[1].split("\n", 1)[0]
        self.assertIn("Do not turn certificate checking off.", message)
        source = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        notes = source.split("def render_release_notes", 1)[1].split("\ndef ", 1)[0]
        self.assertEqual(notes.count("HTTP 500 这类其他状态、退出码 24"), 1)
        self.assertEqual(notes.count("Another status such as HTTP 500 is exit code 24"), 1)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("退出码是 24", readme)
        self.assertIn("exit code 24", readme_en)


    def test_operations_exit_42_names_zero_bytes_and_a_folder(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M775（2027-01-01，退出码 42 补上 0 字节和同名文件夹）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2026-12-31T23:12:15Z", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("| 42 | 清单点名的文件缺失、是 0 字节，或这个名字是文件夹 |", table)
        self.assertNotIn("| 42 | 清单点名的文件缺失 |", table)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(script.count("Stop-Install -Code 42"), 3)
        self.assertIn("File listed in SHA256SUMS-windows.txt is 0 bytes", script)
        self.assertIn("that name is a folder in this directory, not the package file", script)

class BlockedDownloadKeyboardTests(unittest.TestCase):
    def test_blocked_download_enter_does_not_follow_hash(self):
        page = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        bind = page.split('mainButton.dataset.bound = "1";', 1)[1].split('var command = byId("install-command");', 1)[0]
        keydown = bind.split('addEventListener("keydown"', 1)[1].split('addEventListener("click"', 1)[0]
        self.assertIn('key !== "Enter" && key !== " "', keydown)
        self.assertIn('mainButton.getAttribute("href") === "#"', keydown)
        self.assertIn("event.preventDefault()", keydown)
        self.assertLess(bind.index('addEventListener("keydown"'), bind.index('addEventListener("click"'))

    def test_operations_records_the_blocked_download_keyboard(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M768（2027-01-01，禁用下载钮的回车不再跳到页顶）", 1)[1]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("aria-disabled", section)
        self.assertIn("安装脚本没有改", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertNotIn("closes #", section)


class UnreadableTagStatusPathTests(unittest.TestCase):
    def test_operations_records_the_unreadable_tag_status_path(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M780（2027-01-01，退出码 20 读失败时不再写出本机路径）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2027-01-01T02:33:51Z", section)
        self.assertIn("Could not read the GitHub response", section)
        self.assertIn("Hide-LocalPath", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        self.assertIn("| 20 | 查标签时连不上 GitHub，或读到的状态不是三位数字 |", table)
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        message = script.split("Could not read the GitHub response for -ReleaseTag", 1)[0]
        self.assertIn("$status = Hide-LocalPath -Text $status", message.split("if ($status -notmatch")[1])
        source = (ROOT / "scripts" / "mirror_windows.py").read_text(encoding="utf-8")
        notes = source.split("def render_release_notes", 1)[1].split("\ndef ", 1)[0]
        self.assertEqual(notes.count("Could not read the GitHub response"), 2)
        self.assertEqual(notes.count("这一句不写本机路径。"), 1)
        self.assertEqual(notes.count("That line does not include a local path."), 1)


class Exit46NextStepTests(unittest.TestCase):
    def test_readme_splits_exit_46_next_steps(self):
        chinese = (ROOT / "README.md").read_text(encoding="utf-8")
        english = (ROOT / "README.en.md").read_text(encoding="utf-8")
        chinese_line = [line for line in chinese.splitlines() if line.startswith("- 46 是")]
        english_line = [line for line in english.splitlines() if line.startswith("- 46 is")]
        self.assertEqual(len(chinese_line), 1)
        self.assertEqual(len(english_line), 1)
        self.assertIn("没有 Get-AuthenticodeSignature 时，下一步是改在 Windows PowerShell 里跑", chinese_line[0])
        self.assertIn("这个命令报错时，下一步是再跑同一条命令", chinese_line[0])
        self.assertIn("No Get-AuthenticodeSignature means run the same command in Windows PowerShell", english_line[0])
        self.assertIn("That command failing means run the same command again", english_line[0])
        self.assertNotIn("都会停，不安装。下一步是重新下载这一份和 release-manifest.json。", chinese_line[0])
        self.assertNotIn("The next step is to download that file and release-manifest.json again.", english_line[0])
        script = (ROOT / "scripts" / "install-windows.ps1").read_text(encoding="utf-8")
        self.assertIn("Run this command in Windows PowerShell, where that command exists.", script)
        self.assertIn("Run the same command again. Do not turn certificate checking off.", script)
        self.assertIn("Download that file and release-manifest.json again", script)

    def test_operations_records_the_exit_46_next_steps(self):
        text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
        section = text.split("## M782（2027-01-01，退出码 46 的下一步按红字分开）", 1)[1].split("\n## ", 1)[0]
        self.assertIn("7.19.0.0", section)
        self.assertIn("shouldRelease", section)
        self.assertIn("false", section)
        self.assertIn("muse-app-7.19.0.0", section)
        self.assertIn("2027-01-01T03:00:39Z", section)
        self.assertIn("脚本不是这样", section)
        self.assertIn("已发布的 `Install-Muse.ps1` 没有改", section)
        self.assertIn("免责声明原文没有改", section)
        self.assertIn("样式没有改", section)
        self.assertIn("workflow 没有改", section)
        self.assertNotIn("closes #", section)
        table = text.split("## 安装脚本退出码", 1)[1].split("## ", 1)[0]
        row = [line for line in table.splitlines() if line.startswith("| 46 |")]
        self.assertEqual(len(row), 1)
        self.assertIn("没有这条命令时改在 Windows PowerShell 里跑", row[0])
        self.assertIn("命令报错时再跑同一条命令", row[0])
        self.assertNotIn("不安装。重新下载这一份和 release-manifest.json。", row[0])
