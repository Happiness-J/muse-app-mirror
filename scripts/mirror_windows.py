#!/usr/bin/env python3
"""Download and verify the official Muse Windows packages, then build release metadata."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from probe_release import (
    DEFAULT_PACKAGE_IDENTITY,
    DEFAULT_PRODUCT_ID,
    ROOT,
    configure_stdio,
    parse_bool,
    read_bounded,
    require_package_version,
    resolve_store_packages,
    utc_now,
)

PROJECT_NAME = "muse-app-mirror"
PRODUCT_NAME = "Muse"
PUBLISHER = "Meta"
DEFAULT_PACKAGE_FAMILY_NAME = "Facebook.Muse_8xx8rvfyw5nnt"
OFFICIAL_SITE = "https://ai.meta.com/muse/"
STORE_URL_PREFIX = "https://apps.microsoft.com/detail/"
INSTALL_SCRIPT_NAME = "Install-Muse.ps1"
SCHEMA_PATH = ROOT / "schemas" / "release-manifest.schema.json"

SIGNATURE_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$sig = Get-AuthenticodeSignature -LiteralPath $env:MUSE_SIGNATURE_PATH
$cert = $sig.SignerCertificate
[pscustomobject]@{
  status = [string]$sig.Status
  statusMessage = [string]$sig.StatusMessage
  signerSubject = if ($cert) { [string]$cert.Subject } else { $null }
  signerIssuer = if ($cert) { [string]$cert.Issuer } else { $null }
  signerThumbprint = if ($cert) { [string]$cert.Thumbprint } else { $null }
  signerNotBefore = if ($cert) { $cert.NotBefore.ToUniversalTime().ToString('o') } else { $null }
  signerNotAfter = if ($cert) { $cert.NotAfter.ToUniversalTime().ToString('o') } else { $null }
  timeStamperSubject = if ($sig.TimeStamperCertificate) { [string]$sig.TimeStamperCertificate.Subject } else { $null }
} | ConvertTo-Json -Compress
"""


PACKAGE_PUBLISHER_ID_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"


def package_publisher_id(publisher: str) -> str:
    """Return the 13-character publisher id used in a package family name.

    Windows hashes the publisher string as UTF-16LE and keeps the first 8
    bytes of SHA-256. A trailing zero bit makes 65 bits, encoded as 13
    characters from the package-name alphabet. The mirror does not reimplement
    the rest of package identity. This id is only the publisher field that sits
    between the last two underscores of a package moniker.
    """
    digest = hashlib.sha256(publisher.encode("utf-16le")).digest()[:8]
    bits = "".join(f"{byte:08b}" for byte in digest)
    padded = bits + "0"
    return "".join(
        PACKAGE_PUBLISHER_ID_ALPHABET[int(padded[index:index + 5], 2)]
        for index in range(0, 65, 5)
    )


def package_moniker_publisher_id(package_moniker: str) -> str:
    """Return the publisher id from Name_Version_Arch_ResourceId_PublisherId."""
    parts = str(package_moniker).split("_")
    if len(parts) < 5 or not parts[4]:
        raise ValueError(f"package moniker has no publisher id: {package_moniker}")
    return parts[4]


def version_tuple(value: str) -> tuple[int, ...]:
    """Compare dotted numeric versions the way the installer does.

    Missing segments are zero, and the result is always four parts.
    2.7 is older than 2.7.2.0, while 2.8, 2.8.0, and 2.8.0.0 are the same.
    """
    text = str(value).strip()
    if not text:
        raise ValueError("version is empty")
    parts: list[int] = []
    for part in text.split("."):
        if not part.isdigit():
            raise ValueError(f"version {value!r} is not dotted decimal")
        parts.append(int(part))
    if len(parts) > 4:
        raise ValueError(f"version {value!r} has more than four parts")
    parts.extend([0] * (4 - len(parts)))
    return tuple(parts)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def base64_sha256_to_hex(value: str) -> str:
    raw = base64.b64decode(value)
    if len(raw) != 32:
        raise ValueError(f"expected a 32-byte SHA-256 digest, got {len(raw)} bytes")
    return raw.hex()


# Idle seconds between body reads, not a cap on the whole package.
# A stuck socket fails this wait. A slow link that keeps sending does not.
DOWNLOAD_TIMEOUT_SECONDS = 120
_REAL_URLOPEN = urllib.request.urlopen
DOWNLOAD_ATTEMPTS = 3
SIGNATURE_TIMEOUT_SECONDS = 60


def report_download(message: str, stream=None) -> None:
    """Progress must not fail a finished download on a legacy console encoding."""
    target = stream or sys.stdout
    try:
        print(message, file=target, flush=True)
    except UnicodeEncodeError:
        encoding = getattr(target, "encoding", None) or "ascii"
        safe = message.encode(encoding, errors="replace").decode(encoding, errors="replace")
        print(safe, file=target, flush=True)


def package_download_host(url: str) -> str:
    """Return the store host, or raise before any byte is requested.

    FE3 FileUrl values are http://*.dl.delivery.mp.microsoft.com with no port,
    no userinfo, and an ASCII name. That host's certificate does not match, so
    the scheme stays http. https on the same host is still accepted. A name
    that only shares the suffix, an IDN label, a userinfo, or another port is
    not this host. Tests may pass a local stand-in; the network open refuses
    every host that is not the store.
    """
    parsed = urllib.parse.urlsplit(url)
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"refusing a download URL with userinfo: {url}")
    host = parsed.hostname
    if not host:
        raise ValueError(f"refusing a download URL outside the Microsoft Store package host: {url}")
    try:
        host.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError(f"refusing a download URL with a non-ASCII host: {url}") from None
    host = host.lower().rstrip(".")
    if not host or ".." in host:
        raise ValueError(f"refusing a download URL outside the Microsoft Store package host: {url}")
    labels = host.split(".")
    for label in labels:
        if (
            not label
            or not label.isascii()
            or label.startswith("xn--")
            or label.startswith("-")
            or label.endswith("-")
            or not all(character.isalnum() or character == "-" for character in label)
            or all(character.isdigit() for character in label)
        ):
            raise ValueError(f"refusing a download URL with an IDN host: {url}")
    default_port = {"http": 80, "https": 443}.get(parsed.scheme)
    if default_port is None or (parsed.port is not None and parsed.port != default_port):
        raise ValueError(f"refusing a download URL with a non-default port: {url}")
    official = host == "dl.delivery.mp.microsoft.com" or host.endswith(".dl.delivery.mp.microsoft.com")
    if official and parsed.scheme in {"http", "https"}:
        return host
    raise ValueError(f"refusing a download URL outside the Microsoft Store package host: {url}")


def require_package_download_url(url: str) -> None:
    """Allow a store package URL, or the local https stand-in used by tests.

    The stand-in host is exactly example.test. Any other https host, including
    one that only looks like the store suffix, is refused before the request.
    """
    try:
        package_download_host(url)
    except ValueError as error:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme == "https" and host == "example.test" and parsed.port in {None, 443}:
            if parsed.username is None and parsed.password is None:
                return
        raise error


