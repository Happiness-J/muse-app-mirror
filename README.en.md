# muse-app-mirror

[中文](README.md)

[![CI](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/ci.yml?label=CI)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/ci.yml)
[![mirror](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/mirror.yml?label=mirror)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/mirror.yml)
[![release](https://img.shields.io/github/v/release/Happiness-J/muse-app-mirror?display_name=tag&label=release)](https://github.com/Happiness-J/muse-app-mirror/releases/latest)

> Mirror the official **Muse desktop installer** from Meta onto GitHub Releases, unchanged, verifiable, and traceable.  
> Windows first. macOS is planned. Linux follows if Meta publishes an official desktop client.

![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20planned%20%7C%20Linux%20tracking-2ea44f)
![License](https://img.shields.io/badge/license-MIT-blue)

This is for people who prefer a direct download over the Microsoft Store, who cannot use the Store in their region, or who need a direct link, an offline install, a pinned version, and a hash they can check. Each Windows release includes the official package, runtime dependencies, checksums, a release manifest, and an install script.

> [!IMPORTANT]
> **Unofficial project.** It is not affiliated with, partnered with, or endorsed by Meta Platforms, Inc. or Microsoft Corporation.  
> It mirrors installer bytes from official channels **without modifying, bundling, cracking, or bypassing** accounts, regions, licensing, or enterprise policy. If the Microsoft Store works for you, use the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M) instead.

## Why this exists

### 1. Many people just want an installer file

On Windows, many people expect to download an `.exe` from a web page and follow a wizard, not to open the Microsoft Store, search, sign in, and click Install.

That preference is about the path, not the file extension:

- **Direct entry**: a page or a link is enough; the Store client is not required.
- **Visible files**: the name, version, size, and publish time are visible, and the hash can be computed locally.
- **Portable**: the file can be backed up, copied onto an internal network or a USB drive, or installed on an offline machine.
- **Pinned versions**: a specific build can be kept for rollback or bulk deployment.
- **Checkable**: SHA-256 and the digital signature can be verified instead of only clicking Install.

### 2. The Microsoft Store is not always the easiest path

The Microsoft Store is the official channel, but it is not convenient for everyone:

- It depends on the Store client, an account sign-in, regional catalog availability, and the network.
- In some regions, including mainland China, Muse may not show up in Store search.
- Old versions, exact version links, offline distribution, and automated deployment are not straightforward.
- A failed download or install can come from the Store, the account, the region, the network, or local policy, and the chain is long to debug.

This project is a **mirror of the official direct download**. It does not replace the official channel, and it does not change Meta's limits on accounts, regions, or service availability.

### 3. Mirror the bytes; do not repack them

The official Windows build is a digitally signed `.msixbundle`. Meta does not ship an official `.exe` or `.msi`. Unpacking that bundle into an `.msi`, or dressing it up as an official `.exe`, would:

- break the original Meta / Microsoft signature, so the file origin can no longer be proved;
- risk breaking the package manifest, dependency declarations, update behavior, and permission model;
- make it hard to tell an official package from a third-party rebuild;
- add avoidable security and compliance risk.

This repository therefore:

1. mirrors the official `.msixbundle` and the runtime `.appx` dependencies unchanged;
2. computes SHA-256 and checks the Authenticode signature and the manifests inside the package;
3. ships a PowerShell script that checks the files, installs the dependency, then installs Muse;
4. may later add a **separate, open-source, unofficial** `.exe` bootstrapper that only downloads or reads the official package, checks integrity and signature, and calls the system install API. It would not modify Muse itself.

### 4. Why macOS and Linux are still in the plan

Muse is a cross-platform product, and each system has its own official distribution path:

- **Windows**: the official package is a Microsoft Store `.msixbundle`. People who expect an `.exe` do not have a direct download.
- **macOS**: public pages checked on 2026-12-17 confirm an official Muse app on Mac, but no official `.dmg` or `.pkg` link and no separate Mac App Store record. Sources and items that were not verified are in [docs/macos-feasibility.md](docs/macos-feasibility.md). It is not listed as supported until a verifiable official package exists.
- **Linux**: as of 2026-12-16, Meta has not published an official Linux desktop client. This project will not build or ship an unofficial repack. If Meta publishes one, it will be mirrored and checked the same way.

The goal is a **cross-platform archive of official Meta Muse desktop installers**: Windows, macOS, or Linux, with a clear source and a way to check that the file was not modified.

## Goals

- Mirror **official desktop installers** across platforms, in this order: Windows, then macOS, then Linux.
- Every release should answer three questions: **where the file came from, whether it was modified, and how to check it**.
- Keep download and install simple for people, and keep machine-readable metadata stable for automation and archival.
- Distribute bytes unchanged: do not modify official packages, bundle anything with them, or bypass region, account, or organization policy.
- Stay transparent: packages, checksums, signature details, generation scripts, and the release process are public.

## Platform status

| Platform | Official distribution | Status | Planned artifacts |
| --- | --- | --- | --- |
| Windows | Microsoft Store `.msixbundle` plus runtime dependencies | **Available (MVP)** | Official main package, dependency packages, SHA-256, `release-manifest.json`, `Install-Muse.ps1`, static download page |
| macOS | An official Mac app exists; the package channel is not confirmed | **Not integrated** | Mirror and verify only after an official package is found; see `docs/macos-feasibility.md` |
| Linux | Not published by Meta yet | **Watching** | Mirror the official client unchanged, in whatever format it ships, and verify it |

## What the Windows mirror contains

| Item | Value |
| --- | --- |
| Product | Muse from Meta |
| Store Product ID | `9PPFK9B2FP5M` |
| Package identity | `Facebook.Muse` |
| PackageFamilyName | `Facebook.Muse_8xx8rvfyw5nnt` |
| Package format | `MsixBundle` (contains `x64` and `arm64`) |
| Minimum OS | Windows 10 build 19041 / Windows 11 |
| Runtime dependency | `Microsoft.WindowsAppRuntime.2` (current manifest minimum `2.5.1.0`) |
| Main package size | about 222 MB (changes with the version) |

Each Windows Release includes:

- `Facebook.Muse_<version>_neutral_~_8xx8rvfyw5nnt.msixbundle` — the official Muse package
- `Microsoft.WindowsAppRuntime.2_<version>_{x64,arm64}__8wekyb3d8bbwe.appx` — the required framework dependency
- `SHA256SUMS-windows.txt` — SHA-256 for every installer file
- `release-manifest.json` — machine-readable metadata (version, signature, dependencies, inner packages)
- `Install-Muse.ps1` — optional verify-and-install script
- `release-notes.md` — release notes

If macOS or Linux is added later, the Release will gain that platform's original package and checksums. `release-manifest.json` is expected to gain `macos` and `linux` fields next to `windows`, with a `schemaVersion` bump if compatibility requires it.

## Download and install

Only Windows is available. After a release, all files are on the repository **Releases** page. The download page for this repository is <https://happiness-j.github.io/muse-app-mirror/>. The `web/` directory can also be hosted as any static site.

### Option 1: manual install

1. Download the `.msixbundle` and the `Microsoft.WindowsAppRuntime.2_*.appx` dependency for your architecture (`x64` or `arm64`).
2. Install the dependency first. Double-click the `.appx`, or run:

   ```powershell
   Add-AppxPackage .\Microsoft.WindowsAppRuntime.2_*_x64__8wekyb3d8bbwe.appx
   ```

3. Double-click `Facebook.Muse_*.msixbundle` (Windows App Installer opens) and finish the prompts.
4. Start Muse from the Start menu and sign in with a Meta account.

### Option 2: one-line online install

Run this in Windows PowerShell. It downloads the install script from the latest GitHub Release and runs it with `-Online`. The script then downloads the checksum list and every package, checks SHA-256, installs the dependency for this machine's architecture, and installs Muse:

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

`irm | iex` runs the script as soon as it is downloaded. To read it first, save it:

```powershell
irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1 -OutFile .\Install-Muse.ps1
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -VerifyOnly
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -WhatIf
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online
```

To pin a release, add `-ReleaseTag muse-app-<version>` at the end, for example the still-kept `muse-app-6.25.0.0`. If a newer Muse is already installed, the script stops and says Windows will not replace it with an older version; the installed version stays. The default architecture comes from this machine: arm64 when `PROCESSOR_ARCHITECTURE` (or `PROCESSOR_ARCHITEW6432` under WOW64) is `ARM64`, otherwise x64. `-Architecture` must match this computer. Naming the other architecture fails immediately and does not install that dependency. The command stores files under `%USERPROFILE%\MuseAppMirror`. A file that is already there and matches SHA-256 is not downloaded again. If the packages are already next to the script, omit `-Online` and the script only verifies and installs local files.

The main package is one `.msixbundle` that contains both x64 and arm64, so both architectures use the same command. Online install on x64 has been run on a Windows 11 virtual machine. arm64 has only been checked as script architecture selection plus the arm64 dependency file being present in the Release. **It has not been installed on ARM64 hardware.**

The line runs on Windows PowerShell 5.1 and PowerShell 7. It works for a standard user and for an elevated administrator; the package is registered for the current user, not for every account. A SYSTEM scheduled task with no interactive logon fails while installing the dependency (observed HRESULT 0x80073CF9) and should not be used.

On 2026-12-17, the same Windows 11 x64 virtual machine was used for both: 5.1 (`5.1.26100.9444`) had already completed an online install; PowerShell 7.6.11 ran the line after the then-current `Facebook.Muse` 6.27.0.0 was removed and installed 6.27.0.0 again (Status Ok). Running it again printed `Nothing changed`. `-Online -VerifyOnly` checked 3 packages and exited without installing. Later the same day, that virtual machine was upgraded in place from 6.27.0.0 to 6.31.0.0.

### Upgrading

The mirror does not change Muse's own update logic and does not upgrade in the background. After a new version is published, run the same line again. The script asks GitHub for the **latest** Release, downloads the checksum list and packages (files whose hash already matches are kept), and calls `Add-AppxPackage` after the checks pass. For the same `Facebook.Muse` package this is an in-place install, and the Start menu version becomes the new one. If that version is already installed, the script says nothing needs to change and exits. A failed download is retried a limited number of times, then the script says nothing was installed. To check without installing, save the script first and run `-Online -VerifyOnly` instead of ending the one-liner with `-Online`.

### Uninstalling

```powershell
Get-AppxPackage Facebook.Muse | Remove-AppxPackage
```

This removes Muse for the current user only. Windows App Runtime is a shared system dependency; do not remove it when uninstalling Muse. This command was used to remove an installed Muse before an offline install test, after which the offline install succeeded again.

### Option 3: files already in the same directory

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -VerifyOnly   # verify only, do not install
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -WhatIf       # print the install steps, do not install
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1              # verify, install the dependency, install Muse
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Architecture arm64
```

The script:

- in online mode, first downloads `SHA256SUMS-windows.txt` and the packages listed in it from the GitHub Release;
- checks every package in that directory against `SHA256SUMS-windows.txt` and stops without installing if any file does not match;
- selects `Microsoft.WindowsAppRuntime.2` for the current architecture and installs it (skipped when the same or a newer version is already present);
- calls `Add-AppxPackage` to install the Muse `.msixbundle`.

The script does not bypass enterprise or school sideloading policy or App Installer restrictions.

## Verifying the packages

```powershell
Get-FileHash -Algorithm SHA256 .\Facebook.Muse_*.msixbundle
Get-AuthenticodeSignature .\Facebook.Muse_*.msixbundle |
  Format-List Status, StatusMessage, SignerCertificate
```

- With `SHA256SUMS-windows.txt` and the packages in the same directory, you can also compare them together:

  ```powershell
  Get-FileHash -Algorithm SHA256 .\Facebook.Muse_*.msixbundle, .\Microsoft.WindowsAppRuntime.2_*.appx
  Get-Content .\SHA256SUMS-windows.txt
  ```

  The left field is a 64-character hex hash and the right field is the file name, separated by two spaces. The hash must match character for character. The install script exits without calling the installer if any file does not match.
- The computed SHA-256 must match `SHA256SUMS-windows.txt` and `release-manifest.json`.
- Signature `Status` must be `Valid`. The Muse package uses a Microsoft Store signing certificate (Subject is a GUID-shaped `CN=...`, matching the package Publisher, issued by `Microsoft Marketplace CA`) and is timestamped.
- Before publishing, the workflow checks file length, SHA-256, the Authenticode signature, publisher match, bundle version, inner `.msix` architectures, and that the `Microsoft.WindowsAppRuntime.2` dependency version meets the inner manifest.

## macOS

The 2026-12-17 work was a feasibility check only. macOS is not integrated, and there is no promised date. [docs/macos-feasibility.md](docs/macos-feasibility.md) records sources and what was not verified.

What that day could confirm: `muse.ai` and the Meta Help Center both describe an official Muse app on Mac. What could not be confirmed is the installer itself: public pages had no `.dmg` or `.pkg` link, and the iTunes Search API returned no separate Mac App Store software record. Install steps are intentionally omitted.

A later mirror happens only if there is an official package that can be fetched again without signing in. Apple code signing and notarization have to be checked on macOS. A structural check on Linux CI is not notarization. The version is not forced to match the Windows package that was current then, `6.27.0.0`.

## Linux plan

As of 2026-12-16 there is no official Linux desktop client, so this project does not provide or recommend any unofficial Linux repack.

If Meta publishes an official Linux desktop client, it will be mirrored the same way:

- take the original package only from an official channel, keeping its format and file name (whether that is `.deb`, `.rpm`, AppImage, or something else);
- compute SHA-256, and also check a GPG signature, repository metadata, or official checksum when Meta provides one;
- add `SHA256SUMS-linux.txt`, a `linux` field on `release-manifest.json`, and a Linux section on the download page;
- add Linux resolution and verification tests in CI.

## How it works

1. **Resolve the official URL**: `scripts/store-link` (C# / .NET 10) reads `WuCategoryId` from Microsoft DisplayCatalog, then calls FE3 `SyncUpdates` and `GetExtendedUpdateInfo2` to get the unmodified `.msixbundle` and dependency URLs on the Microsoft CDN.
2. **Probe the version**: `scripts/probe_release.py` reads the latest main-package version and builds a `muse-app-<version>` tag. An existing Release is skipped. `--force` is supported.
3. **Download and verify**: `scripts/mirror_windows.py` downloads the main package and dependencies, computes SHA-256, and on Windows calls `Get-AuthenticodeSignature`. On Linux, if `osslsigncode` is present, it checks PKCS#7 structure and that the signer is Microsoft Marketplace. That is not a full trust chain. It then parses `AppxBundleManifest.xml` and the inner `AppxManifest.xml`, checks version, publisher, architecture, and dependencies, and writes `release-manifest.json`, checksums, `release-notes.md`, and `Install-Muse.ps1`.
4. **Publish**: `.github/workflows/mirror.yml` probes every 6 hours and can also be started manually. A new version becomes a GitHub Release with the assets uploaded.
5. **Download page**: the static `web/` page reads the latest GitHub Release and shows direct links, checksum files, and release info.

> The version is whatever latest Store package FE3 resolves. DisplayCatalog can lag (on 2026-12-17 the catalog still said `6.27.0.0` while FE3 already returned `6.31.0.0`). The manifest records both.

## Version and release rules

- The current Windows Release tag is `muse-app-<version>`. On 2026-12-17, latest is `muse-app-6.31.0.0`; `muse-app-6.27.0.0` and `muse-app-6.25.0.0` are still kept.
- The Release title, body, `release-manifest.json`, and `SHA256SUMS-windows.txt` match that package version. The install script chooses the package from that checksum list; its header comment does not name a package version.
- If a probe finds that the Release already exists, it is skipped so assets are not uploaded twice. Republishing uses `force_release`.
- Future platform versions may diverge. Record the real version per platform. Use a platform-prefixed tag when needed, or state each platform's version and status in one Release.

## Roadmap

- [x] Automatic probe, download, verification, and publish of the official Windows `.msixbundle` and dependencies
- [x] SHA-256, Authenticode, package manifest, publisher, architecture, and dependency checks
- [x] PowerShell script that verifies and installs
- [x] Static download page and GitHub Pages workflow
- [ ] macOS: consider a mirror only after the official package URL is confirmed; `.dmg` support is not claimed in advance
- [ ] One Release and download page that can switch platforms
- [ ] Optional Windows `.exe` bootstrapper that only downloads and checks the official package, then calls the system install API
- [ ] Optional faster mirrors and object storage (for example Cloudflare R2 or a CDN in China) and download counts
- [ ] Optional desktop helper: check for updates, install, verify, and uninstall
- [ ] Official Linux desktop client (waiting on Meta)

## Deploying your own copy

1. Create a repository (the suggested name is `muse-app-mirror`) and push this project to `main`. Do not commit `dist/` (it is in `.gitignore`).
2. Set workflow permissions: **Settings → Actions → General → Workflow permissions → Read and write permissions**. Otherwise `gh release create` fails.
3. Open **Actions → Mirror Muse Windows Installer → Run workflow**. The first run may check `force_release`. Later, the schedule probes for new versions.
4. The workflow creates a `muse-app-<version>` tag and Release and uploads about 320 MB of packages and checksums.
5. (Optional) Enable the GitHub Pages download page:
   - In **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**.
   - Push a `web/` change or run **Deploy Download Page** manually. `.github/workflows/pages.yml` publishes `web/`.
   - At `https://<owner>.github.io/muse-app-mirror/` the page infers the repository.
   - For a custom domain or a local preview, set `repo: "owner/muse-app-mirror"` in `web/config.js`.

## Contributing

How to report issues and send changes is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Local development

Requirements:

- .NET 10 SDK
- Python 3.12+ (standard library only)
- Windows PowerShell 5.1 or PowerShell 7 (needed to verify signatures)

```powershell
# 1. Build the resolver
dotnet build scripts/store-link/StoreLink.csproj -c Release

# 2. Resolve the Muse package and dependencies (JSON includes short-lived CDN URLs)
dotnet .\scripts\store-link\bin\Release\net10.0\StoreLink.dll `
  9PPFK9B2FP5M neutral Facebook.Muse --json --include-dependencies

# 3. Probe the latest version
python scripts/probe_release.py --output probe.json

# 4. Download, verify, and write release files
python scripts/mirror_windows.py --out-dir dist/windows

# 5. Run unit tests
python -m unittest discover -s tests -v
```

Notes:

- `StoreLink` defaults to Muse (`9PPFK9B2FP5M` / `Facebook.Muse`), so `StoreLink.dll --json --include-dependencies` is enough.
- Resolved CDN URLs are **short-lived signed addresses** and must be downloaded immediately. The script resolves them again if a download fails.
- On Windows, `Get-AuthenticodeSignature` checks the full Authenticode trust chain. Linux CI does not have that chain. With `osslsigncode` and `openssl` installed, the script extracts the APPX PKCS#7, checks that the signature structure parses, and checks that the issuer name is `Microsoft Marketplace CA`. That does **not** replace Windows certificate-chain, revocation, or timestamp checks. The publish workflow stays on `windows-latest`.

## Layout

```text
.
├── .github/workflows/
│   ├── ci.yml                  # build, Python syntax check, unit tests
│   ├── mirror.yml              # scheduled probe, download, verify, publish
│   └── pages.yml               # publish web/ to GitHub Pages
├── scripts/
│   ├── store-link/             # DisplayCatalog → FE3 → Microsoft CDN resolver (C#)
│   ├── probe_release.py        # version probe and whether to publish
│   ├── mirror_windows.py       # download, signature/manifest checks, manifest
│   └── install-windows.ps1     # download, verify, and install packages from a Release
├── docs/
│   ├── architecture.md
│   ├── operations.md          # publishing, failure handling, keeping old versions
│   └── macos-feasibility.md   # 2026-12-17 macOS check; not a supported platform
├── schemas/
│   └── release-manifest.schema.json
├── web/                        # static download page (index.html / styles.css / app.js / config.js)
├── tests/
│   └── test_scripts.py
├── CONTRIBUTING.md
├── DISCLAIMER.md
├── THIRD_PARTY_NOTICES.md
├── LICENSE
├── README.md
└── README.en.md
```

## FAQ

### Why is the download an `.msixbundle` and not an `.exe`?

Because that is what Meta currently ships for Windows. There is no official `.exe` or `.msi`. This project does not repack in a way that would break the signature. It only mirrors the official package. An `.exe` bootstrapper may be added later so the experience is closer to a double-click installer.

### Why not ship an `.msi`?

An MSI repack would modify or rewrap the official installer, invalidate the original signature, and can change update, service, and permission behavior. This project will not build a third-party MSI unless upstream ships one.

### I installed it, but I still cannot sign in or a feature is missing.

The mirror only solves "download and install the official package." Muse sign-in, feature availability, and cloud services still depend on Meta's account policy, regional support, and terms. This project does not provide a bypass.

### The window opens in a VM, but the client area is white.

On the test VM, with a virtio GPU and only the Microsoft Basic Display Adapter, the Muse process and window were present and the title bar was normal, but the client area stayed white. After switching to QXL, the same installed package immediately showed "Welcome to Muse" and a sign-in button. The install and the package bytes did not change, so this is WebView2 rendering on a virtual GPU, not a failed install. A physical machine usually does not do this.

### Windows says an administrator has blocked it.

That is usually enterprise or school sideloading policy, an App Installer restriction, or managed-device policy. An elevated terminal running `Add-AppxPackage` can show the specific error. A managed device needs an administrator to allow it. This project will not and cannot bypass those limits.

### How do I know the package was not tampered with?

Download the full set from this repository's Releases. Compare SHA-256 with `SHA256SUMS-windows.txt` or `release-manifest.json`, then check that the Authenticode signature is `Valid`. Do not use files from an unknown cloud drive or a second repack.

### Does it auto-update?

No. This project only finds and archives official new versions. It does not change Muse's update logic and it does not leave a scheduled task on your computer. To move to the current latest build, run the line in [Option 2: one-line online install](#option-2-one-line-online-install) again. It downloads the latest Release and installs over the current one.

### The signing certificate lasts only a few days. Can I still install after it expires?

`signerNotAfter` is not an install deadline. The Store leaf certificate lasts about three days, so that date in `release-manifest.json` can be earlier than the day you download the package. All three published packages have an RFC 3161 timestamp countersignature (unauthenticated attribute `1.3.6.1.4.1.311.3.3.1` in `AppxSignature.p7x`). On 2026-12-17, on a Windows 11 VM, `Get-AuthenticodeSignature` still returned `Status=Valid` and a `TimeStamperCertificate` for both Windows App Runtime dependencies, whose leaf certificates had expired on 2026-12-11. The main package leaf does not expire until 2026-12-19T17:18:58Z, and `Add-AppxPackage` was not run again after that. The fields are in [docs/operations.md](docs/operations.md).

## Security, compliance, and non-goals

- **Will not**: modify, crack, inject, bundle, or repack official installers.
- **Will not**: bypass accounts, regions, licensing, payment, or enterprise/school device policy.
- **Will not**: publish third-party builds of unknown origin or an installer that pretends to be official.
- **Will not**: promise that Muse services work in every region or on every account.
- **Will**: mirror official installers unchanged and publish checksums, signature details, metadata, and the generation process.
- **Will**: extend to macOS and Linux by the same standard after Meta publishes those clients.

The full disclaimer is [DISCLAIMER.md](DISCLAIMER.md).

## License

- Source and docs in this repository: MIT, see [LICENSE](LICENSE).
- Third-party code attribution is in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Upstream installers (Muse, Windows App Runtime, and others) remain under their own copyright and licenses. They are not covered by this repository's MIT License.