def download_to_file(
    url: str,
    destination: Path,
    label: str,
    attempts: int = DOWNLOAD_ATTEMPTS,
    timeout: int = DOWNLOAD_TIMEOUT_SECONDS,
    sleep=time.sleep,
) -> int:
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts}")
    require_package_download_url(url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        partial = destination.with_name(f".{destination.name}.{os.getpid()}.{time.time_ns()}.part")
        try:
            return download_once(url, destination, partial, label, timeout)
        except Exception as error:
            last_error = error
            if partial.exists():
                partial.unlink()
            report_download(
                f"[download] {destination.name}: attempt {attempt}/{attempts} failed: {error}",
                sys.stderr,
            )
            if attempt < attempts:
                sleep(5 * attempt)
    raise RuntimeError(f"download failed for {label} after {attempts} attempts: {last_error}")



def _write_download(response, partial: Path, destination: Path, label: str) -> int:
    with partial.open("wb") as handle:
        length_header = response.headers.get("Content-Length")
        expected_length = int(length_header) if length_header and length_header.isdigit() else 0
        total = 0
        next_report = 1
        # A slow store link can sit under 25% for minutes. Print at the start
        # and again about every 5% (at most every 8 MiB), or the log looks frozen.
        report_step = 8 * 1024 * 1024
        if expected_length:
            report_step = max(1, min(report_step, expected_length // 20))
            report_download(
                f"[download] {destination.name}: 0% (0/{expected_length} bytes)"
            )
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)
            total += len(chunk)
            if expected_length and total > expected_length:
                raise RuntimeError(
                    f"size mismatch for {label}: expected {expected_length}, got at least {total}"
                )
            if expected_length and total >= next_report:
                percent = min(100, int(total * 100 / expected_length))
                report_download(
                    f"[download] {destination.name}: {percent}% ({total}/{expected_length} bytes)"
                )
                next_report = total + report_step
    if expected_length and total != expected_length:
        raise RuntimeError(f"size mismatch for {label}: expected {expected_length}, got {total}")
    if total == 0:
        raise RuntimeError(f"downloaded an empty file for {label}")
    partial.replace(destination)
    report_download(f"[download] saved {destination.name} ({total} bytes)")
    return total


class _StorePackageRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a store redirect only when the next URL stays on the same host.

    An expired FE3 link answers 302. urllib follows that redirect before the
    body is saved, including a relative Location and a hop from https to
    http. The first URL was already checked. The landed URL is not, so a
    redirect off this host, or onto cleartext, would be stored as the
    package. Stop before reading that body. Check the joined Location here,
    before urllib parses userinfo into a port. One hop is enough for the
    store; a longer chain is refused instead of urllib's default of ten.
    """

    max_redirections = 1
    max_repeats = 1

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        current = urllib.parse.urlsplit(getattr(req, "full_url", "") or "")
        landed = urllib.parse.urlsplit(newurl)
        if current.scheme == "https" and landed.scheme != "https":
            raise ValueError(f"refusing a download redirect from https to {landed.scheme or 'a relative URL'}: {newurl}")
        if (
            landed.hostname
            and current.hostname
            and landed.hostname.lower().rstrip(".") != current.hostname.lower().rstrip(".")
        ):
            raise ValueError(f"refusing a download redirect to a different host: {newurl}")
        package_download_host(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_package_download(request, timeout: int):
    """Open one package URL and refuse a redirect that leaves the store host.

    ``urllib.request.urlopen`` stays replaceable. Existing download tests
    substitute that function with a canned body. A direct ``build_opener``
    call would ignore the substitute and open the network. The real function
    uses the process opener, which does not carry this redirect check.
    Install the check for this call only, then put the previous opener back.
    A substitute that does not delegate never sees it.
    """
    if urllib.request.urlopen is not _REAL_URLOPEN:
        return urllib.request.urlopen(request, timeout=timeout)
    opener = urllib.request.build_opener(_StorePackageRedirect)
    previous = urllib.request._opener
    urllib.request.install_opener(opener)
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    finally:
        urllib.request.install_opener(previous)


def apply_idle_read_timeout(response, timeout: int) -> None:
    """Bound each body read, not the whole package.

    ``urlopen(..., timeout=)`` is one deadline for connect, headers, and the
    body. ``HTTPResponse.read`` then calls ``fp.read`` on the socket, and
    that call does not refresh the deadline. A slow link that is still
    delivering bytes hits it and the job retries a file that was making
    progress. Set the socket timeout again before the body is saved. Each
    later ``recv`` gets the same number of seconds. A stalled socket still
    fails. A slow but moving body does not.
    """
    sock = getattr(response, "fp", None)
    if sock is not None and hasattr(sock, "settimeout"):
        sock.settimeout(timeout)


def download_once(url: str, destination: Path, partial: Path, label: str, timeout: int) -> int:
    require_package_download_url(url)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "muse-app-mirror/1.0", "Accept-Encoding": "identity"},
    )
    try:
        with open_package_download(request, timeout) as response:
            landed = response.geturl() if hasattr(response, "geturl") else url
            if landed != url:
                package_download_host(landed)
            else:
                require_package_download_url(landed)
            apply_idle_read_timeout(response, timeout)
            return _write_download(response, partial, destination, label)
    except Exception:
        if partial.exists():
            partial.unlink()
        raise


def find_executable(names: tuple[str, ...]) -> str | None:
    for name in names:
        executable = shutil.which(name)
        if executable:
            return executable
    return None


def find_powershell() -> str | None:
    return find_executable(("pwsh", "powershell"))


def find_osslsigncode() -> str | None:
    configured = os.environ.get("OSSLSIGNCODE", "").strip()
    if configured and Path(configured).is_file():
        return configured
    return find_executable(("osslsigncode",))


def normalize_distinguished_name(value: str | None) -> str:
    if not value:
        return ""
    return ", ".join(part.strip() for part in str(value).split(",") if part.strip())


def issuer_is_microsoft_marketplace(issuer: str | None) -> bool:
    """True only when the CN is Microsoft Marketplace CA, not a longer name.

    Store leaf issuers look like ``CN=Microsoft Marketplace CA G 026``.
    A name such as ``CN=Microsoft Marketplace CAB`` shares that prefix and
    must not pass. A comma, or the end of the name, ends the CN.
    """
    normalized = normalize_distinguished_name(issuer).lower()
    prefix = "cn=microsoft marketplace ca"
    if not normalized.startswith(prefix):
        return False
    return len(normalized) == len(prefix) or normalized[len(prefix)] in {",", " "}


def signature_record(
    *,
    status: str,
    signer_subject: str | None,
    signer_issuer: str | None,
    signer_thumbprint: str | None = None,
    signer_not_before: str | None = None,
    signer_not_after: str | None = None,
    time_stamper_subject: str | None = None,
    trust: str,
) -> dict:
    return {
        "status": status,
        "signerSubject": signer_subject,
        "signerIssuer": signer_issuer,
        "signerThumbprint": signer_thumbprint,
        "signerNotBefore": signer_not_before,
        "signerNotAfter": signer_not_after,
        "timeStamperSubject": time_stamper_subject,
        "trust": trust,
    }

def run_bounded(command: list[str], *, timeout_seconds: int, label: str, **kwargs):
    """Stop a signature tool that never exits instead of holding the job open."""
    try:
        return subprocess.run(command, timeout=timeout_seconds, **kwargs)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"{label} timed out after {timeout_seconds}s") from error



# Get-AuthenticodeSignature prints one small JSON object. A larger stdout is not that result.
SIGNATURE_JSON_MAX_BYTES = 1024 * 1024


def signature_result_object(stdout: str, name: str) -> dict:
    """Read one Authenticode JSON object, and stop past one mebibyte.

    PowerShell prints a short status object. A longer stdout is not loaded
    into the JSON parser and is not a signature result.
    """
    encoded = stdout.encode("utf-8")
    if len(encoded) > SIGNATURE_JSON_MAX_BYTES:
        raise RuntimeError(
            f"could not parse signature result for {name}: more than {SIGNATURE_JSON_MAX_BYTES} bytes"
        )
    try:
        payload = json.loads(stdout.strip())
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"could not parse signature result for {name}: {stdout[:500]}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"could not parse signature result for {name}: response is not an object")
    return payload


def get_authenticode_signature(path: Path) -> dict:
    powershell = find_powershell()
    if powershell:
        return get_authenticode_signature_windows(path, powershell)
    osslsigncode = find_osslsigncode()
    if osslsigncode:
        return get_authenticode_signature_osslsigncode(path, osslsigncode)
    raise RuntimeError(
        "Authenticode verification needs Windows PowerShell (Get-AuthenticodeSignature) "
        "or osslsigncode plus openssl"
    )


def get_authenticode_signature_windows(path: Path, powershell: str) -> dict:
    environment = os.environ.copy()
    environment["MUSE_SIGNATURE_PATH"] = str(path)
    completed = run_bounded(
        [
            powershell,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            SIGNATURE_SCRIPT,
        ],
        timeout_seconds=SIGNATURE_TIMEOUT_SECONDS,
        label=f"Get-AuthenticodeSignature for {path.name}",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=environment,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"Get-AuthenticodeSignature failed for {path.name}: {completed.stderr.strip()}")
    payload = signature_result_object(completed.stdout, path.name)

    status = str(payload.get("status") or "")
    if status.lower() != "valid":
        raise RuntimeError(
            f"authenticode signature for {path.name} is not valid: {status} {payload.get('statusMessage', '')}".strip()
        )
    issuer = payload.get("signerIssuer")
    if not issuer_is_microsoft_marketplace(issuer):
        raise RuntimeError(f"signer issuer for {path.name} is not Microsoft Marketplace CA: {issuer}")
    return signature_record(
        status=status,
        signer_subject=payload.get("signerSubject"),
        signer_issuer=payload.get("signerIssuer"),
        signer_thumbprint=payload.get("signerThumbprint"),
        signer_not_before=payload.get("signerNotBefore"),
        signer_not_after=payload.get("signerNotAfter"),
        time_stamper_subject=payload.get("timeStamperSubject"),
        trust="windows-authenticode",
    )


def openssl_executable() -> str:
    openssl = find_executable(("openssl",))
    if not openssl:
        raise RuntimeError("openssl is required to inspect the APPX signer certificate")
    return openssl


# openssl pkcs7 -print_certs prints a short subject and issuer. A larger
# stdout is not that certificate text and is not scanned for a signer.
CERTIFICATE_TEXT_MAX_BYTES = 1024 * 1024


def certificate_text(stdout: str) -> str:
    """Keep one openssl certificate print, and stop past one mebibyte.

    A real signer print is a few lines. A longer stdout is not loaded into
    the subject and issuer scan and is not a signature result.
    """
    encoded = stdout.encode("utf-8")
    if len(encoded) > CERTIFICATE_TEXT_MAX_BYTES:
        raise RuntimeError(
            f"could not read signer certificate: more than {CERTIFICATE_TEXT_MAX_BYTES} bytes"
        )
    return stdout


def parse_certificate_text(text: str) -> dict[str, str]:
    text = certificate_text(text)
    subjects = re.findall(r"(?m)^subject=(.*)$", text)
    issuers = re.findall(r"(?m)^issuer=(.*)$", text)
    if not subjects or not issuers:
        raise RuntimeError("APPX signature did not contain a signer certificate")
    return {"subject": subjects[0].strip(), "issuer": issuers[0].strip()}


def verify_extracted_pkcs7(signature_path: Path) -> dict[str, str]:
    """Parse the extracted PKCS#7 and confirm it has a verifiable signer structure.

    `-noverify` skips chain building on purpose: the public CA bundle on Linux does
    not complete the Microsoft Marketplace chain. Callers still require the leaf
    issuer name to be Microsoft Marketplace CA. This is not Windows trust validation.
    """
    openssl = openssl_executable()
    with tempfile.TemporaryDirectory(prefix="muse-pkcs7-") as temp_dir:
        verified_payload = Path(temp_dir) / "verified.bin"
        completed = run_bounded(
            [
                openssl,
                "cms",
                "-verify",
                "-inform",
                "DER",
                "-in",
                str(signature_path),
                "-noverify",
                "-out",
                str(verified_payload),
            ],
            timeout_seconds=SIGNATURE_TIMEOUT_SECONDS,
            label="openssl cms verify",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        detail = (completed.stderr or "").strip()
        if completed.returncode != 0:
            raise RuntimeError(f"PKCS#7 structure check failed: {detail}")

    printed = run_bounded(
        [
            openssl,
            "pkcs7",
            "-inform",
            "DER",
            "-in",
            str(signature_path),
            "-print_certs",
            "-noout",
        ],
        timeout_seconds=SIGNATURE_TIMEOUT_SECONDS,
        label="openssl pkcs7",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if printed.returncode != 0:
        raise RuntimeError(f"could not read signer certificate: {printed.stderr.strip()}")
    return parse_certificate_text(printed.stdout)


def get_authenticode_signature_osslsigncode(path: Path, osslsigncode: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="muse-signature-") as temp_dir:
        signature_path = Path(temp_dir) / "signature.p7x"
        completed = run_bounded(
            [osslsigncode, "extract-signature", "-in", str(path), "-out", str(signature_path)],
            timeout_seconds=SIGNATURE_TIMEOUT_SECONDS,
            label=f"osslsigncode extract-signature for {path.name}",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        detail = (completed.stdout + "\n" + completed.stderr).strip()
        if completed.returncode != 0 or not signature_path.is_file() or signature_path.stat().st_size == 0:
            raise RuntimeError(f"osslsigncode could not extract a signature from {path.name}: {detail}")
        certificate = verify_extracted_pkcs7(signature_path)

    issuer = certificate["issuer"]
    if not issuer_is_microsoft_marketplace(issuer):
        raise RuntimeError(f"signer issuer for {path.name} is not Microsoft Marketplace CA: {issuer}")
    return signature_record(
        status="Pkcs7Verified",
        signer_subject=certificate["subject"],
        signer_issuer=issuer,
        trust="osslsigncode-pkcs7",
    )


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def first_child(element: ET.Element, name: str) -> ET.Element | None:
    for child in element:
        if local_name(child.tag) == name:
            return child
    return None


def children_named(element: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in element if local_name(child.tag) == name]


PACKAGE_ENTRY_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,179}$")
MAX_PACKAGE_ENTRY_BYTES = 64 * 1024 * 1024
MAX_MANIFEST_XML_BYTES = 1024 * 1024
MAX_PACKAGE_ENTRIES = 64


def package_entry_filename(name: str) -> str:
    """Return a single zip member name, never a path that can leave the archive."""
    if not isinstance(name, str) or not PACKAGE_ENTRY_NAME.fullmatch(name):
        shown = name if isinstance(name, str) else type(name).__name__
        raise RuntimeError(f"package entry name is not a single file name: {shown}")
    if name.startswith(".") or ".." in name.split("."):
        raise RuntimeError(f"package entry name is not a single file name: {name}")
    return name


def zip_member_name(name: str) -> str:
    """Reject a zip member that is not one relative file name inside the archive."""
    if not isinstance(name, str) or not name or name.endswith("/"):
        shown = name if isinstance(name, str) else type(name).__name__
        raise RuntimeError(f"package entry name is not a single file name: {shown}")
    if "\\" in name or name.startswith("/") or name.startswith("./"):
        raise RuntimeError(f"package entry name is not a single file name: {name}")
    parts = name.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise RuntimeError(f"package entry name is not a single file name: {name}")
    return name


def zip_entries(archive: zipfile.ZipFile, *, limit: int = MAX_PACKAGE_ENTRY_BYTES) -> dict[str, zipfile.ZipInfo]:
    entries: dict[str, zipfile.ZipInfo] = {}
    for item in archive.infolist():
        if len(entries) >= MAX_PACKAGE_ENTRIES:
            raise RuntimeError(f"package lists more than {MAX_PACKAGE_ENTRIES} entries")
        name = zip_member_name(item.filename)
        if name in entries:
            raise RuntimeError(f"package repeats {name}")
        declared_size = max(item.file_size, item.compress_size)
        if declared_size < 0 or declared_size > limit:
            raise RuntimeError(
                f"{name} declares {declared_size} bytes, above the {limit} byte limit"
            )
        entries[name] = item
    return entries


def unique_zip_entry(archive: zipfile.ZipFile, entry_name: str, *, limit: int = MAX_PACKAGE_ENTRY_BYTES) -> zipfile.ZipInfo:
    entries = zip_entries(archive, limit=limit)
    if entry_name not in entries:
        raise RuntimeError(f"missing {entry_name} in package")
    return entries[entry_name]


def read_zip_entry(archive: zipfile.ZipFile, entry_name: str, limit: int = MAX_PACKAGE_ENTRY_BYTES) -> bytes:
    info = unique_zip_entry(archive, entry_name, limit=limit)
    if info.file_size > limit:
        raise RuntimeError(f"{entry_name} declares {info.file_size} bytes, above the {limit} byte limit")
    with archive.open(info) as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise RuntimeError(f"{entry_name} exceeds the {limit} byte limit")
    return data


def parse_manifest_xml(data: bytes) -> ET.Element:
    """Read one manifest element without a DTD or entity expansion.

    Appx manifests are ordinary elements. A document type can expand a small
    member into text far past the byte limit, so the manifest is rejected
    before the parser sees it.
    """
    if not isinstance(data, (bytes, bytearray)):
        raise RuntimeError("package manifest is not XML bytes")
    if len(data) > MAX_MANIFEST_XML_BYTES:
        raise RuntimeError(
            f"package manifest declares {len(data)} bytes, above the {MAX_MANIFEST_XML_BYTES} byte limit"
        )
    stripped = bytes(data).lstrip(b" \t\r\n")
    if stripped.startswith(b"\xef\xbb\xbf"):
        stripped = stripped[3:].lstrip(b" \t\r\n")
    head = stripped[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in head:
        raise RuntimeError("package manifest contains a document type or entity declaration")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise RuntimeError("package manifest is not readable XML") from exc
    if not isinstance(root, ET.Element) or not isinstance(root.tag, str):
        raise RuntimeError("package manifest is not a single XML element")
    return root


def parse_xml_from_zip(archive: zipfile.ZipFile, entry_name: str) -> ET.Element:
    try:
        data = read_zip_entry(archive, entry_name, MAX_MANIFEST_XML_BYTES)
    except KeyError as exc:
        raise RuntimeError(f"missing {entry_name} in package") from exc
    return parse_manifest_xml(data)


def inspect_appx(path: Path, expected_moniker: str, signature: dict) -> dict:
    with zipfile.ZipFile(path) as archive:
        try:
            zip_entries(archive, limit=MAX_MANIFEST_XML_BYTES)
        except RuntimeError as exc:
            raise RuntimeError(f"{path.name}: {exc}") from exc
        manifest_name = next((name for name in archive.namelist() if name.lower() == "appxmanifest.xml"), None)
        if not manifest_name:
            raise RuntimeError(f"{path.name} does not contain AppxManifest.xml")
        root = parse_xml_from_zip(archive, manifest_name)

    identity = first_child(root, "Identity")
    if identity is None:
        raise RuntimeError(f"{path.name} AppxManifest.xml has no Identity")

    name = identity.attrib.get("Name", "")
    version = identity.attrib.get("Version", "")
    publisher = identity.attrib.get("Publisher", "")
    architecture = identity.attrib.get("ProcessorArchitecture", "")
    parts = expected_moniker.split("_")
    expected_name = parts[0] if len(parts) > 0 else ""
    expected_version = parts[1] if len(parts) > 1 else ""
    expected_architecture = parts[2] if len(parts) > 2 else ""
    if name.lower() != expected_name.lower():
        raise RuntimeError(f"{path.name}: identity mismatch ({name} != {expected_name})")
    if version != expected_version:
        raise RuntimeError(f"{path.name}: version mismatch ({note_code(version)} != {expected_version})")
    if architecture.lower() != expected_architecture.lower():
        raise RuntimeError(f"{path.name}: architecture mismatch ({architecture} != {expected_architecture})")
    if signature.get("signerSubject") != publisher:
        raise RuntimeError(f"{path.name}: signer subject does not match manifest publisher")

    return {
        "name": name,
        "version": version,
        "architecture": architecture,
        "publisher": publisher,
    }


def inspect_bundle(path: Path, expected_identity: str, expected_version: str, signature: dict) -> dict:
    with zipfile.ZipFile(path) as archive:
        bundle_manifest_name = next(
            (name for name in archive.namelist() if name.lower() == "appxmetadata/appxbundlemanifest.xml"),
            None,
        )
        if not bundle_manifest_name:
            raise RuntimeError(f"{path.name} is not an MSIX bundle (AppxBundleManifest.xml not found)")
        try:
            entries = zip_entries(archive)
        except RuntimeError as exc:
            raise RuntimeError(f"{path.name}: {exc}") from exc
        bundle_root = parse_xml_from_zip(archive, bundle_manifest_name)

        identity = first_child(bundle_root, "Identity")
        if identity is None:
            raise RuntimeError("AppxBundleManifest.xml has no Identity")
        name = identity.attrib.get("Name", "")
        version = identity.attrib.get("Version", "")
        publisher = identity.attrib.get("Publisher", "")
        if name.lower() != expected_identity.lower():
            raise RuntimeError(f"bundle identity mismatch: {name} != {expected_identity}")
        if version != expected_version:
            raise RuntimeError(f"bundle version mismatch: {note_code(version)} != {expected_version}")
        if signature.get("signerSubject") != publisher:
            raise RuntimeError("bundle signer subject does not match manifest publisher")

        inner_packages: list[dict] = []
        packages_element = first_child(bundle_root, "Packages")
        if packages_element is not None:
            for package_element in children_named(packages_element, "Package"):
                if package_element.attrib.get("Type", "").lower() != "application":
                    continue
                listed_size = int(package_element.attrib.get("Size", "0") or 0)
                if listed_size < 1:
                    listed_name = package_element.attrib.get("FileName", "") or "application package"
                    raise RuntimeError(f"{path.name}: {listed_name} lists no bytes")
                inner_packages.append(
                    {
                        "architecture": package_element.attrib.get("Architecture", ""),
                        "fileName": package_element.attrib.get("FileName", ""),
                        "size": listed_size,
                    }
                )
        if not inner_packages:
            raise RuntimeError(f"{path.name}: bundle contains no application packages")

        normalized_packages: list[dict] = []
        for package in inner_packages:
            try:
                file_name = package_entry_filename(package["fileName"])
            except RuntimeError as exc:
                raise RuntimeError(f"{path.name}: {exc}") from exc
            normalized_packages.append({**package, "fileName": file_name})
        duplicate_names = [
            package["fileName"]
            for package in normalized_packages
            if sum(item["fileName"] == package["fileName"] for item in normalized_packages) > 1
        ]
        if duplicate_names:
            listed = ", ".join(dict.fromkeys(duplicate_names))
            raise RuntimeError(f"{path.name}: bundle lists the same application package more than once: {listed}")
        inner_packages = normalized_packages
        missing = [
            package
            for package in inner_packages
            if package["fileName"] not in entries
        ]
        if missing:
            listed = ", ".join(
                f"{package['architecture'] or 'unknown'} {package['fileName']}"
                for package in missing
            )
            raise RuntimeError(f"{path.name}: bundle is missing listed application packages: {listed}")

        chosen_package = sorted(
            inner_packages,
            key=lambda package: (0 if package["architecture"].lower() == "x64" else 1, package["architecture"]),
        )[0]
        entry = entries[chosen_package["fileName"]]

        with tempfile.TemporaryDirectory(prefix="muse-inspect-") as temp_dir:
            inner_path = Path(temp_dir) / "inner.msix"
            written = 0
            with archive.open(entry) as source, inner_path.open("wb") as target:
                while written <= MAX_PACKAGE_ENTRY_BYTES:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    if written + len(chunk) > MAX_PACKAGE_ENTRY_BYTES:
                        raise RuntimeError(
                            f"{path.name}: {chosen_package['fileName']} exceeds the "
                            f"{MAX_PACKAGE_ENTRY_BYTES} byte limit"
                        )
                    target.write(chunk)
                    written += len(chunk)
            with zipfile.ZipFile(inner_path) as inner_archive:
                inner_manifest_name = next(
                    (item for item in inner_archive.namelist() if item.lower() == "appxmanifest.xml"),
                    None,
                )
                if not inner_manifest_name:
                    raise RuntimeError(f"{chosen_package['fileName']} does not contain AppxManifest.xml")
                inner_root = parse_xml_from_zip(inner_archive, inner_manifest_name)

    declared_dependencies: list[dict] = []
    min_windows_version = ""
    max_version_tested = ""
    saw_desktop_version = False
    dependencies_element = first_child(inner_root, "Dependencies")
    if dependencies_element is not None:
        for child in dependencies_element:
            tag = local_name(child.tag)
            if tag == "TargetDeviceFamily":
                family_name = child.attrib.get("Name", "")
                family_min_version = child.attrib.get("MinVersion", "")
                family_max_version = child.attrib.get("MaxVersionTested", "")
                is_desktop = family_name.lower() == "windows.desktop"
                if is_desktop and family_min_version and not saw_desktop_version:
                    min_windows_version = family_min_version
                    max_version_tested = family_max_version
                    saw_desktop_version = True
                elif not saw_desktop_version and not min_windows_version and family_min_version:
                    min_windows_version = family_min_version
                    max_version_tested = family_max_version
            elif tag == "PackageDependency":
                declared_dependencies.append(
                    {
                        "name": child.attrib.get("Name", ""),
                        "minVersion": child.attrib.get("MinVersion", ""),
                        "publisher": child.attrib.get("Publisher", ""),
                        "type": "package",
                        "optional": False,
                    }
                )
            elif tag == "ExternalDependency":
                declared_dependencies.append(
                    {
                        "name": child.attrib.get("Name", ""),
                        "minVersion": child.attrib.get("MinVersion", ""),
                        "publisher": child.attrib.get("Publisher", ""),
                        "type": "external",
                        "optional": child.attrib.get("Optional", "").lower() == "true",
                    }
                )

    ordered_architectures = sorted(
        {package["architecture"] for package in inner_packages if package["architecture"]},
        key=lambda architecture: (0 if architecture.lower() == "x64" else 1, architecture.lower()),
    )

    return {
        "name": name,
        "version": version,
        "publisher": publisher,
        "architectures": ordered_architectures,
        "innerPackages": [
            {
                "architecture": package["architecture"],
                "fileName": package["fileName"],
                "size": package["size"],
            }
            for package in inner_packages
        ],
        "minWindowsVersion": min_windows_version,
        "maxVersionTested": max_version_tested,
        "declaredDependencies": declared_dependencies,
    }


# The live Details document is a few dozen kilobytes. A body past this is not
# that document, and it is not loaded into the catalog parser.
CATALOG_JSON_MAX_BYTES = 1024 * 1024


def fetch_display_catalog(product_id: str, attempts: int = 3, timeout: int = 30, sleep=time.sleep) -> dict:
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts}")
    url = (
        f"https://displaycatalog.mp.microsoft.com/v7.0/products/{urllib.parse.quote(product_id)}"
        "?market=US&languages=en-US,en,neutral&fieldsTemplate=Details"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "muse-app-mirror/1.0"})
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = read_bounded(response, CATALOG_JSON_MAX_BYTES)
                payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise RuntimeError("display catalog response is not a JSON object")
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, RuntimeError, UnicodeDecodeError) as error:
            last_error = error
            print(
                f"[catalog] attempt {attempt}/{attempts} failed: {error}",
                file=sys.stderr,
                flush=True,
            )
            if attempt < attempts:
                sleep(5 * attempt)
    else:
        raise RuntimeError(f"display catalog failed after {attempts} attempts: {last_error}")

    product = payload.get("Product") or {}
    localized = (product.get("LocalizedProperties") or [{}])[0]
    skus = product.get("DisplaySkuAvailabilities") or []
    if isinstance(skus, dict):
        skus = [skus]

    package: dict = {}
    for availability in skus:
        sku = availability.get("Sku") or {}
        packages = ((sku.get("Properties") or {}).get("Packages") or [])
        if packages:
            package = packages[0]
            break

    package_moniker = package.get("PackageFullName") or ""
    catalog_version = package_moniker.split("_")[1] if "_" in package_moniker else ""
    return {
        "title": localized.get("ProductTitle") or PRODUCT_NAME,
        "publisherName": localized.get("PublisherName") or PUBLISHER,
        "productId": product.get("ProductId") or product_id,
        "catalogVersion": catalog_version,
        "catalogPackageMoniker": package_moniker,
        "packageFormat": package.get("PackageFormat"),
        "packageFamilyName": package.get("PackageFamilyName") or "",
        "architectures": package.get("Architectures") or [],
        "maxDownloadSizeInBytes": package.get("MaxDownloadSizeInBytes"),
        "hashAlgorithm": package.get("HashAlgorithm"),
        "hash": package.get("Hash"),
    }



def store_url_for(product_id: str) -> str:
    product_id = product_id.strip()
    if not product_id or "/" in product_id or "\\" in product_id:
        raise ValueError(f"invalid store product id: {product_id!r}")
    return f"{STORE_URL_PREFIX}{urllib.parse.quote(product_id, safe='')}"


def validate_release_manifest(manifest: dict, schema_path: Path = SCHEMA_PATH) -> None:
    try:
        import jsonschema
    except ImportError as error:
        raise RuntimeError("jsonschema is required to validate release-manifest.json") from error
    if not isinstance(manifest, dict):
        raise RuntimeError("release manifest failed schema validation at <root>: manifest is not an object")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    try:
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        error = next(validator.iter_errors(manifest), None)
    except jsonschema.SchemaError as error:
        raise RuntimeError(f"release manifest schema is invalid: {error.message}") from error
    if error is not None:
        location = "/".join(str(part) for part in error.absolute_path) or "<root>"
        raise RuntimeError(f"release manifest failed schema validation at {location}: {error.message}")
    windows = manifest.get("windows")
    if isinstance(windows, dict):
        names = [windows.get("fileName")]
        names.extend(item.get("fileName") for item in windows.get("dependencies") or [] if isinstance(item, dict))
        seen: set[str] = set()
        for name in names:
            if not isinstance(name, str):
                continue
            key = name.lower()
            if key in seen:
                raise RuntimeError(f"release manifest repeats a file name: {name}")
            seen.add(key)


def build_manifest(
    product_id: str,
    package_identity: str,
    resolution: dict,
    main_record: dict,
    dependency_records: list[dict],
    bundle_info: dict,
    catalog_info: dict | None,
    release_tag: str,
) -> dict:
    main = resolution["main"]
    package_family_name = DEFAULT_PACKAGE_FAMILY_NAME
    architectures = bundle_info["architectures"]
    if catalog_info and catalog_info.get("packageFamilyName"):
        package_family_name = catalog_info["packageFamilyName"]

    return {
        "schemaVersion": 1,
        "generatedAt": utc_now(),
        "releaseTag": release_tag,
        "project": {
            "name": PROJECT_NAME,
            "unofficial": True,
            "disclaimer": "Unofficial mirror. Not affiliated with Meta or Microsoft.",
            "codeLicense": "MIT",
        },
        "product": {
            "name": PRODUCT_NAME,
            "publisher": PUBLISHER,
            "storeProductId": product_id,
            "packageIdentity": package_identity,
            "packageFamilyName": package_family_name,
            "storeUrl": store_url_for(product_id),
            "officialSite": OFFICIAL_SITE,
        },
        "windows": {
            "version": main["version"],
            "packageMoniker": main["packageMoniker"],
            "packageType": main.get("packageType", "UAP"),
            "packageFormat": "MsixBundle" if main.get("bundle") else "Msix",
            "bundle": bool(main.get("bundle")),
            "fileName": main_record["fileName"],
            "contentLength": main_record["contentLength"],
            "sha256": main_record["sha256"],
            "architectures": architectures,
            "innerPackages": bundle_info["innerPackages"],
            "minWindowsVersion": bundle_info["minWindowsVersion"],
            "maxVersionTested": bundle_info["maxVersionTested"],
            "declaredDependencies": bundle_info["declaredDependencies"],
            "source": {
                "type": "microsoft-store",
                "productId": product_id,
                "packageIdentity": package_identity,
                "wuCategoryId": resolution["wuCategoryId"],
                "updateId": main["updateId"],
                "revisionNumber": main["revisionNumber"],
            },
            "verification": {
                "authenticodeStatus": accepted_signature_status(
                    main_record["signature"], main_record["fileName"]
                ),
                "publisherMatchesManifest": True,
                "signature": main_record["signature"],
            },
            "dependencies": dependency_records,
        },
        "storeCatalog": catalog_info,
    }


def accepted_signature_status(signature: dict, label: str) -> str:
    """Keep only a signature check that already passed for this package.

    The main package records Valid or Pkcs7Verified. A dependency used to
    store whatever object the signer returned, including NotSigned, and the
    manifest schema accepted it. Both packages stop before a release file is
    written.
    """
    status = str((signature or {}).get("status") or "")
    if status not in {"Valid", "Pkcs7Verified"}:
        raise RuntimeError(
            f"authenticode signature for {label} is not valid: {status or 'missing'}"
        )
    return status


def build_dependency_records(
    out_dir: Path,
    resolution: dict,
    verified: dict[str, dict],
) -> list[dict]:
    records: list[dict] = []
    for dependency in resolution.get("dependencies") or []:
        moniker = dependency["packageMoniker"]
        verified_info = verified[moniker]
        path = out_dir / verified_info["fileName"]
        accepted_signature_status(verified_info["signature"], path.name)
        manifest_info = inspect_appx(path, moniker, verified_info["signature"])
        records.append(
            {
                "packageMoniker": moniker,
                "name": manifest_info["name"],
                "version": manifest_info["version"],
                "architecture": manifest_info["architecture"],
                "publisher": manifest_info["publisher"],
                "fileName": verified_info["fileName"],
                "contentLength": verified_info["contentLength"],
                "sha256": verified_info["sha256"],
                "signature": verified_info["signature"],
            }
        )
    return records


def version_from_moniker(package_moniker: str) -> str:
    parts = package_moniker.split("_")
    return parts[1] if len(parts) > 1 else ""


def release_versions_match(release_tag: str, package_version: str) -> bool:
    tag = release_tag.strip()
    prefix = "muse-app-"
    if tag.startswith(prefix):
        return tag[len(prefix):] == package_version
    return False


def assert_release_versions_consistent(probe_version: str, release_tag: str, package_version: str) -> None:
    # A short version or a leading zero compares equal numerically to a
    # different published tag. Stop before that string can become a release.
    try:
        package_version = require_package_version(package_version)
        probe_version = require_package_version(probe_version)
    except RuntimeError as error:
        raise RuntimeError(f"refusing to publish: {error}") from error
    mismatches = []
    if probe_version != package_version:
        mismatches.append(f"probe version {probe_version} != downloaded package version {package_version}")
    if not release_versions_match(release_tag, package_version):
        mismatches.append(f"release tag {release_tag} != downloaded package version {package_version}")
    if mismatches:
        raise RuntimeError(
            "refusing to publish: " + "; ".join(mismatches) + ". The release title, tag, manifest, and package must use the verified package version."
        )


def verify_declared_dependencies(bundle_info: dict, dependency_records: list[dict]) -> None:
    for declared in bundle_info.get("declaredDependencies") or []:
        if declared.get("type") == "external" or declared.get("optional"):
            continue
        name = declared.get("name", "")
        min_version = declared.get("minVersion", "0.0.0.0")
        for architecture in bundle_info.get("architectures") or []:
            candidates = [
                dependency
                for dependency in dependency_records
                if dependency["name"].lower() == name.lower()
                and dependency["architecture"].lower() == architecture.lower()
            ]
            if not any(version_tuple(dependency["version"]) >= version_tuple(min_version) for dependency in candidates):
                raise RuntimeError(
                    f"missing required dependency {name} >= {min_version} for {architecture}"
                )
            declared_publisher = str(declared.get("publisher") or "")
            if ", C=" not in declared_publisher:
                continue
            expected_publisher_id = package_publisher_id(declared_publisher)
            for dependency in candidates:
                if version_tuple(dependency["version"]) < version_tuple(min_version):
                    continue
                moniker = str(dependency.get("packageMoniker") or "")
                if not moniker:
                    continue
                try:
                    actual_publisher_id = package_moniker_publisher_id(moniker)
                except ValueError as error:
                    raise RuntimeError(
                        f"dependency {name} for {architecture} has no publisher id in {moniker}"
                    ) from error
                if actual_publisher_id.lower() != expected_publisher_id.lower():
                    raise RuntimeError(
                        f"dependency {name} for {architecture} publisher id {actual_publisher_id} "
                        f"does not match declared publisher {expected_publisher_id}"
                    )


def checksum_filename(filename: str) -> str:
    """One plain package name: no directory, no blank, no trailing dot or space."""
    name = str(filename)
    if (
        not name
        or name.strip() != name
        or "/" in name
        or "\\" in name
        or name in {".", ".."}
        or name.endswith(".")
        or name.endswith(" ")
    ):
        raise RuntimeError(f"checksum entry is not a plain file name: {filename!r}")
    return name


def checksum_digest(digest: str) -> str:
    """64 lowercase hex characters, the same form the installer accepts."""
    text = str(digest)
    if len(text) != 64 or any(character not in "0123456789abcdef" for character in text):
        raise RuntimeError("checksum entry is not a lowercase SHA-256 digest")
    return text


def write_checksums(out_dir: Path, entries: list[tuple[str, str]]) -> None:
    """Write SHA256SUMS-windows.txt, or stop before replacing a previous list.

    A missing name, a path, a blank digest, a zero-length digest, or two names
    that differ only by case would install as the wrong file or as no file.
    Names sort by lowercase spelling, then by the original spelling. The file
    is written only after every entry is accepted.
    """
    normalized: list[tuple[str, str]] = []
    seen: set[str] = set()
    for filename, digest in entries:
        if filename is None or digest is None:
            raise RuntimeError("checksum entry is missing a file name or digest")
        name = checksum_filename(filename)
        key = name.lower()
        if key in seen:
            raise RuntimeError(f"checksum entry repeats a file name: {name}")
        seen.add(key)
        normalized.append((name, checksum_digest(digest)))
    ordered = sorted(normalized, key=lambda item: (item[0].lower(), item[0]))
    lines = [f"{digest}  {name}" for name, digest in ordered]
    (out_dir / "SHA256SUMS-windows.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def format_byte_size(content_length) -> str:
    """Chinese size label: readable amount plus the exact byte count."""
    return _format_byte_size(content_length, "约 {amount} MB（{size} bytes）", "约 {amount} KB（{size} bytes）")


def format_byte_size_english(content_length) -> str:
    """English size label. Do not reuse the Chinese 约 prefix."""
    return _format_byte_size(content_length, "about {amount} MB ({size} bytes)", "about {amount} KB ({size} bytes)")


def listed_byte_size(content_length, english: bool = False) -> str:
    """Return a size label only when the byte count is a non-negative integer.

    A missing length is not a size. Notes must not print ``None`` or an empty
    pair of parentheses for it.
    """
    if isinstance(content_length, bool) or not isinstance(content_length, int) or content_length < 0:
        return ""
    if english:
        return format_byte_size_english(content_length)
    return format_byte_size(content_length)


def _format_byte_size(content_length, mebibyte_template: str, kibibyte_template: str) -> str:
    try:
        size = int(content_length)
    except (TypeError, ValueError):
        return str(content_length)
    if size < 0:
        return str(content_length)
    mebibyte = 1024 * 1024
    if size >= mebibyte:
        amount = f"{size / mebibyte:.1f}"
        return mebibyte_template.format(amount=amount, size=size)
    if size >= 1024:
        amount = f"{size / 1024:.1f}"
        return kibibyte_template.format(amount=amount, size=size)
    return f"{size} bytes"


def note_code(value: object) -> str:
    """Keep an external field inside the line and code span that quotes it.

    A newline would open a new heading or list item. A backtick would close
    the span. Square brackets would start a Markdown link.
    """
    text = str(value).replace("`", "")
    text = text.replace("[", "").replace("]", "")
    return "".join(text.splitlines())


def render_release_notes(manifest: dict) -> str:
    windows = manifest["windows"]
    product = manifest["product"]
    version = windows["version"]
    filename = windows["fileName"]
    sha256 = windows["sha256"]
    size_label = format_byte_size(windows["contentLength"])
    english_size_label = format_byte_size_english(windows["contentLength"])
    dependencies = windows.get("dependencies") or []
    # SHA256SUMS-windows.txt sorts by lowercase name, then the original spelling.
    # The file list in these notes follows that order so a reader can match a
    # digest to the same row. A missing name, version, or architecture is left
    # out instead of printing a blank or the word None between the slashes.
    dependencies = sorted(
        dependencies,
        key=lambda item: (str(item.get("fileName") or "").lower(), str(item.get("fileName") or "")),
    )
    file_lines = [
        f"- `{note_code(filename)}`（Muse 主安装包，{size_label}）",
        f"  SHA-256：`{note_code(sha256)}`",
    ]
    english_file_lines = [
        f"- `{note_code(filename)}` (Muse package, {english_size_label})",
        f"  SHA-256: `{note_code(sha256)}`",
    ]
    for dependency in dependencies:
        dependency_size = listed_byte_size(dependency.get("contentLength"))
        english_dependency_size = listed_byte_size(dependency.get("contentLength"), english=True)
        name = dependency.get("name")
        dependency_version = dependency.get("version")
        architecture = dependency.get("architecture")
        name_label = note_code(name) if name is not None and str(name) != "" else ""
        version_label = note_code(dependency_version) if dependency_version is not None and str(dependency_version) != "" else ""
        architecture_label = note_code(architecture) if architecture is not None and str(architecture) != "" else ""
        lead = " ".join(part for part in (name_label, version_label) if part)
        if lead and architecture_label:
            identity_label = f"{lead} / {architecture_label}"
        else:
            identity_label = lead or architecture_label
        chinese_detail = "，".join(part for part in (identity_label, dependency_size) if part)
        english_detail = ", ".join(part for part in (identity_label, english_dependency_size) if part)
        file_lines.append(
            "- `{file_name}`（{identity}）".format(
                file_name=note_code(dependency["fileName"]),
                identity=chinese_detail,
            )
        )
        file_lines.append(f"  SHA-256：`{note_code(dependency['sha256'])}`")
        english_file_lines.append(
            "- `{file_name}` ({identity})".format(
                file_name=note_code(dependency["fileName"]),
                identity=english_detail,
            )
        )
        english_file_lines.append(f"  SHA-256: `{note_code(dependency['sha256'])}`")
    file_lines.extend(
        [
            "- `SHA256SUMS-windows.txt`（全部安装包校验和）",
            "- `release-manifest.json`（机器可读元数据、签名与版本信息）",
            f"- `{INSTALL_SCRIPT_NAME}`（离线核对与安装要用；只双击安装可以不下）",
        ]
    )
    english_file_lines.extend(
        [
            "- `SHA256SUMS-windows.txt` (checksums for every package)",
            "- `release-manifest.json` (machine-readable metadata, signature, and version)",
            f"- `{INSTALL_SCRIPT_NAME}` (needed for the offline check and install; a double-click install can leave it out)",
        ]
    )
    architecture_list = ", ".join(note_code(item) for item in windows["architectures"])
    lines = [
        f"# Muse for Windows {note_code(version)}（非官方镜像）",
        "",
        "先下载，再安装。本页 **Assets** 展开后，要下的主包是名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那一个，不要按下拉列表的第一行。`uploading-` 开头的名字是传了一半留下的临时文件，不是安装包。下面这一节列出 6 个要下的文件，不含本页这份说明。页顶 **Assets** 还会多出 `release-notes.md` 和仓库自动附带的两份 Source code（zip、tar.gz）。多出来的 `uploading-` 名字不在这 6 个里面，也不要下。",
        "要装的是名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那一个。",
        "运行库是名字以 `Microsoft.WindowsAppRuntime.2_` 开头的 `.appx`：普通 64 位电脑只装名字里有 `_x64_` 的，ARM 电脑只装名字里有 `_arm64_` 的，另一个不用装。",
        "核对和安装还要 `SHA256SUMS-windows.txt`、`release-manifest.json` 和 `Install-Muse.ps1`。`release-notes.md` 不用下。",
        "",
        f"主包 `{note_code(filename)}`，{size_label}。",
        "",
        "装好之后用下面两行核对。文件名不要用通配符，否则同目录里的旧包也会被算进去。第一行打出来的是小写，应和这里的 SHA-256 逐字相同。`Get-FileHash` 默认打出的是大写，不转成小写会对不上。第二行用 `Format-List`，要看 `Status : Valid`、`StatusMessage : Signature verified.`，以及 `SignerCertificate` 里 `[Issuer]` 的 CN 是 `Microsoft Marketplace CA`（后面是结尾、逗号或空格，`CAB` 不算）。`TimeStamperCertificate` 应存在。`[Not After]` 早于今天只说明叶子证书过期；有时间戳且 `Status` 仍是 `Valid` 时，签名仍然有效，不要为此关掉证书检查。对不上就不要安装，删掉这一份再下。",
        "",
        "```powershell",
        f"(Get-FileHash -Algorithm SHA256 -LiteralPath '.\\{note_code(filename)}').Hash.ToLowerInvariant()",
        f"Get-AuthenticodeSignature -LiteralPath '.\\{note_code(filename)}' | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate",
        "```",
        "",
        f"主包 SHA-256：`{note_code(sha256)}`",
        "",
        "安装包来自 Microsoft Store，字节未改，签名仍是 Microsoft Store 的。本项目与 Meta、Microsoft 无关联，不绕过账号、地区、授权或组织策略。能用 Store 时优先用 Store。",
        "",
        "## 这一版",
        "",
        f"- 来源：Microsoft Store（`{note_code(product['storeProductId'])}`），原样镜像，未修改安装包",
        f"- 包标识：`{note_code(windows['packageMoniker'])}`",
        f"- 架构：{architecture_list}",
        f"- 最低 Windows：{note_code(windows['minWindowsVersion'])}",
        f"- 主安装包大小：{size_label}",
        f"- SHA-256：`{note_code(sha256)}`",
        "",
        "## 文件",
        "",
        *file_lines,
        "",
        "## 安装",
        "",
        f"只支持 64 位的 Windows 10（内部版本 {note_code(windows['minWindowsVersion'])} 或更新）和 Windows 11，普通电脑是 x64，ARM 电脑是 arm64。32 位 Windows 装不了。这一版主包清单里的最低 Windows 才算。这一版附带的 Install-Muse.ps1 才用这些数字。低于那一行时脚本会停，退出码是 16，文件已经在文件夹里，但不会安装。清单缺失、读不了，或没有可用的最低 Windows 时，退出码是 17，这一次没有拿来比较。普通窗口只登记当前登录的 Windows 账户。换一个 Windows 账户要用，就用那个账户自己的窗口再跑一次同一条命令。普通窗口就够，不必用管理员。右键「以管理员身份运行」会登记这台电脑上的每个账户，不是只登记开着这个窗口的那个账户。",
        "",
        "### 推荐：一条命令",
        "",
        "1. 打开开始菜单，输入 `PowerShell`，打开蓝色的 **Windows PowerShell**。不必用管理员。",
        "2. 把下面这一整行粘贴进去，按回车。红字出现 `[R] Run once` 和 `[V] Never run` 时，按 `R` 再回车。这是 Windows 自己的确认。不要去改执行策略，也不要关掉安全软件。",
        "",
        "```powershell",
        "& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online",
        "```",
        "",
        "3. 点一下这个窗口。粘贴前先确认光标停在一行 `PS C:\\...>` 的后面。红字出现 `[R] Run once` 和 `[V] Never run` 时，按 `R` 再回车。不要去改执行策略，也不要关掉安全软件。",
        f"4. 然后窗口会自己往下走。先写出 `Downloading release files from Happiness-J/muse-app-mirror (latest)...`。下一行是 `This step saves the checksum list, then each package. A finished file that already matches is kept.`，意思是先存校验清单，再存每个安装包，已经对得上的文件会留下。然后写出 `download` 和文件名。下一行是 `Still working on <文件名>. A slow connection can sit here for several minutes. This is not stuck, and nothing is installed yet.`，意思是正在下这一份，慢网会停在这一行好几分钟，没有卡住，也还没安装。底下会有一条进度，百分比往前走就是还在下。文件存到你的用户文件夹里的 `MuseAppMirror`（地址栏输入 `%USERPROFILE%\\MuseAppMirror` 能打开；主包 {size_label}）。另一套架构的运行库还没在文件夹里时，会先写 `skip  <文件名> (this PC is x64 或 arm64, so that runtime is not downloaded)`，这不是失败，那一份不下载。已经对得上的文件会写 `keep  <文件名> (already matches this release)`。文件夹里已有、但对不上的文件会写 `replace  <文件名> (the copy here does not match this release, so it will be downloaded again)`，然后重新下载。这一步最后一行是绿色的 `Downloaded packages for release latest. Next: checksums.`",
        "5. 接着写出 `Verifying package checksums...`。下下来的每个文件一行 `OK`。另一套架构的运行库会写 `skip`，这不是失败。对不上就停，不安装。然后是黄色提醒 `This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.`，这是非官方镜像，账号、功能和能不能用由 Meta 管。这台电脑还没有登记状态为 Ok 的同架构运行库，或已装的比这一版低时，写出 `Installing dependency ...`，下一行是 `Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.`，这是在装运行库，不是 Muse 本身，窗口弹出确认时要点允许。只有同架构、状态为 Ok、并且是同一版或更新的，才写 `<运行库名> <版本> (x64 或 arm64，跟这台电脑一致) is already installed. Skipping that runtime.`。另一套架构即使更新，也不算这台电脑已经有了。状态不是 Ok 的，会重新安装。",
        "6. 最后写出 `Installing Facebook.Muse_...`。脚本会再读一次这个账户登记的版本。普通窗口成功时绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。能打开就说明装好了。已经是同一版、并且 Status 为 Ok 时会写 `Nothing changed`，这也是成功。Status 不是 Ok 的会重新安装。 只核对、不安装时（`-VerifyOnly`），绿色一行仍是核对通过，下一行是 `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` 这不是装好了。",
        "",
        "这行命令安装的是**最新**一版，不一定是你正在看的这一版。",
        "",
        "### 怎么确认装好了",
        "",
        "- 普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`",
        "- 已经是同一版、并且 Status 为 Ok 时，绿色的一行是 `Muse <版本号> is already installed (Status Ok). Nothing changed.` 下一行和刚装完相同：普通窗口是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`，管理员窗口是 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 这也是成功，不用再装。Status 不是 Ok 的会重新安装。",
        "- 开始菜单能搜到 `Muse` 并打开。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。",
        "- 想再看版本，在 PowerShell 里运行 `Get-AppxPackage Facebook.Muse`。`Status` 为 `Ok` 就是登记成功。普通窗口只对当前这个 Windows 账户有效。开始菜单里没有它、但脚本说已安装时，用装的时候同一个 Windows 账户登录。管理员窗口会登记这台电脑上的每个账户，成功那一行写的是哪一种。",
        "",
        "### 已经装过：换新版、再跑一次、卸掉",
        "",
        f"这份说明不会在后台替你更新，也不会在电脑上留下计划任务。这一版就是 Assets 里以 `Facebook.Muse_` 开头的文件名中的数字（这一版是 `{note_code(version)}`）。正在读取，或写着没读到，都还不是版本号。这个数字比开始菜单里的新，才是有新版。",
        "",
        "已装的版本更旧、并且 Status 为 Ok 时，要换成最新一版，把上面那一整行再贴一次，不要加 `-ReleaseTag`，也不要先卸掉。脚本会先读这个账户登记的版本。比这一版低就继续，写出 `Installing Facebook.Muse_...`，然后覆盖安装。装完后普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。开始菜单里的版本号会变成新的。不用先卸。红字写 `did not replace the older copy` 才是装完仍停在旧版，那一步才关掉 Muse 再跑。这一段不是叫人先卸掉。旧 Release 仍留在仓库里。那些旧标签的 Assets 展开后，也是下名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那一个，不要按下拉列表的第一行。有的旧说明写着只下四个文件，或写着清单不用下。`muse-app-7.16.0.0` 及以后那一份离线安装会因此停下，不安装。`muse-app-6.36.100.0` 及更早那一份离线安装认 `SHA256SUMS-windows.txt`，不读 release-manifest.json，那一份可以不下。校验清单点名的文件不在文件夹里，这些旧标签都会停。用这一版附带的 Install-Muse.ps1 装旧标签时，也要下 release-manifest.json，和主包、两个运行库、SHA256SUMS-windows.txt、Install-Muse.ps1 放在同一个文件夹。release-notes.md 不用下。要装旧版，先卸掉当前账户里的 Muse，再在同一行末尾加上 `-ReleaseTag` 和那个旧标签，例如 `-ReleaseTag muse-app-6.31.0.0`。这一版附带的 Install-Muse.ps1 才用这些数字。电脑上已有更新的版本时，脚本会停，退出码是 51，并说不会用旧版本替换。红字没有 `-ReleaseTag` 时，已安装的版本不会被改掉。红字里有 `-ReleaseTag` 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 `-ReleaseTag` 的那一行再跑一次。",
        "",
        "再跑一次、版本没变、并且 Status 为 Ok 时，绿色的一行是 `Muse <版本号> is already installed (Status Ok). Nothing changed.` 下一行和刚装完相同：普通窗口是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`，管理员窗口是 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 这是成功，不用再装。Status 不是 Ok 的会重新安装。同一个文件夹同时只跑一个窗口。第二个窗口会停，并写 Another install is already using this folder.，这一扇没有下载，也没有安装。等第一扇结束，再把同一行命令跑一次。",
        "",
        "只卸当前这个 Windows 账户里的 Muse（不要去卸 Windows App Runtime，别的软件也在用它）：",
        "",
        "```powershell",
        "Get-AppxPackage Facebook.Muse | Remove-AppxPackage",
        "```",
        "",
        "卸掉的是这个账户里的应用，别的 Windows 账户不受影响。这条命令不删用户文件夹里的 `MuseAppMirror` 安装包。卸完要再装，把上面那一整行再贴一次。脚本发现这个账户没有 Muse，会写出 `Installing Facebook.Muse_...`。装完后普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。卸完要清掉下载，再删掉整个 `MuseAppMirror` 文件夹。删掉后，下次在线安装会重新下载。在线安装会留下主包和这一台电脑的运行库，近年主包大约 220 MB，运行库大约 50 MB，两份合计大约 270 MB。下载页上这一版主包旁边的数字才是这一版的大小。只是装好、还留着 Muse 时，也可以删这个文件夹，开始菜单里的 Muse 还在。下载中断时，半截文件在 Windows 临时文件夹，不在 `MuseAppMirror` 里；脚本失败后会删掉它，不会接着续传。",
        "",
        "### 手动下载这一版",
        "",
        "1. 在本页 Assets 里下载这些文件，放进同一个新文件夹：`Facebook.Muse_` 开头的 `.msixbundle`、两个 `Microsoft.WindowsAppRuntime.2_` 开头的 `.appx`（一个 `_x64_`，一个 `_arm64_`）、`SHA256SUMS-windows.txt`、`release-manifest.json`，再加上 `Install-Muse.ps1`。`release-notes.md` 不用下。",
        "2. 在那个文件夹的地址栏输入 `powershell` 并回车，粘贴下面这一行。不要加 `-Online`。",
        "",
        "```powershell",
        f"powershell -ExecutionPolicy Bypass -File .\\{INSTALL_SCRIPT_NAME}",
        "```",
        "",
        "3. 脚本先按 `SHA256SUMS-windows.txt` 核对。有一个文件对不上就停，不安装。这一版附带的 Install-Muse.ps1 会读 `release-manifest.json`。文件夹里没有它就会停，红字点出这个文件名，不会安装。通过后只装和这台电脑匹配的那个运行库，再装 Muse。普通窗口成功时绿色的一行同样是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。",
        "4. 不想用脚本：先双击带 `_x64_` 的 `.appx`（ARM 电脑用带 `_arm64_` 的），再双击 `.msixbundle`。只双击主包，Windows 会因缺少运行库拒绝安装。打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。登录失败、地区限制、窗口一片白，或开始菜单找不到，都是官方应用或这台 Windows 的行为，这个镜像改不了，也不能绕过。",
        "",
        "- 退出码：窗口最后是 `Success:` 时进程退出码是 0，包括装好、已经是同一版且 Status 为 Ok，以及 `-VerifyOnly` 核对通过。`-WhatIf` 只预览，退出码也是 0。这一版附带的 Install-Muse.ps1 才用这些数字。红字停住时不是 0，不同原因数字不同：10 是 32 位；11 是另一套架构；12 是地址不是 https 或仓库名不对；13 是标签不像发布名称；14 是另一个窗口占用这个文件夹，或临时文件夹建不起锁文件；15 是找不到校验文件；16 是内部版本低于清单；17 是清单不能用来比较；18 是认不出这台电脑的架构；20 是查标签连不上；21 是没有这个标签；22 是代理 407；23 是 GitHub 403 或 429；24 是查标签的其他 HTTP 状态；30 是下载中断；31 是字节数和清单不一致，或清单没写这一份的大小；32 是没有落成文件；33 是拒绝写入；34 是磁盘已满；35 是保存或建文件夹的其他失败，路径太长时换一个更短的文件夹，中文和空格本身可以用；36 是空间不足 700 MB；38 是要保存的文件正被别的程序打开；37 是读不到文件清单；40 是校验行格式不对；41 是文件名带路径，或以 `.` 开头、以 `.` 结尾；42 是文件缺失、是 0 字节，或这个名字是文件夹；43 是 SHA-256 对不上，或校验清单和 release-manifest.json 给同一份文件写下不同的哈希；46 是记录的签名不是 Valid 或 Pkcs7Verified、签发者不是 Microsoft Marketplace CA、Get-AuthenticodeSignature 不存在或报错，现场状态不是 Valid，或现场签发者不是 Microsoft Marketplace CA；44 是清单没有点名主包；45 是清单缺失、读不了，或没有可用的包名，所以分不出哪个是主包；50 是运行库没装上，或装完这个账户仍没有 Status 为 Ok 的同架构运行库；51 是已有更新的版本；52 是主包没装上；53 是没登记到这个账户；54 是登记的不是这一份。参数写错时退出码是 19，还没下载也没安装：`-Help` 改用 `-?`；未知参数去掉；缺值就补上或去掉这个参数；`-Architecture` 只留 `auto`、`x64` 或 `arm64`；同一个参数只留一次；裸词去掉；缩写 `-On` 红字写出全名 `-Online`，下一步是改用 `-Online`。执行策略拦住脚本文件、脚本还没开始时，仓库脚本写出下一步，退出码是 26。看红字仍以上面各条为准。",

        "### 常见报错",
        "",
        "- 红字 `-Repository` 加仓库名再加 `is not owner/name`：`-Repository` 后面要写成两段，中间只有一个斜杠，像本仓库这样。带空格、写成网址，或多出一截，都不是。脚本会停，还没下载，也没安装。要装这个镜像，再跑时不要带仓库名参数。",
        "- `-ReleaseTag` 后面不是发布名称：标签要和 Release 页上的一样，例如 `-ReleaseTag muse-app-6.33.100.0`。带空格、斜杠或问号的不是标签。脚本会停，还没下载，也没安装。要装最新版就去掉 `-ReleaseTag` 再跑。",
        "- `-ReleaseTag` 名字对，但仓库里没有这个标签：红字是 `was not found`，并写还没下载、也没安装。到 Release 页对一下标签，例如 `-ReleaseTag muse-app-6.33.100.0`，或去掉 `-ReleaseTag` 装最新版。红字是 `does not mean the tag is missing` 时，标签不一定不存在。连不上或 GitHub 限速，过一会儿再跑同一条命令。红字是 `Could not read the GitHub response` 时，也是退出码 20：GitHub 的状态不是三位数字，检查网络后再跑同一条命令。这一句不写本机路径。红字是 HTTP 500 这类其他状态、退出码 24 时，检查网络后再跑同一条命令，不要关掉证书检查。红字是 HTTP 407 时，是这台网络的代理拒绝了，先登录这个代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑同一条命令。不要关掉证书检查，也不要另开「以管理员身份运行」。",
        "- `Not enough free disk space`：还没开始下载，剩余空间不足 700 MB。腾出至少 700 MB 再跑同一条命令。没有安装。保存或下载时红字写 `disk is full` 是另一句：腾出 Muse 主包（近年大约 220 MB）和运行库的空间再跑。退出码 36 才写至少 700 MB。",
        "- `Could not save` 或 `Could not create the download folder`，并且是拒绝写入：换一个你能写的文件夹，或加上 `-Destination`。",
        "- `Could not save` 或 `Could not create the download folder`，并且红字写 `path is too long`：这个文件夹的路径太长，Windows 存不下这一份。换一个更短的文件夹，或加上 `-Destination` 指到短路径，例如 `C:\\MuseAppMirror`。文件夹名里的中文和空格本身可以用，不必改成英文。没有安装。随这一版发出的 `Install-Muse.ps1` 仍把路径太长和别的保存失败写在同一句。",
        "- `Could not save` 并且红字写 `another program has that file open`：要保存的那一份正被别的程序打开，常见是文件预览或杀毒软件正在扫这个文件夹。先关掉 Muse、关掉这个文件夹的预览，等杀毒扫描结束，再在这一扇窗口跑同一条命令。不要关掉安全软件。已经对得上的文件会留下。没有安装。这一版附带的 `Install-Muse.ps1` 对这一句用退出码 38，不再和别的保存失败写在同一句。",
        "- 找不到 `SHA256SUMS-windows.txt` 或 `Missing file`：清单点名的文件没有全部放在同一个文件夹，重新下全。",
        "- `Invalid checksum line`：校验清单里有一行不是「64 位哈希、两个空格、一个文件名」，这份清单不能用。在线安装会停在下载安装包之前，离线核对也会停，都不会安装。把同一条命令再跑一次。还是这一行，就重新下载 `SHA256SUMS-windows.txt`，放进同一个文件夹，不要加 `-Online`。",
        "- `Checksum entry is not a plain file name`：校验清单里的文件名带了路径，或以 `.` 开头、以 `.` 结尾，不是这个文件夹里的一个文件名，这份清单不能用。在线安装会停在下载安装包之前，离线核对也会停，都不会下载、也不会安装。重新下载 `SHA256SUMS-windows.txt`，放进同一个文件夹，不要加 `-Online`。",
        "- 红字说校验清单没有点名主包。红字是 `SHA256SUMS-windows.txt does not name a`，后面跟着这一版的包名和 `msixbundle`。校验清单里没有点名这一版清单里的主包。主包名字以那个包名加下划线开头，以 `.msixbundle` 结尾。这份清单不能用来安装。核对会停，不会安装。把 `SHA256SUMS-windows.txt`、`release-manifest.json` 和那个主包下到同一个文件夹，不要加 `-Online`。",
        "- `SHA-256 mismatch`，或 `Missing file listed` 点出的名字和 Release 页不一样：红字会点出文件名。先看这个文件夹里有没有这个原名，以及有没有多出一段，例如浏览器的 `(1)`，或安全软件加上的隔离标记。那不是这份文件。不要去关安全软件，也不要改执行策略。停在这里。从 Release 页把红字点名的那一份按原名重新下载到同一个文件夹，再跑同一条命令。对不上时脚本不会安装。",
        "- `Could not download`：安装包下载中断。脚本已经重试过 6 次，每次都从头下，不会接着半截文件续传。窗口自己停在红字时，未完成的那一份已经删掉。下载还在走时按了 Ctrl+C，窗口没有红字，临时文件夹里这一次的未完成文件也会删掉。已经对得上的文件会写 `keep`，不会重下，也没有安装。红字里的 `curl.exe exit` 后面就是这一次的退出码。`exit 22` 且上面有 `407`，是这台网络的代理拒绝了：先登录这个代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑同一条命令。`403` 或 `429` 是 GitHub 拒绝或限速，过一会儿再跑。`exit 60` 是 TLS 证书检查没通过。停在这里。不要关掉证书检查，也不要绕过这台网络的策略。请管理这台网络的人修好证书后再在这一扇窗口跑。这不是磁盘满，也不是没有这个版本。`exit 23` 才是磁盘写不下这一份。腾出 Muse 主包（近年大约 220 MB）和运行库的空间，再跑同一条命令。这一版附带的 `Install-Muse.ps1` 按 `curl.exe` 退出码分开这几句。`exit 22` 只讲代理和限速，`exit 60` 只讲证书，`exit 23` 只讲磁盘。不再把 407、403、429、`exit 60` 和 `exit 23` 写在同一句。",
        "- `Downloaded` 并点出文件名，说字节数和 `the release lists` 不一样：这一份下短了或下多了。未完成的那一份已经删掉，没有安装。同一条命令再跑一次。已经对得上的文件会留下。",
        "- `Downloaded` 并点出文件名，说 `is 0 bytes`：这一版附带的 Install-Muse.ps1 才有这一句。这一份是空的，没有安装。同一条命令再跑一次。还是这样，就到本页 Assets 下完整文件，不要加 `-Online`。0 字节的文件不要安装。",
        "- `does not list a size`：这一版清单没写这个文件有多大，所以不下载、也不安装。到本页 Assets 下完整文件，不要加 `-Online`。",
        "- `Download for` 并点出文件名，说 `did not produce a file`：这一版附带的 Install-Muse.ps1 才在这句后面写上没有安装、再跑同一条、已经对得上的文件会留下。这一份没有落成文件。没有安装。同一条命令再跑一次。已经对得上的文件会留下。",
        "- 红字出现 `[R] Run once` 和 `[V] Never run`：这是 Windows 在问要不要运行这一次网上的脚本。按 `R` 再回车，只放行这一次。不要去改执行策略，也不要关掉安全软件。按 `V` 会记住，下次不再问。本页不能替你关掉这道确认。",
        "- 浏览器把 `.msixbundle` 或 `.ps1` 标成已阻止，或 Windows 弹出 `Windows protected your PC`：这是浏览器或 Windows 安全提示拦下了这份从网页来的文件。停在这里，不要安装，也不要去关安全软件。改用上面那一行命令。命令从本仓库的 GitHub Release 下载，安装包仍由 Microsoft Store 签名。",
        "- 复制没成功：按钮旁边的「没复制上。用鼠标选中上面这一整行，再复制。」会留着，按钮仍是「复制」。用鼠标拖过上面这一整行，再按 `Ctrl+C`。贴进蓝色的 Windows PowerShell 或 PowerShell 7 都可以。不要改引号，也不要自己加空格。还是红字，就改用上面的手动下载，不要加 `-Online`。",
        "- 还没有 `Downloading release files`，红字停在 `irm`：安装脚本这一步就没下下来，后面的安装还没开始。检查网络后再贴同一行。仍然这样，就改用上面的手动下载，不要加 `-Online`。",
        "- `Could not read release-manifest.json`：这一版的文件清单没读到，没有安装。同一条命令再跑一次，或改用上面的手动下载，不要加 `-Online`。",
        "- 黄色提醒 `No dependency packages for architecture`：核对已经通过，但这个文件夹里没有和这台电脑匹配的运行库（名字里要有 `_x64__` 或 `_arm64__`，架构后面是两个下划线）。这条黄字不是失败，脚本没有停，接着会装主包。只留下主包时，Windows 随后会说缺少组件。从 Release 页把对应的 `.appx` 下到同一个文件夹，再跑一次，不要加 `-Online`。",
        "- 红字停在 `Installing dependency`，并说运行库没有装上，或装完这个账户仍没有 Status 为 Ok 的同架构运行库：Muse 还没开始装，电脑上原来的应用也不改。红字写 `confirmation was canceled` 时，是取消了确认，不是管理员拦住：在同一扇窗口再跑并确认，不要另开「以管理员身份运行」。红字写 `does not have permission` 时，是这个账户没有权限：管理员允许后仍在这一扇再跑，本镜像不能绕过。其余失败同一条命令再跑一次。脚本看的是当前 Windows 账户能不能看见同架构、状态为 Ok 的运行库，不是整台电脑都没有。这个账户看不见时仍会写 Installing dependency，即使别的账户已经装过。2026-12-18 在已有的 x64 虚拟机上，整机运行库卸不掉（部署日志 0x80073D02 / DynamicDependenciesInUse）。那不是这一步的失败，也不要为此去删系统文件或改注册表。同架构、状态为 Ok、并且是同一版或更新的，才会跳过这一步。只有另一套架构，或状态不是 Ok，都会重新安装这一份。红字里有 `HRESULT 0x80070005` 或 `PackagesInUseClosed` 时，是 Muse 还开着，或 Windows 的部署服务正忙，不是缺组件。这一版附带的 Install-Muse.ps1 才有这一句。关掉 Muse，等一会儿，再跑同一条命令。还不行就重启电脑后再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。原始 HRESULT 留在红字里。",
        "- 红字停在 `Installing Facebook.Muse`，并说 `Muse was not installed`：主包这一步没有装上，电脑上原来的 Muse 也不改。红字写 `confirmation was canceled` 时，是取消了确认，不是管理员拦住：在同一扇窗口再跑并确认，不要另开「以管理员身份运行」。红字写 `does not have permission` 时，是这个账户没有权限：管理员允许后仍在这一扇再跑，本镜像不能绕过。其余失败先把名字里带这台电脑架构的 `.appx` 装上，再跑同一条命令。红字里有 `HRESULT 0x80070005` 或 `PackagesInUseClosed` 时，是 Muse 还开着，或 Windows 的部署服务正忙。这一版附带的 Install-Muse.ps1 才有这一句。关掉 Muse，等一会儿，再跑同一条命令。还不行就重启电脑后再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。原始 HRESULT 留在红字里。",
        "- `This PC is Windows build`，并说 `needs Windows build`：这一版附带的 Install-Muse.ps1 才有这一句。这台电脑的内部版本低于这一版清单里的最低 Windows。退出码是 16。这一版附带的 Install-Muse.ps1 才用这些数字。文件已经在文件夹里，但不会安装，电脑上原来的应用也不改。换一台达到那一行的电脑，再跑同一条命令。随这一版发出的 `Install-Muse.ps1` 会停，红字写出 `Do not change -Architecture`，不要改 `-Architecture`。清单缺失、读不了，或没有可用的最低 Windows 时，退出码是 17，这一次没有拿来比较，同样不会安装。",
        "- `This PC is 32-bit (x86)`：这台电脑是 32 位 Windows。不写 `-Architecture` 也会停在这句。还没下载，也没安装。下一步是换一台 64 位电脑。不要加 `-Architecture x64` 在这台再跑。随这一版发出的 `Install-Muse.ps1` 停在这句，红字写出 `Do not add -Architecture x64`，不要加 `-Architecture x64`。",
        "- `running scripts is disabled`，或 `not digitally signed`：PowerShell 的执行策略拦住了这个 `.ps1`，脚本还没开始。还没下载，也没安装。把这一行命令贴进已经打开的窗口，或只对这一次用 `powershell -ExecutionPolicy Bypass -File .\\Install-Muse.ps1`。不要运行 `Set-ExecutionPolicy`，也不要关掉安全软件。随这一版发出的 `Install-Muse.ps1` 还没开始，窗口里只有 Windows 自己的那句。",
        "- 红字写 `Windows marked the downloaded Install-Muse.ps1`：浏览器给下载的脚本加了标记。这不是执行策略拦住。窗口出现 `[R] Run once` 和 `[V] Never run` 时按 `R` 再回车，只放行这一次。不要去改执行策略，也不要关掉安全软件。",
        "- `processor architecture was not recognized`：脚本没有认出这台电脑是 x64 还是 arm64。不写 `-Architecture` 也会停在这句。还没下载，也没安装。退出码是 18。下一步是换一台报出 x64 或 arm64 的电脑，再跑同一条命令。不要加 `-Architecture`。随这一版发出的 `Install-Muse.ps1`（ScriptVersion 2026-12-28）红字已经写出这一句下一步。",
        "- `This PC is x64, so -Architecture arm64 cannot be installed`（或相反）：去掉 `-Architecture` 再跑。",
        "- 最后一行 `Nothing was installed. Run the same command again without -WhatIf.`：这是还没装过这一版的 `-WhatIf` 预览，只打印会安装什么，没有安装。要装就只去掉 `-WhatIf` 再跑。原来带了 `-ReleaseTag` 时，这行改成 `without -WhatIf, and keep`，标签留下。`-WhatIf` 和 `-Online` 一起用会在下载前停下，退出码 25，预览不下载。已经是这一版时，预览改写 `Nothing changed`，并写去掉 `-WhatIf` 也不会再改。",
        "- 提示管理员阻止，或这是公司、学校电脑：要管理员允许，本镜像不能绕过。",
        "- 红字 `Muse <较高版本> is already installed`，并说不会用旧版本替换：这台电脑上的 Muse 更新。退出码是 51。这一版附带的 Install-Muse.ps1 才用这些数字。红字没有 `-ReleaseTag` 时，想装最新版就不要加 `-ReleaseTag`，已安装的版本不会被改掉。红字里有 `-ReleaseTag` 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 `-ReleaseTag` 的那一行再跑一次。",
        "- 红字 `Muse was not registered for this account`：当前账户没有登记成功。用同一个 Windows 账户再跑一次。管理员拦住时，要管理员允许，本镜像不能绕过。",
        "- 红字 `is registered for this account, not`：账户上登记的版本和这个文件夹里的安装包不是同一个，原来的应用不改。红字接着写 `did not replace the older copy` 时，是已有旧版没有被换掉，关掉 Muse 后再跑同一条命令。红字接着写不是这一份登记上的时，去掉 `-ReleaseTag` 再跑一次，装最新一版。",
        "- 窗口能开，里面却是一片白：在只有虚拟显卡的虚拟机里见过。换到普通电脑后，同一个已安装的包能显示欢迎页。",
        "- 开始菜单里没有 Muse，但脚本说已安装：普通窗口只登记跑这条命令的那个账户，用那个账户登录。管理员窗口会登记这台电脑上的每个账户。成功那一行写的是哪一种。",
        "",
        "上面这些对不上、窗口停住，或红字不在上面时：打开 <https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml>。这一步直接打开安装失败表单，不用再选模板。写上这一版的版本号（例如 `muse-app-6.33.100.0`）、窗口退出码、红字原句、Windows 版本，以及这台电脑是 x64 还是 arm64。不要贴账号、密码、令牌、聊天记录，也不要贴用户文件夹的完整路径。登录、账号和订阅问题不在这里处理。这里不承诺回复时间。",
        "",
        "## 校验",
        "",
        "在只放着这一份主包的文件夹里打开 PowerShell，整段复制。文件名不要用通配符，否则同目录里的旧包也会被算进去：",
        "",
        "```powershell",
        f"(Get-FileHash -Algorithm SHA256 -LiteralPath '.\\{note_code(filename)}').Hash.ToLowerInvariant()",
        f"Get-AuthenticodeSignature -LiteralPath '.\\{note_code(filename)}' | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate",
        "```",
        "",
        f"第一行打出来的是小写，应等于 `{note_code(sha256)}`。`Get-FileHash` 默认打出的是大写，不转成小写会对不上。`Format-List` 里 `Status` 应为 `Valid`，`StatusMessage` 应为 `Signature verified.`，`SignerCertificate` 的 `[Issuer]` 其 CN 应为 `Microsoft Marketplace CA`（后面是结尾、逗号或空格，`CAB` 不算），并且要有 `TimeStamperCertificate`。叶子证书的 `[Not After]` 可以早于今天；有时间戳且 `Status` 仍是 `Valid` 时，签名仍然有效。不要关掉证书检查。哈希对不上就不要安装。安装包由 Microsoft Store 签名，本仓库不修改原始二进制文件。",
        "",
        "## 声明",
        "",
        "本项目与 Meta、Microsoft 无关联。Muse 的账号、服务地区与功能可用性由 Meta 官方决定；"
        "本镜像不绕过账号、地区、授权或组织策略限制。若官方渠道可用，请优先使用 Microsoft Store。",
        "",
        "## English",
        "",
        f"Download first. Open **Assets** on this page and download the package whose name starts with `Facebook.Muse_` and ends with `.msixbundle` ({note_code(filename)}, {english_size_label}). Do not take the first row in that list. A name that starts with `uploading-` is a leftover temporary file, not an installer. The Files section below lists the 6 files to download and does not include these notes. **Assets** also lists `release-notes.md` and the two Source code archives GitHub adds (zip and tar.gz). An extra `uploading-` name is not one of those 6 and is not a file to download.",
        "The package to install is the one whose name starts with `Facebook.Muse_` and ends with `.msixbundle`.",
        "The runtimes are the `.appx` files whose names start with `Microsoft.WindowsAppRuntime.2_`. A normal 64-bit PC installs only the name that contains `_x64_`. An ARM PC installs only the name that contains `_arm64_`. Leave the other one uninstalled.",
        "Checking and installing also need `SHA256SUMS-windows.txt`, `release-manifest.json`, and `Install-Muse.ps1`. You do not need `release-notes.md`.",
        "",
        "After it is on disk, paste these two lines. Do not use a wildcard. Another package in the same folder would be included. The first line prints lowercase. That `Hash` must match the SHA-256 below character by character. `Get-FileHash` prints uppercase by default, so leaving it that way does not match. `Format-List` should show `Status : Valid`, `StatusMessage : Signature verified.`, a `SignerCertificate` `[Issuer]` whose CN is `Microsoft Marketplace CA` (then the end, a comma, or a space; `CAB` does not count), and a `TimeStamperCertificate`. A `[Not After]` date before today only means the leaf certificate expired. With a timestamp and `Status` still `Valid`, the signature is still good. Do not turn certificate checks off. If it does not match, do not install. Delete that file and download it again.",
        "",
        "```powershell",
        f"(Get-FileHash -Algorithm SHA256 -LiteralPath '.\\{note_code(filename)}').Hash.ToLowerInvariant()",
        f"Get-AuthenticodeSignature -LiteralPath '.\\{note_code(filename)}' | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate",
        "```",
        "",
        f"SHA-256: `{note_code(sha256)}`",
        "",
        "## This release",
        "",
        f"- Source: Microsoft Store (`{note_code(product['storeProductId'])}`), unmodified mirror",
        f"- Package identity: `{note_code(windows['packageMoniker'])}`",
        f"- Architectures: {architecture_list}",
        f"- Minimum Windows: `{note_code(windows['minWindowsVersion'])}`",
        f"- Package size: {english_size_label}",
        f"- SHA-256: `{note_code(sha256)}`",
        "",
        "## Files",
        "",
        *english_file_lines,
        "",
        f"Unofficial mirror of Muse for Windows {note_code(version)}. "
        "The package bytes are copied from the Microsoft Store and are not modified. "
        "This project is not affiliated with Meta or Microsoft. "
        "It does not bypass account, region, license, or organization policy. "
        "If the Microsoft Store is available, use that instead.",
        "",
        f"64-bit Windows 10 version {note_code(windows['minWindowsVersion'])} or newer, and Windows 11. A normal PC is x64. An ARM PC is arm64. 32-bit Windows cannot install this package. The minimum Windows version in this package's manifest is the one that counts. The Install-Muse.ps1 shipped with this release is the copy that uses these numbers. Below that line, the script stops with exit code 16. The files are already in the folder, and nothing is installed. If the manifest is missing, unreadable, or has no usable minimum Windows version, the exit code is 17 and this run did not compare the build. A normal window applies only to the Windows account you are using. To use it from another Windows account, run the same command again in a window signed in as that account. A normal window is enough; administrator is not required. Run as administrator registers Muse for every account on this PC, not only the account that opened that window.",
        "",
        "### Recommended: one command",
        "",
        "1. Open Start, type `PowerShell`, and open the blue **Windows PowerShell**. Administrator is not required.",
        "2. Paste the whole line below and press Enter. If red text shows `[R] Run once` and `[V] Never run`, press `R` and then Enter. That prompt is from Windows. Do not change the execution policy, and do not turn security software off.",
        "",
        "```powershell",
        "& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online",
        "```",
        "",
        "3. Click the window. Before you paste, the cursor should sit after a `PS C:\\...>` prompt. If red text shows `[R] Run once` and `[V] Never run`, press `R` and then Enter. Do not change the execution policy, and do not turn security software off.",
        f"4. The window continues on its own. It prints `Downloading release files from Happiness-J/muse-app-mirror (latest)...`. The next line is `This step saves the checksum list, then each package. A finished file that already matches is kept.` That line means it saves the checksum list first, then each package, and keeps a file that already matches. Then it prints `download` and a file name. The next line is `Still working on <file name>. A slow connection can sit here for several minutes. This is not stuck, and nothing is installed yet.` That line means this file is downloading. On a slow connection it can stay there for several minutes. That is not stuck, and nothing is installed yet. A progress line underneath moves forward while bytes are still arriving. Files are saved in `MuseAppMirror` inside your user folder (type `%USERPROFILE%\\MuseAppMirror` in the address bar to open it; the Muse package is {english_size_label}). When the other architecture's runtime is not already in that folder, it first prints `skip  <file name> (this PC is x64 or arm64, so that runtime is not downloaded)`. That is not a failure, and that file is not downloaded. A file that already matches is marked `keep  <file name> (already matches this release)`. A file already in the folder that does not match prints `replace  <file name> (the copy here does not match this release, so it will be downloaded again)`, then downloads again. This step ends with the green line `Downloaded packages for release latest. Next: checksums.`",
        "5. Then it prints `Verifying package checksums...`. Each downloaded file gets one `OK`. The other architecture's runtime prints `skip`, and that is not a failure. If a file does not match, it stops and does not install. A yellow warning says `This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.` It prints `Installing dependency ...` when this PC has no same-architecture runtime with Status Ok, or the installed copy is older, then `Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.` That line is the runtime, not Muse. Allow the prompt if Windows shows one. Only the same architecture, with Status Ok, and the same version or a newer one, prints `<runtime name> <version> (x64 or arm64, matching this PC) is already installed. Skipping that runtime.` A newer runtime of the other architecture does not count. A copy whose Status is not Ok is installed again.",
        "6. It then prints `Installing Facebook.Muse_...`. The script reads the registered package again. A normal window's green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` An administrator window instead says `for every account on this PC` and `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` Open Start and search for `Muse`. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram). Opening it means the install is done. If this version is already installed with Status Ok, it prints `Nothing changed`, which is also success. A registered copy whose Status is not Ok is installed again. With `-VerifyOnly`, the green line still says the checksums match, and the next line is `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` That is not an install.",
        "",
        "That command installs the **latest** version, which may be newer than the Release you are reading.",
        "",
        "### How to tell it installed",
        "",
        "- A normal window's green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` An administrator window instead says `for every account on this PC` and `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`",
        "- If this version is already installed with Status Ok, the green line is `Muse <version> is already installed (Status Ok). Nothing changed.` The next line is the same as a fresh install: a normal window says `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`, and an administrator window says `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` That is also success. A registered copy whose Status is not Ok is installed again.",
        "- Start menu search finds `Muse` and it opens. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram).",
        "- To check the version, run `Get-AppxPackage Facebook.Muse` in PowerShell. `Status` of `Ok` means Windows registered it. A normal window applies only to the Windows account you are using. If Start has no Muse but the script said it installed, sign in with that same Windows account. An administrator window registers every account on this PC. The success line says which one it was.",
        "",
        "### Already installed: a newer version, running it again, or removing it",
        "",
        f"These notes do not update Muse in the background, and they do not leave a scheduled task on your PC. This version is the number in the Asset file name that starts with `Facebook.Muse_` (this Release is `{note_code(version)}`). A line that is still reading, or that says it did not load, is not a version yet. There is a newer version only when that number is higher than the one in the Start menu.",
        "",
        "When the installed version is older and Status is Ok, paste the same whole line again to switch to the latest and do not add `-ReleaseTag`. Do not remove Muse first. The script reads the version registered for this account. An older one continues, prints `Installing Facebook.Muse_...`, then replaces Muse in place. After that, a normal window's green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` An administrator window instead says `for every account on this PC` and `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` Open Start and search for `Muse`. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram). The Start menu version changes. Removing it first is not required. Red text that says `did not replace the older copy` means the install finished and the older copy is still registered. That step is the one that says to close Muse and run again. This paragraph is not that step. Older Releases stay in this repository. Open Assets on those older tags and download the file whose name starts with `Facebook.Muse_` and ends with `.msixbundle`, not whichever row is first. Some older notes say to download only four files, or that the manifest is not needed. The copy shipped with `muse-app-7.16.0.0` or later stops on that offline install, and nothing is installed. The copy shipped with `muse-app-6.36.100.0` or earlier reads `SHA256SUMS-windows.txt` for an offline install and does not read release-manifest.json, so that file can be left out. Every one of those older tags stops when a file named by the checksum list is not in the folder. Using the Install-Muse.ps1 shipped with this release on an older tag also needs release-manifest.json in the same folder as the main package, both runtimes, SHA256SUMS-windows.txt, and Install-Muse.ps1. You do not need release-notes.md. To install an older one, remove Muse for this account first, then add `-ReleaseTag` and that older tag at the end of the same line, for example `-ReleaseTag muse-app-6.31.0.0`. The Install-Muse.ps1 shipped with this release is the copy that uses these numbers. If this PC already has a newer Muse, the script stops with exit code 51 and says it will not replace it with an older version. When the red text has no `-ReleaseTag`, the installed copy is left as it is. When the red text includes `-ReleaseTag` and that older tag, remove Muse for this account only, then run the same line again with that same `-ReleaseTag`.",
        "",
        "Run it again on the same version with Status Ok and the green line is `Muse <version> is already installed (Status Ok). Nothing changed.` The next line is the same as a fresh install: a normal window says `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`, and an administrator window says `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` That is success. Do not install again. A registered copy whose Status is not Ok is installed again. Run only one window for the same folder at a time. A second window stops and says `Another install is already using this folder.` That window did not download or install anything. Wait until the first window finishes, then run the same command again.",
        "",
        "To remove Muse for the current Windows account only (do not remove Windows App Runtime; other apps use it):",
        "",
        "```powershell",
        "Get-AppxPackage Facebook.Muse | Remove-AppxPackage",
        "```",
        "",
        "This removes the app for this account. Other Windows accounts are left as they are. This command does not delete the `MuseAppMirror` packages in your user folder. To install it again after that, paste the same whole line again. The script sees that this account has no Muse and prints `Installing Facebook.Muse_...`. After that, a normal window's green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` An administrator window instead says `for every account on this PC` and `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` Open Start and search for `Muse`. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram). After it is removed, delete the whole `MuseAppMirror` folder to clear those downloads. The next online install downloads the files again. An online install leaves the Muse package and this PC's runtime. Recent Muse packages are about 220 MB, and one runtime is about 50 MB, so the two together are about 270 MB. The number next to this version's package on the download page is this version's size. If Muse is still installed, that same folder can be deleted and Muse in the Start menu stays. A stopped download leaves its partial file in the Windows temp folder, not in `MuseAppMirror`. The script deletes that partial file when it fails, and it does not resume it.",
        "",
        "### Download this version yourself",
        "",
        "1. From Assets on this page, download these files into one new folder: the `.msixbundle` whose name starts with `Facebook.Muse_`, both `.appx` files whose names start with `Microsoft.WindowsAppRuntime.2_` (one `_x64_`, one `_arm64_`), `SHA256SUMS-windows.txt`, `release-manifest.json`, and `Install-Muse.ps1`. You do not need `release-notes.md`.",
        "2. Click that folder's address bar, type `powershell`, press Enter, and paste the line below. Do not add `-Online`.",
        "",
        "```powershell",
        f"powershell -ExecutionPolicy Bypass -File .\\{INSTALL_SCRIPT_NAME}",
        "```",
        "",
        "3. The script checks every file against `SHA256SUMS-windows.txt` and stops without installing if one does not match. The Install-Muse.ps1 shipped with this release reads `release-manifest.json`. A folder without it stops the script. The red text names that file, and nothing is installed. It then installs only the runtime that matches this PC, then Muse. A normal window ends with the green `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` An administrator window instead says `for every account on this PC` and `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` Open Start and search for `Muse`. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram).",
        "4. Without the script: double-click the `.appx` whose name contains `_x64_` first (the `_arm64_` one on an ARM PC), then double-click the `.msixbundle`. The main package alone is refused because the runtime is missing. Open Start and search for `Muse`. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram). A failed sign-in, a region limit, a white window, or Muse missing from the Start menu is the official app or this Windows install. This mirror cannot change that, and it cannot bypass it.",
        "",
        "- Exit code: when the window ends with `Success:`, the process exit code is 0. That includes a finished install, the same version already installed with Status Ok, and a `-VerifyOnly` check that passed. `-WhatIf` only previews, and its exit code is also 0. The Install-Muse.ps1 shipped with this release is the copy that uses these numbers. When red text stops the script, the code is not 0, and different causes use different numbers: 10 is 32-bit Windows; 11 is the other architecture; 12 is a URL that is not https or a repository name that is not owner/name; 13 is a tag that is not a release name; 14 is another window using this folder, or the lock file could not be created in the temp folder; 15 is the checksum file was not found; 16 is this PC's build is below the manifest; 17 is the manifest could not be compared; 18 is this PC's architecture was not recognized; 20 is the tag check could not reach GitHub; 21 is no such tag; 22 is proxy HTTP 407; 23 is GitHub HTTP 403 or 429; 24 is another HTTP status for the tag check; 30 is a download that stopped; 31 is a byte count that does not match, or the manifest lists no size; 32 is a download that did not land as a file; 33 is a folder that refused the write; 34 is a full disk; 35 is another save or folder failure, and a path that is too long means pick a shorter folder; Chinese characters and spaces in the name are fine; 36 is less than 700 MB free; 38 is the file being saved is open in another program; 37 is the file list could not be read; 40 is a checksum line in the wrong shape; 41 is a checksum name with a path, or a name that starts or ends with `.`; 42 is a missing file, that file is 0 bytes, or that name is a folder; 43 is a SHA-256 mismatch, or the checksum list and release-manifest.json give different hashes for the same file; 46 is a recorded signature that is not Valid or Pkcs7Verified, a signer that is not Microsoft Marketplace CA, Get-AuthenticodeSignature missing or failing, a live status that is not Valid, or a live signer that is not Microsoft Marketplace CA; 44 is a checksum list that does not name the main package; 45 is the manifest is missing, unreadable, or has no usable package name, so this script cannot tell which file is the main package; 50 is the runtime was not installed, or this account still has no same-architecture runtime with Status Ok; 51 is a newer Muse already installed; 52 is the main package was not installed; 53 is not registered for this account; 54 is the registered copy is not this package. A bad parameter exits 19, and nothing is downloaded or installed: `-Help` becomes `-?`; an unknown parameter is dropped; a missing value is filled in or that parameter is dropped; `-Architecture` stays `auto`, `x64`, or `arm64`; a repeated parameter is written once; a bare extra word is left off; the short `-On` names the full `-Online`, and the next step is `-Online`. When the execution policy blocks the script file before it starts, the repository script names the next step and exits 26. Follow the red text above.",

        "### Common errors",
        "",
        "- Red text says `-Repository`, the repository name, then `is not owner/name`: `-Repository` has to be two pieces with one slash between them, as this repository is. A space, a web address, or an extra piece is not that form. The script stops. Nothing was downloaded and nothing was installed. To install this mirror, run the same command again and leave the repository parameter off.",
        "- `-ReleaseTag` is not a release name: the tag has to match the Release page, for example `-ReleaseTag muse-app-6.33.100.0`. A space, slash, or question mark is not a tag. The script stops. Nothing was downloaded and nothing was installed. To install the latest, run the same command again without `-ReleaseTag`.",
        "- `-ReleaseTag` and `was not found`: the name is allowed, but this repository has no release with that tag. Nothing was downloaded and nothing was installed. Use the tag from the Release page, for example `-ReleaseTag muse-app-6.33.100.0`, or run the same command again without `-ReleaseTag`. Red text that says `does not mean the tag is missing` means the tag may still exist. If GitHub could not be reached, or GitHub limited the request, wait, then run the same command again. Red text that says `Could not read the GitHub response` is also exit code 20: the GitHub status was not three digits. Check the network, then run the same command again. That line does not include a local path. Another status such as HTTP 500 is exit code 24: check the network, then run the same command again, and do not turn certificate checking off. HTTP 407 means this network's proxy refused it. Sign in to that proxy, or ask whoever runs this network to allow github.com, then run the same command again in this window. Do not turn certificate checking off, and do not open another window with Run as administrator.",
        "- `Not enough free disk space`: the download has not started, and free space is under 700 MB. Free at least 700 MB and run the same command again. Nothing was installed. Red text that says `disk is full` while saving or downloading is the other sentence: free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. Only exit code 36 says at least 700 MB.",
        "- `Could not save` or `Could not create the download folder` because the folder refused the write: use a folder you can write, or add `-Destination`.",
        "- `Could not save` or `Could not create the download folder`, and the red text says `path is too long`: this folder's path is too long for Windows to save the file. Pick a shorter folder, or add `-Destination` and name a short folder such as `C:\\MuseAppMirror`. Chinese characters and spaces in the folder name are fine. Nothing was installed. The `Install-Muse.ps1` shipped with this release still puts a path that is too long in the same sentence as any other save failure.",
        "- `Could not save` and the red text says `another program has that file open`: the file being saved is open in another program. File Explorer preview or antivirus scanning this folder is the usual case. Close Muse, close preview for this folder, wait until the scan finishes, and run the same command again in this window. Do not turn security software off. Files that already match are kept. Nothing was installed. The `Install-Muse.ps1` shipped with this release uses exit code 38 for this sentence. It does not put a file that is in use in the same sentence as any other save failure.",
        "- `SHA256SUMS-windows.txt` was not found, or `Missing file`: a file named by the checksum list is not in the same folder. Download them all again.",
        "- `Invalid checksum line`: one line is not a 64-character hash, two spaces, and one file name, so this list cannot be used. An online install stops before the packages download. An offline check stops too. Nothing is installed. Run the same command again. If it comes back, download `SHA256SUMS-windows.txt` again into the same folder and do not add `-Online`.",
        "- `Checksum entry is not a plain file name`: a file name in the checksum list includes a path, or starts or ends with `.`, instead of naming one file in this folder, so this list cannot be used. An online install stops before the packages download. An offline check stops too. Nothing is downloaded and nothing is installed. Download `SHA256SUMS-windows.txt` again into the same folder and do not add `-Online`.",
        "- Red text says the checksum list does not name the main package. The red text is `SHA256SUMS-windows.txt does not name a`, then this release's package name and `msixbundle`. The checksum list does not name this release's main package. That file name starts with the package name and an underscore, and ends with `.msixbundle`. This list cannot be used to install. The check stops and nothing is installed. Download `SHA256SUMS-windows.txt`, `release-manifest.json`, and that main package into the same folder and do not add `-Online`.",
        "- `SHA-256 mismatch`, or `Missing file listed` names a file that is not the name on the Release page: the red text names the file. Look in this folder for that original name, and for an extra piece such as the browser's `(1)` or a mark added when security software held the file aside. That is not this file. Do not turn security software off, and do not change the execution policy. Stop there. Download the file named in the red text again from the Release page, under its original name, into the same folder, then run the same command again. The script does not install when the check fails.",
        "- `Could not download`: a package download stopped. The script already tried 6 times, and each try starts over. It does not resume a partial file. When the window stops on the red line, the unfinished download was removed. Pressing Ctrl+C while the download is still moving leaves no red line, and that unfinished temp file is removed too. A file that already matches is marked `keep` and is not downloaded again. Nothing was installed. The number after `curl.exe exit` is this attempt. `exit 22` with `407` above it means this network's proxy refused the download. Sign in to that proxy, or ask whoever runs this network to allow github.com, then run the same command again in this window. `403` or `429` means GitHub refused or limited it. Wait, then run the same command again. `exit 60` means the TLS certificate check failed. Stop there. Do not turn certificate checking off, and do not bypass this network's policy. Ask whoever runs this network to fix the TLS certificate, then run the same command again in this window. That is not a full disk, and it is not a missing release. `exit 23` is the download that could not be written because the disk is full. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. The `Install-Muse.ps1` shipped with this release splits these by the `curl.exe` exit code. `exit 22` names only the proxy and the limit, `exit 60` names only the certificate, and `exit 23` names only the disk. It does not name 407, 403, 429, `exit 60`, and `exit 23` in one sentence.",
        "- Red text says `Downloaded` and a file name, then says the byte count is not what `the release lists`: that file is shorter or longer than this release. The unfinished download was removed, and nothing was installed. Run the same command again. Files that already match stay.",
        "- Red text says `Downloaded` and a file name, then says `is 0 bytes`: The Install-Muse.ps1 shipped with this release is the copy that has this sentence. that file is empty, and nothing was installed. Run the same command again. If it stays that way, download the complete files from Assets on this page and do not add `-Online`. Do not install a 0-byte file.",
        "- `does not list a size`: this release's manifest does not say how big that file is, so it is not downloaded and nothing is installed. Download the complete files from Assets on this page and do not add `-Online`.",
        "- Red text says `Download for` and a file name, then says `did not produce a file`: The Install-Muse.ps1 shipped with this release is the copy that adds, after that sentence, that nothing was installed, to run the same command again, and that files that already match stay. That download did not land as a file. Nothing was installed. Run the same command again. Files that already match stay.",
        "- Red text shows `[R] Run once` and `[V] Never run`: Windows is asking whether to run this internet script once. Press `R` and then Enter. That allows this one time. Do not change the execution policy, and do not turn security software off. Pressing `V` remembers the choice and skips the question later. This page cannot turn that prompt off for you.",
        "- The browser marks `.msixbundle` or `.ps1` as blocked, or Windows says `Windows protected your PC`: the browser or Windows security stopped this file from the web. Stop there. Do not install it, and do not turn security software off. Use the one-line command above instead. That command downloads from this repository's GitHub Release, and the package is still signed by the Microsoft Store.",
        "- The copy did not succeed: the line beside the button stays `Not copied. Select the whole line above and copy it.` The button stays `Copy`. Drag across the whole line above and press `Ctrl+C`. Windows PowerShell and PowerShell 7 both accept that line. Do not change the quotes, and do not add spaces. If the window is still red, use the manual download above and do not add `-Online`.",
        "- Red text stops on `irm` before `Downloading release files`: the install script itself was not downloaded, so the install has not started. Check the network and paste the same line again. If it still stops there, use the manual download above and do not add `-Online`.",
        "- `Could not read release-manifest.json`: the file list was not read, and nothing was installed. Run the same command again, or use the manual download above without `-Online`.",
        "- A yellow warning says `No dependency packages for architecture`: the check already passed, but this folder has no runtime whose name matches this PC (`_x64__` or `_arm64__`, two underscores after the architecture). That yellow line is not a failure, and the script does not stop: it continues and installs the main package. If only the main package is left, Windows later says a component is missing. Download that `.appx` from the Release into the same folder, then run the command again and do not add `-Online`.",
        "- Red text stops on `Installing dependency` and says the runtime was not installed, or this account still has no same-architecture runtime with Status Ok: Muse was not installed either, and the apps already on this PC stay as they are. Red text that says `confirmation was canceled` means the confirmation was canceled, not that an administrator blocked it. Run the same command again in this window and confirm that prompt. Do not open another window with Run as administrator. Red text that says `does not have permission` means this account cannot install it. An administrator has to allow it, then run the same command again in this window. This mirror cannot bypass that. Any other failure is run the same command again. The script looks at whether this Windows account can see a same-architecture runtime with Status Ok. That is not the same as this whole PC having no runtime. It still prints Installing dependency when this account cannot see one, even if another account already has it. On 2026-12-18 the existing x64 virtual machine could not remove the machine-wide runtime (deployment log 0x80073D02 / DynamicDependenciesInUse). That is not a failure of this step. Do not delete system files or edit the registry to force it. The script skips this step only for the same architecture, with Status Ok, at the same version or a newer one. Only the other architecture, or a Status other than Ok, installs this copy again. When the red text includes `HRESULT 0x80070005` or `PackagesInUseClosed`, Muse is still open, or the Windows deployment service is busy. That is not a missing component. The Install-Muse.ps1 shipped with this release is the copy that has this sentence. Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The original HRESULT stays in the red text.",
        "- Red text stops on `Installing Facebook.Muse` and says `Muse was not installed`: the main package was not installed in this step, and the Muse already on this PC stays as it is. Red text that says `confirmation was canceled` means the confirmation was canceled, not that an administrator blocked it. Run the same command again in this window and confirm that prompt. Do not open another window with Run as administrator. Red text that says `does not have permission` means this account cannot install it. An administrator has to allow it, then run the same command again in this window. This mirror cannot bypass that. Any other failure is install the `.appx` whose name matches this PC, then run the same command again. When the red text includes `HRESULT 0x80070005` or `PackagesInUseClosed`, Muse is still open, or the Windows deployment service is busy. The Install-Muse.ps1 shipped with this release is the copy that has this sentence. Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The original HRESULT stays in the red text.",
        "- `This PC is Windows build`, and it says `needs Windows build`: The Install-Muse.ps1 shipped with this release is the copy that has this sentence. this PC's Windows build is older than the minimum Windows version in this package's manifest. The exit code is 16. The Install-Muse.ps1 shipped with this release is the copy that uses these numbers. The files are already in the folder, nothing is installed, and apps already on this PC stay as they are. Use a PC that meets that line, then run the same command again. Do not change `-Architecture`. The `Install-Muse.ps1` shipped with this release stops, and the red text says `Do not change -Architecture`, so leave `-Architecture` unchanged. If the manifest is missing, unreadable, or has no usable minimum Windows version, the exit code is 17, this run did not compare the build, and nothing is installed.",
        "- `This PC is 32-bit (x86)`: this PC is 32-bit Windows. Leaving off `-Architecture` stops on this same line. Nothing was downloaded and nothing was installed. The next step is a 64-bit PC. Do not add `-Architecture x64` and run this command again on this PC. The `Install-Muse.ps1` shipped with this release stops on this line, and the red text says `Do not add -Architecture x64`, so do not add `-Architecture x64`.",
        "- `running scripts is disabled`, or `not digitally signed`: the PowerShell execution policy blocked this `.ps1` before the script started. Nothing was downloaded and nothing was installed. Paste the one-line command into the window that is already open, or run this file once with `powershell -ExecutionPolicy Bypass -File .\\Install-Muse.ps1`. Do not run `Set-ExecutionPolicy`, and do not turn security software off. The `Install-Muse.ps1` shipped with this release has not started; the window shows only Windows' own sentence.",
        "- Red text says `Windows marked the downloaded Install-Muse.ps1`: the browser marked the downloaded script. That is not an execution-policy block. At `[R] Run once` and `[V] Never run`, press `R` and Enter. That runs this copy once. Do not change the execution policy, and do not turn security software off.",
        "- `processor architecture was not recognized`: the script could not tell whether this PC is x64 or arm64. Leaving off `-Architecture` stops on this same line. Nothing was downloaded and nothing was installed. The exit code is 18. The next step is a PC that reports x64 or arm64, then the same command again. Do not add `-Architecture`. The `Install-Muse.ps1` shipped with this release (ScriptVersion 2026-12-28) already names that next step.",
        "- `This PC is x64, so -Architecture arm64 cannot be installed` (or the reverse): run the command again without `-Architecture`.",
        "- The last line `Nothing was installed. Run the same command again without -WhatIf.`: that was a `-WhatIf` preview when this version is not already installed. It only printed what would be installed. Nothing was installed. Run the same command again and remove only `-WhatIf`. When that command also had `-ReleaseTag`, the line instead says `without -WhatIf, and keep`, and the tag stays. `-WhatIf` with `-Online` stops before any download, at exit 25, because a preview does not download. When this version is already installed, the preview says `Nothing changed` and says that running the same command again without `-WhatIf` changes nothing.",
        "- An administrator blocked the install, or this is a work or school PC: an administrator has to allow it. This mirror cannot bypass that.",
        "- Red text says `Muse <newer version> is already installed` and says Windows will not replace it with an older one: this PC already has a newer Muse. The exit code is 51. The Install-Muse.ps1 shipped with this release is the copy that uses these numbers. When the red text has no `-ReleaseTag`, do not add `-ReleaseTag` to install the latest, and the installed copy is left as it is. When the red text includes `-ReleaseTag` and that older tag, remove Muse for this account only, then run the same line again with that same `-ReleaseTag`.",
        "- Red text says `Muse was not registered for this account`: this account did not get the package. Run the command again from the same Windows account. If an administrator blocked it, an administrator has to allow it. This mirror cannot bypass that.",
        "- Red text says `is registered for this account, not`: the Muse version registered for this account is not the package in this folder. Apps already on this PC stay as they are. When the red text then says `did not replace the older copy`, an older copy is still registered, so close Muse and run the same command again. When it says that package was not the one Windows registered, run the command again without `-ReleaseTag` to install the latest release.",
        "- The window opens but the inside stays white: that happened on a virtual machine whose only graphics adapter was a basic virtual one. On a normal PC, the same installed package showed the welcome page.",
        "- Start has no Muse, but the script said it installed: a normal window registers only the account that ran it, so sign in with that same Windows account. An administrator window registers every account on this PC. The script's success line says which one it was.",
        "",
        "If none of the notes above match, the window stays still, or the red text is not listed: open <https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml>. That opens the install-failure form directly. There is no template list to choose from. Include this release version (for example `muse-app-6.33.100.0`), the window exit code, the red text as printed, the Windows version, and whether this PC is x64 or arm64. Do not include an account, a password, a token, chat history, or the full path of your user folder. Sign-in, account, and subscription questions are not handled here. This page does not promise a reply time.",
        "",
        "## Verify",
        "",
        "Open PowerShell in a folder that contains only this main package, then paste both lines. Do not use a wildcard. A wildcard also includes an older package in the same folder:",
        "",
        "```powershell",
        f"(Get-FileHash -Algorithm SHA256 -LiteralPath '.\\{note_code(filename)}').Hash.ToLowerInvariant()",
        f"Get-AuthenticodeSignature -LiteralPath '.\\{note_code(filename)}' | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate",
        "```",
        "",
        f"The first line prints lowercase. That `Hash` must equal `{note_code(sha256)}`. `Get-FileHash` prints uppercase by default, so leaving it that way does not match. With `Format-List`, `Status` must be `Valid`, `StatusMessage` must be `Signature verified.`, the `SignerCertificate` `[Issuer]` CN must be `Microsoft Marketplace CA` (then the end, a comma, or a space; `CAB` does not count), and `TimeStamperCertificate` must be present. A leaf `[Not After]` date may be before today. With a timestamp and `Status` still `Valid`, the signature is still good. Do not turn certificate checks off. If it does not match, do not install. The package is signed by the Microsoft Store. This repository does not modify the original binary.",
        "",
        "## Notice",
        "",
        "This project is not affiliated with Meta or Microsoft. "
        "Muse accounts, service regions, and feature availability are decided by Meta. "
        "This mirror does not bypass account, region, license, or organization policy. "
        "If the Microsoft Store is available, use that instead.",
        "",
    ]
    return "\n".join(lines)


def package_filename(role: str, package: dict) -> str:
    suffix = ".msixbundle" if role == "main" or package.get("bundle") else ".appx"
    return f"{package['packageMoniker']}{suffix}"


def download_resolved_packages(
    out_dir: Path,
    resolution: dict,
    verified: dict[str, dict],
    download=download_to_file,
    sign=get_authenticode_signature,
) -> None:
    packages = [("main", resolution["main"])] + [
        ("dependency", dependency) for dependency in (resolution.get("dependencies") or [])
    ]
    current_monikers = {package["packageMoniker"] for _, package in packages}
    for moniker in list(verified):
        record = verified[moniker]
        if moniker not in current_monikers or not (out_dir / record["fileName"]).exists():
            del verified[moniker]
    for role, package in packages:
        moniker = package["packageMoniker"]
        if moniker in verified:
            continue
        filename = package_filename(role, package)
        destination = out_dir / filename
        print(f"[mirror] downloading {filename}", flush=True)
        try:
            content_length = download(package["url"], destination, filename, attempts=1)
            sha256 = sha256_file(destination)
            signature = sign(destination)
        except Exception:
            # A failed hash or signature must not leave a file that the next
            # attempt treats as already verified.
            verified.pop(moniker, None)
            if destination.exists():
                destination.unlink()
            raise
        verified[moniker] = {
            "fileName": filename,
            "contentLength": content_length,
            "sha256": sha256,
            "signature": signature,
        }


def mirror_packages(
    *,
    product_id: str,
    package_identity: str,
    out_dir: Path,
    release_tag: str = "",
    expected_version: str = "",
    attempts: int = 3,
    resolve=resolve_store_packages,
    download=download_to_file,
    sign=get_authenticode_signature,
    catalog=fetch_display_catalog,
    sleep=time.sleep,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    verified: dict[str, dict] = {}
    resolution: dict | None = None
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        try:
            resolution = resolve(
                product_id,
                package_identity,
                architecture="neutral",
                include_dependencies=True,
            )
            download_resolved_packages(out_dir, resolution, verified, download=download, sign=sign)
            last_error = None
            break
        except Exception as error:
            last_error = error
            print(f"[mirror] attempt {attempt}/{attempts} failed: {error}", file=sys.stderr, flush=True)
            if attempt < attempts:
                sleep(5 * attempt)

    if resolution is None or last_error is not None:
        raise RuntimeError(f"failed to mirror Muse packages after {attempts} attempts: {last_error}")

    main_package = resolution["main"]
    main_record = verified[main_package["packageMoniker"]]
    main_path = out_dir / main_record["fileName"]
    bundle_info = inspect_bundle(
        main_path,
        package_identity,
        main_package["version"],
        main_record["signature"],
    )
    dependency_records = build_dependency_records(out_dir, resolution, verified)
    verify_declared_dependencies(bundle_info, dependency_records)

    catalog_info: dict | None = None
    try:
        catalog_info = catalog(product_id)
        if catalog_info.get("catalogPackageMoniker") == main_package["packageMoniker"]:
            catalog_info["hashChecked"] = True
            if str(catalog_info.get("hashAlgorithm", "")).upper() == "SHA256" and catalog_info.get("hash"):
                catalog_sha256 = base64_sha256_to_hex(catalog_info["hash"])
                catalog_info["hashMatchesResolved"] = catalog_sha256.lower() == main_record["sha256"].lower()
                if not catalog_info["hashMatchesResolved"]:
                    raise RuntimeError("downloaded bundle SHA-256 does not match DisplayCatalog hash")
            else:
                catalog_info["hashMatchesResolved"] = None
        else:
            catalog_info["hashChecked"] = False
            catalog_info["hashMatchesResolved"] = None
        catalog_info.pop("hash", None)
    except Exception as error:
        if catalog_info and catalog_info.get("hashChecked"):
            raise
        print(f"[mirror] warning: could not read DisplayCatalog metadata: {error}", file=sys.stderr, flush=True)
        catalog_info = None

    package_version = str(bundle_info["version"])
    resolved_release_tag = release_tag.strip() or f"muse-app-{package_version}"
    assert_release_versions_consistent(
        expected_version.strip() or package_version,
        resolved_release_tag,
        package_version,
    )
    manifest = build_manifest(
        product_id=product_id,
        package_identity=package_identity,
        resolution=resolution,
        main_record=main_record,
        dependency_records=dependency_records,
        bundle_info=bundle_info,
        catalog_info=catalog_info,
        release_tag=resolved_release_tag,
    )

    validate_release_manifest(manifest)
    manifest_path = out_dir / "release-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    checksum_entries = [(main_record["fileName"], main_record["sha256"])]
    checksum_entries.extend((record["fileName"], record["sha256"]) for record in dependency_records)
    write_checksums(out_dir, checksum_entries)

    install_script_source = ROOT / "scripts" / "install-windows.ps1"
    if install_script_source.exists():
        shutil.copy2(install_script_source, out_dir / INSTALL_SCRIPT_NAME)

    (out_dir / "release-notes.md").write_text(render_release_notes(manifest), encoding="utf-8")

    summary = {
        "version": package_version,
        "releaseTag": resolved_release_tag,
        "mainFile": main_record["fileName"],
        "bundleSha256": main_record["sha256"],
        "dependencies": [record["fileName"] for record in dependency_records],
        "manifest": manifest_path.name,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def github_asset_filename(filename: str) -> str:
    """GitHub stores "~" in an uploaded name as "."; use the stored name."""
    return filename.replace("~", ".")


def install_script_version_stamp(script: str) -> str:
    """Return the dated stamp on the second line of the install script.

    The published asset is a copy of ``scripts/install-windows.ps1`` made while
    that release is built. A later edit of the repository script does not
    change an already published asset. The stamp is how the publish checklist
    tells those two copies apart before an upload is planned.
    """
    lines = script.splitlines()
    if len(lines) < 2 or not lines[1].startswith("# ScriptVersion: "):
        raise RuntimeError("install script has no ScriptVersion stamp")
    stamp = lines[1].removeprefix("# ScriptVersion: ").strip()
    if len(stamp) != 10 or stamp[4] != "-" or stamp[7] != "-" or not stamp.replace("-", "").isdigit():
        raise RuntimeError(f"install script ScriptVersion is not a date: {stamp}")
    return stamp


# The repository install script and its published copy are small text files.
# A larger file is not that script and is not loaded into the publish check.
INSTALL_SCRIPT_MAX_BYTES = 1024 * 1024


def install_script_text_file(path: Path) -> str:
    """Read one install script, and stop past one mebibyte.

    ``scripts/install-windows.ps1`` and a published ``Install-Muse.ps1`` are
    small. A longer file is not decoded, and it is not this checkout's script.
    """
    size = Path(path).stat().st_size
    if size > INSTALL_SCRIPT_MAX_BYTES:
        raise RuntimeError(f"{Path(path).name} is more than {INSTALL_SCRIPT_MAX_BYTES} bytes")
    return Path(path).read_text(encoding="utf-8")


def install_script_text(script: str) -> str:
    """Compare install scripts without treating CRLF as a different script.

    GitHub Release assets copied from Windows are CRLF. The repository file is
    LF. A user running the one-line command gets the Release bytes, so content
    that still differs after newline normalization is a real script lag.
    """
    return script.replace("\r\n", "\n").replace("\r", "\n")


def published_install_script_matches_repository(published_text: str, source_text: str | None = None) -> bool:
    """Return whether a Release asset is this checkout's install script.

    ``ScriptVersion`` alone is not enough. The published ``muse-app-7.19.0.0``
    asset and ``scripts/install-windows.ps1`` share ``2026-12-24`` while the
    body differs. Newline differences do not count.
    """
    if source_text is None:
        source = ROOT / "scripts" / "install-windows.ps1"
        if not source.is_file():
            raise RuntimeError("repository install script is missing")
        source_text = install_script_text_file(source)
    return install_script_text(published_text) == install_script_text(source_text)


def release_install_script_matches_repository(directory: Path) -> None:
    """Stop when Install-Muse.ps1 is not this checkout's install script.

    The one-line install downloads the Release asset, not the file on main.
    Publishing a copy whose ScriptVersion or bytes differ from
    ``scripts/install-windows.ps1`` would ship the lag again. A directory with
    no install script is left to the empty-file and checksum checks.
    """
    published = Path(directory) / INSTALL_SCRIPT_NAME
    if not published.is_file():
        return
    source = ROOT / "scripts" / "install-windows.ps1"
    if not source.is_file():
        raise RuntimeError("repository install script is missing")
    published_text = install_script_text_file(published)
    source_text = install_script_text_file(source)
    published_stamp = install_script_version_stamp(published_text)
    source_stamp = install_script_version_stamp(source_text)
    if published_stamp != source_stamp or not published_install_script_matches_repository(published_text, source_text):
        raise RuntimeError(
            f"Install-Muse.ps1 is ScriptVersion {published_stamp}, not the repository script {source_stamp}"
        )


def prepare_github_asset_names(directory: Path) -> list[tuple[str, str]]:
    """Rename local files the way the publish step does before planning uploads.

    A name that contains "~" is renamed to the same name with ".". The same
    strings are replaced in the checksum list, manifest, and release notes.
    Those three files must name the same packages before any upload is planned,
    including when no name contains "~". A missing checksum list, manifest, or
    notes file stops before any upload is planned. An empty file, or a file that
    is not in the checksum list, stops here. A manifest that is not one JSON
    object stops here too. Each package named by the checksum
    list must also be the bytes sitting next to it, and the manifest must give
    that same size. The manifest and notes themselves must be those listed bytes too.
    When the checksum list also names ``Install-Muse.ps1``, that file must be
    those listed bytes. ``Install-Muse.ps1`` must be this checkout's ``scripts/install-windows.ps1``,
    including the ScriptVersion stamp. Returns the published name and the local
    path for each file.
    """
    directory = Path(directory)
    renamed: list[tuple[str, str]] = []
    for path in sorted(directory.iterdir(), key=lambda item: item.name.lower()):
        if not path.is_file() or "~" not in path.name:
            continue
        published = github_asset_filename(path.name)
        target = directory / published
        if target.exists():
            raise RuntimeError(f"GitHub asset name {published} already exists")
        path.rename(target)
        renamed.append((path.name, published))
    if renamed:
        for metadata_name in ("release-manifest.json", "release-notes.md"):
            metadata_path = directory / metadata_name
            if not metadata_path.is_file():
                continue
            metadata = metadata_path.read_text(encoding="utf-8")
            for original, published in renamed:
                metadata = metadata.replace(original, published)
            metadata_path.write_text(metadata, encoding="utf-8", newline="\n")
        checksum_path = directory / "SHA256SUMS-windows.txt"
        if checksum_path.is_file():
            checksums = checksum_path.read_text(encoding="utf-8")
            for original, published in renamed:
                checksums = replace_checksum_filename(checksums, original, published)
            checksum_path.write_text(checksums, encoding="utf-8", newline="\n")
    manifest_path = directory / "release-manifest.json"
    notes_path = directory / "release-notes.md"
    checksum_path = directory / "SHA256SUMS-windows.txt"
    required = (
        ("SHA256SUMS-windows.txt", checksum_path),
        ("release-manifest.json", manifest_path),
        ("release-notes.md", notes_path),
    )
    missing = [name for name, candidate in required if not candidate.is_file()]
    if missing:
        raise RuntimeError("release metadata is missing: " + ", ".join(missing))
    release_metadata_match_checksums(directory, checksum_path.read_text(encoding="utf-8"))
    release_install_script_matches_repository(directory)
    for name, candidate in required:
        if candidate.stat().st_size == 0:
            raise RuntimeError(f"release file is empty: {name}")
    try:
        parsed = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise RuntimeError("release manifest is not JSON") from error
    if not isinstance(parsed, dict):
        raise RuntimeError("release manifest is not a JSON object")
    manifest = parsed
    notes = notes_path.read_text(encoding="utf-8")
    checksums = checksum_path.read_text(encoding="utf-8")
    release_notes_match_metadata(manifest, notes, checksums)
    release_directory_matches_checksums(directory, checksums)
    release_files_match_checksums(directory, manifest, checksums)
    return [
        (path.name, str(path))
        for path in sorted(directory.iterdir(), key=lambda item: item.name.lower())
        if path.is_file()
    ]


def release_directory_matches_checksums(directory: Path, checksums: str) -> None:
    """Stop when a publishable file is empty or is not named by the checksum list.

    The install script, checksum list, manifest, and notes are published with
    the packages but are not package lines. Anything else that is not in the
    list, and any file of zero bytes, is not uploaded. A missing listed file
    stays with the earlier text check.
    """
    directory = Path(directory)
    listed = set()
    for line in checksums.splitlines():
        if not line.strip():
            continue
        _digest, separator, filename = line.partition("  ")
        if separator and filename:
            listed.add(filename)
    allowed = set(listed)
    allowed.update({INSTALL_SCRIPT_NAME, "SHA256SUMS-windows.txt", "release-manifest.json", "release-notes.md"})
    for path in directory.iterdir():
        if not path.is_file():
            continue
        if path.stat().st_size == 0:
            raise RuntimeError(f"release file is empty: {path.name}")
        if path.name not in allowed:
            raise RuntimeError(f"release file is not in the checksum list: {path.name}")


def replace_checksum_filename(checksums: str, original: str, published: str) -> str:
    """Replace one checksum filename without touching the digest beside it."""
    updated = []
    for line in checksums.splitlines():
        digest, separator, filename = line.partition("  ")
        if separator and filename == original:
            updated.append(f"{digest}  {published}")
        else:
            updated.append(line)
    trailing = "\n" if checksums.endswith("\n") else ""
    return "\n".join(updated) + trailing



def unused_upload_name(filename: str, occupied: set[str], temporary_name, attempts: int = 8) -> str:
    """Pick a temporary name that is not already an asset or another upload.

    Only the accepted name is added to ``occupied``. A rejected candidate is
    left untouched, including when it is another file's final name.
    """
    tries = 0
    while tries < attempts:
        tries += 1
        candidate = temporary_name(filename)
        blocked = candidate in occupied or candidate.startswith(".")
        if blocked:
            continue
        occupied.add(candidate)
        return candidate
    raise RuntimeError(f"could not choose an unused upload name for {filename}")


def release_metadata_match_checksums(directory: Path, checksums: str) -> None:
    """Stop when the manifest, notes, or named install script are not the listed bytes.

    A missing line or a missing file stays with the text check. A listed file
    whose digest is not 64 hex characters, or whose bytes differ, stops the plan.
    The install script is included when the checksum list names it. A list that
    does not name it still publishes the script next to the packages.
    """
    directory = Path(directory)
    for filename in ("release-manifest.json", "release-notes.md", INSTALL_SCRIPT_NAME):
        digest = checksum_digest_for(checksums, filename)
        if digest is None:
            continue
        listed = digest.lower()
        if len(listed) != 64 or any(character not in "0123456789abcdef" for character in listed):
            raise RuntimeError("checksum list does not match release manifest")
        metadata = directory / filename
        if metadata.is_file() and sha256_file(metadata) != listed:
            raise RuntimeError(f"metadata bytes do not match checksum list: {filename}")


def checksum_digest_for(checksums: str, filename: str) -> str | None:
    """Return the digest listed for one plain file name, if the list names it."""
    for line in checksums.splitlines():
        if not line.strip():
            continue
        digest, separator, listed = line.partition("  ")
        if separator and listed == filename:
            return digest
    return None


def release_files_match_checksums(directory: Path, manifest: dict, checksums: str) -> None:
    """Stop when a package named by the checksum list is not the listed bytes.

    A name that is not a file here is left for the text check. The install
    script and release notes are not packages.
    """
    windows = manifest["windows"]
    package_names = {windows["fileName"]}
    package_names.update(item["fileName"] for item in windows.get("dependencies") or [])
    directory = Path(directory)
    for line in checksums.splitlines():
        if not line.strip():
            continue
        digest, separator, filename = line.partition("  ")
        if not separator or filename not in package_names:
            continue
        package = directory / filename
        if not package.is_file():
            continue
        listed = digest.lower()
        if len(listed) != 64 or any(character not in "0123456789abcdef" for character in listed):
            raise RuntimeError("checksum list does not match release manifest")
        if sha256_file(package) != listed:
            raise RuntimeError(f"package bytes do not match checksum list: {filename}")
        manifest_size = package_size_in_manifest(windows, filename)
        if manifest_size is None or package.stat().st_size != manifest_size:
            raise RuntimeError(f"package size does not match release manifest: {filename}")


def package_size_in_manifest(windows: dict, filename: str):
    """Return the manifest size for one package, or None when it is not there."""
    if windows.get("fileName") == filename:
        return windows.get("contentLength")
    for item in windows.get("dependencies") or []:
        if item.get("fileName") == filename:
            return item.get("contentLength")
    return None


def release_notes_match_metadata(manifest: dict, notes: str, checksums: str) -> None:
    """Stop when the notes, manifest, and checksum file describe different files."""
    windows = manifest["windows"]
    expected = [(windows["fileName"], windows["sha256"])]
    expected.extend((item["fileName"], item["sha256"]) for item in windows.get("dependencies") or [])
    lines = [line for line in checksums.splitlines() if line.strip()]
    parsed = []
    for line in lines:
        digest, separator, filename = line.partition("  ")
        if not separator or len(digest) != 64:
            raise RuntimeError("checksum list does not match release manifest")
        parsed.append((filename, digest))
    if parsed != sorted(expected, key=lambda item: item[0].lower()):
        raise RuntimeError("checksum list does not match release manifest")
    if windows["version"] not in notes or windows["sha256"] not in notes:
        raise RuntimeError("release notes do not match release manifest")
    size_label = format_byte_size(windows.get("contentLength"))
    if not size_label or size_label not in notes:
        raise RuntimeError("release notes do not match release manifest")
    for filename, digest in expected:
        if note_code(filename) not in notes or digest not in notes:
            raise RuntimeError("release notes do not match release manifest")


def apply_release_replacement(plan: list[dict], current: dict[str, bytes], incoming: dict[str, bytes], fail_at: int | None = None) -> dict[str, bytes]:
    """Apply one planned replacement to copies of the release assets.

    ``current`` is the previous release. Uploads land under their temporary
    names first. Old final names are removed only after every upload exists,
    and the new notes replace the previous notes only after the matching rename.
    ``fail_at`` is the zero-based action that raises; earlier actions stay.
    """
    state = dict(current)
    for index, action in enumerate(plan):
        if fail_at is not None and index == fail_at:
            break
        kind = action["action"]
        if kind == "upload":
            state[action["upload_name"]] = incoming[action["name"]]
        elif kind == "delete":
            state.pop(action["name"], None)
        elif kind == "rename":
            state[action["name"]] = state.pop(action["from"])
        else:
            raise ValueError(f"unknown replacement action {kind}")
    if fail_at is None:
        desired = {action["name"] for action in plan if action["action"] == "upload"}
        state = {name: content for name, content in state.items() if name in desired}
    return state


def install_script_refresh_plan(published_text: str, existing_names: set[str], temporary_name, source_text: str | None = None) -> list[dict]:
    """Plan a replacement of Install-Muse.ps1 only.

    A same-version probe does not republish packages. The one-line command
    still downloads this asset from latest, so a script-only change has to
    replace that one file. Package names, checksums, and notes are not in
    this plan. Equal bytes, or the same text with CRLF, do not upload the
    script again. An ``uploading-`` name left beside that finished script is
    not another copy to keep, so the plan deletes only that name. A release
    that does not already have the script plans nothing too: this path never
    creates the first copy of a package release.
    """
    if INSTALL_SCRIPT_NAME not in existing_names:
        return []
    if published_install_script_matches_repository(published_text, source_text):
        return [
            {"action": "delete", "name": name}
            for name in sorted(existing_names)
            if name.startswith("uploading-")
        ]
    return release_asset_actions([INSTALL_SCRIPT_NAME], set(existing_names), temporary_name)


def release_asset_actions(
    desired_names: list[str],
    existing_names: set[str],
    temporary_name,
    unfinished_names: set[str] | None = None,
) -> list[dict]:
    """Plan the uploads, then the replacements.

    Existing names include a previous uploaded file and a starter left by a
    failed upload. A starter stored under a final name blocks the next upload
    of that name, so it is deleted before that upload. A finished file under
    the same name is not. A leftover ``uploading-`` name stays until every new
    upload in this plan has a later rename or a direct final name. Deleting it
    first drops the only complete copy when the final name was already removed
    and the next upload stops. The prefix has no leading dot: the release upload
    API stores a name that starts with "." as "default." plus the rest. A
    temporary name that matches any current asset, including a leftover
    ``uploading-`` name or another file's final name, is discarded and another
    is chosen. A discarded name is not treated as occupied. The later rename
    then refers to the file just uploaded. Finished assets are deleted only after
    every replacement upload is part of the plan, so a failed upload does not
    remove the last good copy.
    """
    actions: list[dict] = []
    unfinished = set(unfinished_names or ())
    # A starter under the final name blocks the upload API. Delete only that
    # unfinished asset first. A leftover uploading- name still stays until the
    # workflow records the new asset id and renames the replacements.
    occupied = set(existing_names)
    for filename in desired_names:
        if filename in unfinished and filename in occupied:
            actions.append({"action": "delete", "name": filename})
            occupied.remove(filename)
    staged: list[tuple[str, str]] = []
    reserved = set(occupied)
    reserved.update(desired_names)
    for filename in desired_names:
        if filename in occupied:
            upload_name = unused_upload_name(filename, reserved, temporary_name)
        else:
            upload_name = filename
            reserved.add(upload_name)
        actions.append({"action": "upload", "name": filename, "upload_name": upload_name})
        staged.append((filename, upload_name))
    renamed_to = set()
    for filename, upload_name in staged:
        if upload_name == filename:
            continue
        actions.append({"action": "delete", "name": filename})
        actions.append({"action": "rename", "name": filename, "from": upload_name})
        renamed_to.add(filename)
    for leftover in sorted(name for name in existing_names if name.startswith("uploading-")):
        if leftover in renamed_to:
            continue
        actions.append({"action": "delete", "name": leftover})
    return actions


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-id", default=os.environ.get("PRODUCT_ID", DEFAULT_PRODUCT_ID))
    parser.add_argument(
        "--package-identity",
        default=os.environ.get("PACKAGE_IDENTITY", DEFAULT_PACKAGE_IDENTITY),
    )
    parser.add_argument("--out-dir", default="dist/windows")
    parser.add_argument("--release-tag", default=os.environ.get("RELEASE_TAG", ""))
    parser.add_argument("--expected-version", default=os.environ.get("EXPECTED_VERSION", ""))
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args(argv)

    mirror_packages(
        product_id=args.product_id,
        package_identity=args.package_identity,
        out_dir=Path(args.out_dir).resolve(),
        release_tag=args.release_tag,
        expected_version=args.expected_version,
        attempts=args.attempts,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"mirror_windows.py failed: {error}", file=sys.stderr)
        raise SystemExit(1)
