# muse-app-mirror

Muse for Windows download and install: an unofficial mirror. One PowerShell command installs the official `.msixbundle`, unchanged, when the Microsoft Store will not open, or when Muse is installed without the Microsoft Store. This is not the Microsoft Store entry. The latest version is the [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest). A phone, Mac, or Linux machine cannot install it.

One command (Windows PowerShell, installs the latest version):

&amp; ([scriptblock]::Create((irm https://github.com/<wbr>Happiness-J/<wbr>muse-app-mirror/<wbr>releases/<wbr>latest/<wbr>download/<wbr>Install-Muse.ps1))) -Online

Step by step: [Download and install](#download-and-install).

> [!IMPORTANT]
> **Unofficial project.** It is not affiliated with, partnered with, or endorsed by Meta Platforms, Inc. or Microsoft Corporation.  
> It mirrors installer bytes from official channels **without modifying, bundling, cracking, or bypassing** accounts, regions, licensing, or enterprise policy. If the Microsoft Store works for you, use the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M) instead.

<a href="https://happiness-j.github.io/muse-app-mirror/"><picture>
  <source media="(max-width: 640px)" srcset="./assets/mirror-banner-narrow.en.svg">
  <img src="./assets/mirror-banner.en.svg" alt="Muse App Mirror: unofficial mirror. Open the download page. The official Microsoft Store package is probed on a nominal hourly schedule. A scheduled run can arrive late. Not affiliated with Meta or Microsoft." width="720">
</picture></a>

[中文](README.md)

[![release](https://img.shields.io/github/v/release/Happiness-J/muse-app-mirror?display_name=tag&label=release)](https://github.com/Happiness-J/muse-app-mirror/releases/latest)
[![download](https://img.shields.io/badge/download-GitHub%20Pages-5b6cff)](https://happiness-j.github.io/muse-app-mirror/)
[![Platform](https://img.shields.io/badge/platform-Windows%20only-2ea44f)](#platform-status)
[![License](https://img.shields.io/badge/license-MIT%20for%20this%20repository-blue)](LICENSE)

**Download:** [download page](https://happiness-j.github.io/muse-app-mirror/) · [latest Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)

[![CI](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/ci.yml?label=CI)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/ci.yml)
[![mirror](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/mirror.yml?label=mirror)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/mirror.yml)
A green mirror badge only means the latest run of this workflow succeeded. That run can be a `push` to `main`, not a scheduled slot. A dropped scheduled slot can leave the badge green. The [download page](https://happiness-j.github.io/muse-app-mirror/) puts the last successful probe time on the version line. A phone, Mac, or Linux machine cannot install it.

> Mirror the official **Muse desktop installer** from Meta onto GitHub Releases, unchanged, verifiable, and traceable.  
> Windows only for now. macOS and Linux are not integrated, and no date is promised.

The package in this repository is for Windows only. A Mac or a Linux machine cannot install it. Do not download the `.msixbundle` and try to force it on. Where Meta offers Muse on other platforms is up to Meta's own pages. This page does not add links for those.

This is for people who prefer a direct download over the Microsoft Store, who cannot use the Store in their region, or who need a direct link, an offline install, a pinned version, and a hash they can check. Each Windows release includes the official package, runtime dependencies, checksums, a release manifest, and an install script.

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
- **macOS**: a recheck on 2026-12-18 still confirms an official Muse app on Mac, but no official `.dmg` or `.pkg` link and no separate Mac App Store record. A recheck on 2026-12-22 moved the iOS listing from `20.1` to `21.0`, and it still names no Mac device. Sources are in [docs/macos-feasibility.md](docs/macos-feasibility.md). It is not listed as supported until a verifiable official package exists.
- **Linux**: as of 2026-12-18, Meta has not published an official Linux desktop client. Snapcraft and the Ubuntu package index had no matching package that day. The Linux computer mentioned on `muse.ai` is Meta's hosted VM, not a downloadable client. This project will not build or ship an unofficial repack. If Meta publishes one, it will be mirrored and checked the same way.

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
| Minimum OS | The minimum Windows version in this package's manifest. Recent packages say Windows 10 build 19041 / Windows 11. If that line is higher, that line counts |
| Runtime dependency | `Microsoft.WindowsAppRuntime.2` (current manifest minimum `2.5.1.0`) |
| Main package size | Changes with the version. Recent packages are about 220 MB. The number next to this version's package on the download page is this version's size |

Each Windows Release includes:

- `Facebook.Muse_<version>_neutral_~_8xx8rvfyw5nnt.msixbundle` — the official Muse package
- `Microsoft.WindowsAppRuntime.2_<version>_{x64,arm64}__8wekyb3d8bbwe.appx` — the required framework dependency
- `SHA256SUMS-windows.txt` — SHA-256 for every installer file
- `release-manifest.json` — machine-readable metadata (version, signature, dependencies, inner packages)
- `Install-Muse.ps1` — optional verify-and-install script
- `release-notes.md` — release notes

If macOS or Linux is added later, the Release will gain that platform's original package and checksums. `release-manifest.json` is expected to gain `macos` and `linux` fields next to `windows`, with a `schemaVersion` bump if compatibility requires it.

## Download and install

64-bit Windows 10 and Windows 11. A normal PC is x64. An ARM PC is arm64. 32-bit Windows cannot install this package. The minimum build is the Minimum Windows line in this package's manifest. Recent packages say 19041. If that line is higher, that line counts. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). Below that line, the script stops with exit code 16. The files are already in the folder, and nothing is installed. If the manifest is missing, unreadable, or has no usable minimum Windows version, the exit code is 17 and this run did not compare the build. You need a network connection. The app is registered for **the Windows account you are logged in with**, not for every account on the PC. To use it from another Windows account, run the same command again in a window signed in as that account. A normal window is enough; you do not need Run as administrator. Run as administrator still registers Muse only for the account that opened that window, not for every account. Whether Windows in S mode blocks an install from outside the Store is not verified here.

Use the one-line command below. If you would rather not paste a command, use the manual download after it. Both install the same official package.

> **Unofficial project.** It is not affiliated with, partnered with, or endorsed by Meta Platforms, Inc. or Microsoft Corporation.  
> It mirrors the official installer unchanged and **does not modify, bundle, crack, or bypass** accounts, regions, licensing, or enterprise policy. If the Microsoft Store works for you, use the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M) instead.

All files are also on the repository **Releases** page. Download page: <https://happiness-j.github.io/muse-app-mirror/>.

### Recommended: one command

Do this on your own Windows sign-in. Do not run it as a SYSTEM scheduled task.

1. Open the Start menu, type `PowerShell`, and open **Windows PowerShell** (the blue icon). Do not open Command Prompt. A normal window is enough; you do not need Run as administrator.
2. Click the window. Before pasting, check that the cursor is after a line that looks like `PS C:\...>`, not in the middle of a paragraph. Paste this whole line (right-click or `Ctrl+V`) and press Enter. Paste it once, as one line, with no extra spaces:

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

3. If Windows shows red text with `[R] Run once` and `[V] Never run`, press `R` and then Enter. That prompt is from Windows. Do not change the execution policy, and do not turn security software off.
4. After that the window continues on its own. You do not click anything else. It does the following, in order:

   - Prints `Downloading release files from Happiness-J/muse-app-mirror (latest)...` and reads the file list for the latest version.
   - The next line is `This step saves the checksum list, then each package. A finished file that already matches is kept.` That line means it saves the checksum list first, then each package, and keeps a file that already matches.
   - Prints `download` and a file name. The next line is `Still working on <file name>. A slow connection can sit here for several minutes. This is not stuck, and nothing is installed yet.` That line means this file is downloading. On a slow connection it can stay there for several minutes. That is not stuck, and nothing is installed yet. A progress line underneath moves forward while bytes are still arriving. Files are saved in a folder named `MuseAppMirror` inside your user folder (paste `%USERPROFILE%\MuseAppMirror` into the address bar to open it). Recent Muse packages are about 220 MB, plus one runtime of about 50 MB, so this takes a while. The number next to this version's package on the download page is this version's size. When the other architecture's runtime is not already in that folder, it first prints `skip  <file name> (this PC is x64 or arm64, so that runtime is not downloaded)`. That is not a failure, and that file is not downloaded. A package, `SHA256SUMS-windows.txt`, or `release-manifest.json` that is already there and matches is marked `keep  <file name> (already matches this release)` and is not replaced. A file already in the folder that does not match prints `replace  <file name> (the copy here does not match this release, so it will be downloaded again)`, then downloads again. This step ends with the green line `Downloaded packages for release latest. Next: checksums.`
   - Prints `Verifying package checksums...`. Each downloaded file gets one `OK`. The other architecture's runtime prints `skip`, and that is not a failure. If any file does not match, it stops and **does not install**.
   - Prints a yellow warning: `This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.`
   - If this PC has no same-architecture Windows runtime with Status Ok, or the installed copy is older, prints `Installing dependency ...`, then `Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.` That line is the runtime, not Muse. Allow the prompt if Windows shows one. Only the same architecture, with Status Ok, and the same version or a newer one, prints `<runtime name> <version> (x64 or arm64, matching this PC) is already installed. Skipping that runtime.` and skips it. A newer runtime of the other architecture does not count. A copy whose Status is not Ok is installed again.
   - Prints `Installing Facebook.Muse_...` and installs Muse. When it finishes, it reads the registered package again. The green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.`

5. Open the Start menu, search for `Muse`, and launch it. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram). Whether sign-in and features work is decided by Meta, not by this mirror.

This line installs the **latest** version. Files go into the `MuseAppMirror` folder, not into whatever folder the window was opened from.

To see what it would do without installing, run these three lines instead, one at a time. The first only saves the script, the second only checks the files, and the third only prints what would be installed. Its last line is `Nothing was installed. Run the same command again without -WhatIf.` That line is not an install. When the second line finishes, the green line still says the checksums match, and the next line is `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` That means the files match. It does not mean Muse is installed:

```powershell
irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1 -OutFile .\Install-Muse.ps1
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -VerifyOnly
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -WhatIf
```

When that looks right, this line actually installs:

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online
```

### Manual download (no one-line command)

Use this if you do not want to paste the command, or if you need to copy the files to a PC that is offline.

1. Open the latest Release: <https://github.com/Happiness-J/muse-app-mirror/releases/latest>.
2. Scroll to **Assets** and download these files into **one new folder** (any name, for example `Muse`):
   - The file whose name starts with `Facebook.Muse_` and ends with `.msixbundle`. Recent packages are about 220 MB. The number next to this version on the download page is this version's size. That is Muse itself, and it contains both ordinary 64-bit and ARM builds.
   - Both files whose names start with `Microsoft.WindowsAppRuntime.2_` and end with `.appx`. One name contains `_x64_`, the other `_arm64_`. Download both. A normal PC uses the x64 one. Only an ARM PC (some Surface models) uses the arm64 one. If you are not sure, keep both; the install script picks the right one.
   - `SHA256SUMS-windows.txt`. This is the list used to check that the downloads are complete.
   - `release-manifest.json`. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) reads release-manifest.json for an offline install. A folder without it stops the script. The red text names that file, and nothing is installed.
   - `Install-Muse.ps1`. Step 4 uses it. If the browser saved it as `Install-Muse (1).ps1`, rename it back to `Install-Muse.ps1`.
   - You do not need `release-notes.md`.
3. All of those files have to sit in the same folder. Do not download only the main package.
4. Click the address bar of that folder, type `powershell`, and press Enter. A window opens already inside that folder. Paste this line and press Enter:

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1
```

   Do **not** add `-Online`. The script only looks at this folder: it checks every file against `SHA256SUMS-windows.txt` and stops without installing if any file does not match; it installs only the runtime that matches this PC (and skips it only when that same architecture is already Status Ok at the same or a newer version; the other architecture does not count, and a copy whose Status is not Ok is installed again); then it installs Muse. On success the green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.`
5. If Start search finds `Muse` and it opens, installation is done. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram). A failed sign-in, a region limit, a white window, or Muse missing from the Start menu is the official app or this Windows install. This mirror cannot change that, and it cannot bypass it.

To click through the installers yourself, the order matters:

1. Double-click the `.appx` that matches this PC first (on a normal PC, the name contains `_x64_`). If Windows asks, click Install. If the same or a newer runtime is already installed, Windows may say so; close that and continue.
2. Then double-click the `.msixbundle` whose name starts with `Facebook.Muse_`. Windows opens App Installer. Click Install.
3. Open Muse from the Start menu.

Double-clicking only the main package, without the runtime first, makes Windows refuse the install and say a component is missing.

Double-clicking `Install-Muse.ps1` does not start the install. The window flashes closed, or the file opens in Notepad. Use the line in step 4. If the file name is `Install-Muse (1).ps1`, rename it back to `Install-Muse.ps1`, then run that line.

### How to tell it installed

- After the one-line command or the script, the green line is `Muse <version> is installed for this account (Status Ok). Launch it from the Start menu.` The next line is `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.` The version is the one Windows just registered.
- If this PC already has that same version with Status Ok, the green line is `Muse <version> is already installed (Status Ok). Nothing changed.` The next line is also `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.` That is also success. A registered copy whose Status is not Ok is installed again.
- If you only ran `-VerifyOnly`, the green line says the checksums match, and the next line is `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` The files match, and Muse is not installed yet. Run the command again without `-VerifyOnly` to install.
- Start menu search finds **Muse** and it opens a window.
- To check the version from PowerShell:

```powershell
Get-AppxPackage Facebook.Muse | Select-Object Name, Version, Status
```

  `Status` of `Ok` means Windows registered it.

### Newer versions, and removing it

This mirror does not update Muse in the background. The download page shows the latest version only after that line is a numeric version (for example `6.33.100.0`). Still reading, or a line that says it did not load, is not a version yet. The file name on the download button, or in the Release Assets, starts with `Facebook.Muse_` and that same number only for this version's package. There is a newer version only when that number is higher than the one in the Start menu. When a newer Release is published, run the one-line command again and do not add `-ReleaseTag`. Files that are already complete are kept, then Muse is replaced in place and the Start menu version changes.

Older Releases stay in this repository. Open Assets on those older tags and the Muse package is the first file there too. Some older notes say to download only four files. Following that stops the script when a file named by the checksum list is not in that folder, and nothing is installed. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) reads release-manifest.json for an offline install. An older tag also needs that file. SHA256SUMS-windows.txt alone is not enough. You do not need release-notes.md. To install an older one, remove Muse for this account first, then add `-ReleaseTag` and that older tag at the end of the same line, for example `-ReleaseTag muse-app-6.31.0.0`. If this PC already has a newer Muse, the script stops with exit code 51 and says it will not replace it with an older version. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). When red text stops that copy, the process exit code is 51. When the red text has no `-ReleaseTag`, the installed copy is left as it is. When the red text includes `-ReleaseTag` and that older tag, remove Muse for this account only, then run the same line again with that same `-ReleaseTag`.

To remove Muse for the current account only (do not remove Windows App Runtime; other apps use it):

```powershell
Get-AppxPackage Facebook.Muse | Remove-AppxPackage
```

This removes the app for this account. Other Windows accounts are left as they are. Run only one window for the same folder at a time. A second window stops and says `Another install is already using this folder.` That window did not download or install anything. Wait until the first window finishes, then run the same command again. The `MuseAppMirror` packages in your user folder stay. An online install leaves the Muse package and this PC's runtime. Recent Muse packages are about 220 MB, and one runtime is about 50 MB, so the two together are about 270 MB. The number next to this version's package on the download page is this version's size. After Muse is installed, you can delete the whole `MuseAppMirror` folder. Muse in the Start menu stays. The next online install downloads the files again. A stopped download leaves its partial file in the Windows temp folder, not in `MuseAppMirror`. The script deletes that partial file when it fails, and it does not resume it.

- **Read the exit code.** When the window ends with `Success:`, the process exit code is 0. That includes a finished install, the same version already installed with Status Ok, and a `-VerifyOnly` check that passed. `-WhatIf` only previews and installs nothing. Its last line is `Nothing was installed. Run the same command again without -WhatIf.`, and its exit code is also 0. When red text stops the script, the exit code is not 0, and different causes use different numbers. The red text in this section is still what to follow. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). When red text stops that copy, the process exit code is one of the numbers below, not 1. A bad parameter is still 1. The numbers are: 10 is 32-bit Windows; 11 is the other architecture; 12 is a download URL that is not https, or a repository name that is not owner/name; 13 is a `-ReleaseTag` that is not a release name; 14 is another window already using this folder; 15 is `SHA256SUMS-windows.txt` was not found; 16 is this PC's Windows build is older than the minimum Windows version in this package's manifest, the files are already here, and nothing is installed; 17 is the manifest is missing, unreadable, or has no usable minimum Windows version, so the build was not compared; 18 is not an exit code of this copy; an unrecognized architecture is treated as x64 and the script continues, and only the repository script stops; 20 is the tag check could not reach GitHub; 21 is no release with that tag; 22 is the proxy refused it (HTTP 407); 23 is GitHub refused or limited it (HTTP 403 or 429); 24 is some other HTTP status for the tag check; 30 is a package download that stopped; 31 is a downloaded file whose byte count does not match the release, or the manifest lists no size for that file; 32 is a download that did not land as a file; 33 is a folder that refused the write; 34 is a full disk; 35 is some other failure saving a file or creating the folder; 36 is less than 700 MB free; 37 is `release-manifest.json` could not be read; 40 is a checksum line in the wrong shape; 41 is a checksum file name that includes a path; 42 is a file named by the checksum list that is missing, that file is 0 bytes, or that name is a folder here instead of a file; 43 is a SHA-256 mismatch, or the checksum list and release-manifest.json give different hashes for the same file; 44 is a checksum list that does not name the Muse package; 45 is the manifest is missing, unreadable, or has no usable package name, so this script cannot tell which file is the Muse package; 50 is the runtime was not installed; 51 is a newer Muse is already installed and will not be replaced by an older one; 52 is the main package was not installed; 53 is Muse was not registered for this account; 54 is the registered copy is not the package from this folder. A bad parameter (for example `-Architecture` outside auto, x64, and arm64) is stopped by PowerShell with exit code 1, before these numbers. This copy has no exit code 18 when it cannot tell x64 from arm64. An empty `PROCESSOR_ARCHITECTURE` continues and reaches exit code 15, and the red text is `SHA256SUMS-windows.txt was not found`. Only the repository script stops on `processor architecture was not recognized`, and only then is the exit code 18.

### Common errors

- **Red text says `SHA256SUMS-windows.txt` was not found, or `Missing file listed`.** For a manual install, a file named by the checksum list is not in the same folder as the script. Download the main package, both `.appx` files, `SHA256SUMS-windows.txt`, and `release-manifest.json` from the Release page, then run the command again and do not add `-Online`.
- **Red text `Invalid checksum line`.** One line in the checksum list is not a 64-character hash, two spaces, and one file name, so this list cannot be used. An online install stops before it downloads the packages. An offline check stops too. Nothing is installed. Run the same command again. If the same red line comes back, download `SHA256SUMS-windows.txt` from the Release page into the same folder and run `Install-Muse.ps1` without `-Online`.
- **Red text `Checksum entry is not a plain file name`.** A file name in the checksum list includes a path, instead of naming one file in this folder, so this list cannot be used. An online install stops before it downloads the packages. An offline check stops too. Nothing is downloaded and nothing is installed. Download `SHA256SUMS-windows.txt` from the Release page into the same folder and run `Install-Muse.ps1` without `-Online`.
- **Red text says the checksum list does not name the main package.** The published Install-Muse.ps1 (ScriptVersion 2026-12-20) says `SHA256SUMS-windows.txt does not name a Facebook.Muse msixbundle`. The main package name starts with `Facebook.Muse_` and ends with `.msixbundle`. This list cannot be used to install. The check stops and nothing is installed. Download `SHA256SUMS-windows.txt`, `release-manifest.json`, and that main package from the Release page into the same folder, and run `Install-Muse.ps1` without `-Online`.
- **Red text `SHA-256 mismatch`, or `Missing file listed` names a file that is not the name on the Release page.** The red text names the file. Look in this folder for that original name, and for an extra piece such as the browser's `(1)` or a mark added when security software held the file aside. That is not this file. Do not turn security software off, and do not change the execution policy. Stop there. Download the file named in the red text again from the Release page, under its original name, into the same folder, then run the same command again. The script does not install when the check fails.
- **Red text `Could not download` and `No package was installed`.** A package download stopped. The script already tried 6 times, and each try starts over. It does not resume a partial file. Check the connection and run the same command again. A file that already matches is marked `keep` and is not downloaded again. The same red text names the `curl.exe` exit code: `exit 22` with `407` above it means this PC's proxy refused the download; `exit 22` with `403` or `429` above it means GitHub refused or limited it; `exit 60` means the TLS certificate check failed. Stop there. Do not turn certificate checking off, and do not bypass this network's policy. `exit 23` means the download could not be written because the disk is full. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) describes curl.exe exit 23 as a full disk. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again.
- **Red text says `Downloaded` and a file name, then says the byte count is not what `the release lists`.** That file is shorter or longer than this release, and nothing was installed. Run the same command again. Files that already match stay.
- **Red text says a downloaded file `is 0 bytes`, or `does not list a size`.** The published Install-Muse.ps1 (ScriptVersion 2026-12-20) stops on a 0-byte file or a missing size with this sentence. That file is empty, or this release's manifest does not say how big it is, so nothing is installed. Run the same command again. If it stays that way, download the complete files from the Release page and do not add `-Online`. Do not install a 0-byte file.
- **Red text says `Download for` and a file name, then says `did not produce a file`.** The published Install-Muse.ps1 (ScriptVersion 2026-12-20) adds, after `did not produce a file`, that nothing was installed, to run the same command again, and that matching files stay. That file was not saved. Nothing was installed. Run the same command again. Matching files stay.
- **Red text shows `[R] Run once` and `[V] Never run`.** Windows is asking whether to run this internet script once. Press `R` and then Enter. That allows this one time. Do not change the execution policy, and do not turn security software off. Pressing `V` remembers the choice and skips the question later. This page cannot turn that prompt off for you.
- **The browser marks `.msixbundle` or `.ps1` as blocked, or Windows says `Windows protected your PC`.** The browser or Windows security stopped this file from the web. Stop there. Do not install it, and do not turn security software off. Use the one-line command above instead. That command downloads from this repository's GitHub Release, and the package is still signed by the Microsoft Store.
- **The copy button says it was not copied, or the line was split in two.** When the button says `Not copied. Select the text and copy it yourself.`, the line is still on the page. Drag across it and press `Ctrl+C`. If a chat app or the browser split it into two lines, delete that line break and paste it as one line. Windows PowerShell and PowerShell 7 both accept that one line. Do not change the quotes, and do not add spaces. If the window is still red, use the manual download above and run `Install-Muse.ps1` in that folder without `-Online`.
- **Red text stops on `irm` before `Downloading release files`.** The install script itself was not downloaded, so the install has not started. Check the network and paste the same whole line again. If it still stops there, use the manual download above and run `Install-Muse.ps1` in that folder without `-Online`.
- **Red text `Could not read release-manifest.json` and `No package was installed`.** The file list for this release could not be read. Run the same command again later, or use the manual download above and run `Install-Muse.ps1` in that folder without `-Online`.
- **A yellow warning says `No dependency packages for architecture`.** The check already passed, but this folder has no runtime whose name matches this PC (`_x64_` or `_arm64_`). That yellow line is not a failure, and the script does not stop: it continues and installs the main package. If only the main package is left, Windows later says a component is missing. Download that `.appx` from the Release into the same folder, then run the command again and do not add `-Online`.
- **Red text stops on `Installing dependency` and says the runtime was not installed.** Muse was not installed either, and the apps already on this PC stay as they are. If an administrator blocked it, an administrator has to allow it. This mirror cannot bypass that. Otherwise run the same command again. The script looks at whether this Windows account can see a same-architecture runtime with Status Ok. That is not the same as this whole PC having no runtime. It still prints Installing dependency when this account cannot see one, even if another account already has it. On 2026-12-18 the existing x64 virtual machine could not remove the machine-wide runtime (deployment log 0x80073D02 / DynamicDependenciesInUse). That is not a failure of this step. Do not delete system files or edit the registry to force it. The script skips this step only for the same architecture, with Status Ok, at the same version or a newer one. Only the other architecture, or a Status other than Ok, installs this copy again. When the red text includes `HRESULT 0x80070005` or `PackagesInUseClosed`, Muse is still open, or the Windows deployment service is busy. That is not a missing component. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) names PackagesInUseClosed by itself and appends Windows' own sentence. Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The original HRESULT stays in the red text.
- **Red text stops on `Installing Facebook.Muse` and says `Muse was not installed`.** The main package was not installed in this step, and the Muse already on this PC stays as it is. If an administrator blocked it, an administrator has to allow it. This mirror cannot bypass that. Otherwise install the `.appx` whose name matches this PC, then run the same command again. When the red text includes `HRESULT 0x80070005` or `PackagesInUseClosed`, Muse is still open, or the Windows deployment service is busy. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) names PackagesInUseClosed by itself and appends Windows' own sentence. Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The original HRESULT stays in the red text.
- **Red text `Not enough free disk space`, or `Could not save` together with a disk-space error.** The published Install-Muse.ps1 (ScriptVersion 2026-12-20) says `about 220 MB for Muse in recent releases, plus about 50 MB for the runtime` when there is not enough free space. When the disk is full it says `about 220 MB in recent releases`. Free at least 700 MB, then run the same command again. Files that already matched stay. Nothing was installed.
- **Red text `Could not save` or `Could not create the download folder` because the folder refused the write.** This account cannot write there. Use a folder you can write, or add `-Destination` and name that folder. This project cannot bypass folder permissions.
- **Red text says Repository must look like owner/name.** -Repository has to be two pieces with one slash between them, as this repository is. A space, a web address, or an extra piece is not that form. The script stops. Nothing was downloaded and nothing was installed. To install this mirror, run the same command again and leave the repository parameter off.
- **Red text says `-ReleaseTag` is not a release name.** The tag has to match the Release page, for example `-ReleaseTag muse-app-6.33.100.0`. A space, slash, or question mark is not a tag. The script stops. Nothing was downloaded and nothing was installed. To install the latest, run the same command again without `-ReleaseTag`.
- **Red text says `-ReleaseTag` and `was not found`.** The name is allowed, but this repository has no release with that tag. Nothing was downloaded and nothing was installed. Use the tag from the Release page, for example `-ReleaseTag muse-app-6.33.100.0`, or run the same command again without `-ReleaseTag`. Red text that says `does not mean the tag is missing` is the network, a proxy, or a GitHub limit. The tag may still exist. Wait, then run the same command again.
- **Red text `This PC is Windows build`, and it says `needs Windows build`.** The published Install-Muse.ps1 (ScriptVersion 2026-12-20) prints this red text. This PC's Windows build is older than the minimum Windows version in this package's manifest. The exit code is 16. The files are already in the folder, nothing is installed, and apps already on this PC stay as they are. Use a PC that meets that line, then run the same command again. If the manifest is missing, unreadable, or has no usable minimum Windows version, the exit code is 17, this run did not compare the build, and nothing is installed.
- **Red text `This PC is 32-bit (x86)`.** This PC is 32-bit Windows. This package only has x64 and arm64, so it cannot be installed here. Leaving off `-Architecture` stops on this same line. Nothing was downloaded and nothing was installed.
- **Red text `processor architecture was not recognized`.** The script could not tell whether this PC is x64 or arm64. This package only has those two, so an unrecognized PC is not installed. Leaving off `-Architecture` stops on this same line. Nothing was downloaded and nothing was installed. The exit code is 18.
- **Red text `This PC is x64, so -Architecture arm64 cannot be installed` (or the reverse).** You named the other architecture. Run the command again without `-Architecture`. The script picks from this PC.
- **The last line is `Nothing was installed. Run the same command again without -WhatIf.`** That was a `-WhatIf` preview. It only printed what would be installed. Nothing was installed. To install, run the same command again without `-WhatIf`.
- **Red text `Muse <newer version> is already installed` and says Windows will not replace it with an older one.** This PC already has a newer Muse than the one you asked for. The exit code is 51. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). When red text stops that copy, the process exit code is 51. When the red text has no `-ReleaseTag`, do not add `-ReleaseTag` to install the latest, and the installed copy is left as it is. When the red text includes `-ReleaseTag` and that older tag, remove Muse for this account only, then run the same line again with that same `-ReleaseTag`.
- **Red text `Muse was not registered for this account`.** The install step did not register Muse for the account you are using. Run the command again from that same Windows account. If Windows says an administrator blocked it, an administrator has to allow an app from outside the Store. This project cannot bypass that.
- **Red text `is registered for this account, not`, and says that package was not the one Windows registered.** The Muse version registered for this account is not the package in this folder. Apps already on this PC stay as they are. Run the command again without `-ReleaseTag` to install the latest release.
- **Windows says an administrator has blocked the install, or this is a work or school PC.** That is a management rule on the PC, not a bad package. An administrator has to allow an app from outside the Store. This project cannot bypass that.
- **The window opens but the inside stays white.** That happened on a virtual machine whose only graphics adapter was a basic virtual one. On a physical PC, or after switching the virtual machine to a normal display adapter, the same installed package showed the welcome page. The install itself had finished.
- **Start has no Muse, but the script said it installed.** Sign in with the same Windows account you used for the install. The install applies only to that account.

If none of the notes above match, the window stays still, or the red text is not listed: open this repository's [Bug report](https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml). That opens the install-failure form directly. There is no template list to choose from. Include this release version (for example `muse-app-6.33.100.0`), the window exit code, the red text as printed, the Windows version, and whether this PC is x64 or arm64. Do not include an account, a password, a token, chat history, or the full path of your user folder. Sign-in, account, and subscription questions are not handled here. This page does not promise a reply time.

Online install on x64 has been run on a Windows 11 virtual machine. On 2026-12-20, a GitHub Actions `windows-11-arm` runner (image `windows-11-vs2026-arm64`, `PROCESSOR_ARCHITECTURE=ARM64`, Windows 11 Enterprise 25H2, build 26200.10251) used the `Install-Muse.ps1` from Release `muse-app-6.36.100.0` to install the official package offline. `Facebook.Muse` was not registered before the install. The arm64 runtime `2.7.2.0` was already present and was skipped. Afterward, `Get-AppxPackage` showed `Facebook.Muse_6.36.100.0_arm64__8xx8rvfyw5nnt`, Architecture Arm64, Status Ok. The SHA-256 checks for the main package and both runtimes were OK. The record is Actions run `50652361914`. Nobody signed in to Muse, and the app was not launched. This was a disposable hosted runner, not a PC kept for everyday ARM use.

## Verifying the packages

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle
Get-AuthenticodeSignature -LiteralPath .\Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle |
  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
```

Replace the file name with the package you are checking. Do not use `Facebook.Muse_*.msixbundle`. A wildcard also includes older packages in the same folder. `-LiteralPath` treats brackets in the name as ordinary characters.

- `Get-FileHash` prints a header, `Algorithm`, `Hash`, and `Path`, then one row: `SHA256`, the 64-character hash, and the full path. Compare that `Hash` with the line for that file name in `SHA256SUMS-windows.txt`. The list is lowercase and the command prints uppercase. Different case still matches. If it does not match, do not install. Delete that file and download it again from the same Release. The install script exits without calling the installer if any file does not match.
- With `SHA256SUMS-windows.txt` and the packages in the same directory, you can also compare them together. Name each runtime file. Do not use a wildcard:

  ```powershell
  Get-FileHash -Algorithm SHA256 -LiteralPath .\Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle, .\Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx, .\Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx
  Get-Content -LiteralPath .\SHA256SUMS-windows.txt
  ```

  Each checksum line is a 64-character hex hash, two spaces, and a file name. The hash must match the `Hash` above, ignoring case.
- The computed SHA-256 must match `SHA256SUMS-windows.txt` and `release-manifest.json`.
- Without `Format-List`, `Get-AuthenticodeSignature` prints a table whose columns are `SignerCertificate` (the thumbprint), `Status`, and `Path`. That is not a line that only says `Status`. With the `Format-List` above, `Status` must be `Valid` and `StatusMessage` must be `Signature verified.` The `SignerCertificate` `[Issuer]` must start with `CN=Microsoft Marketplace CA`. The Muse package `[Subject]` is a GUID-shaped `CN=...` and matches the package Publisher. `TimeStamperCertificate` must be present, with subject `CN=Microsoft Time-Stamp Service`.
- A `[Not After]` date before today only means that leaf certificate expired. It is not a reason to turn certificate checks off. Store leaf certificates last about three days. With a timestamp countersignature and `Status` still `Valid`, the signature is still good. On 2026-12-20, on a Windows 11 x64 virtual machine, the `6.27.0.0` package leaf had expired at `2026-12-19T17:18:58Z`, and the x64 runtime leaf had expired at `2026-12-11T17:07:59Z`. `Format-List` still showed `Status : Valid`, `StatusMessage : Signature verified.`, and `TimeStamperCertificate` was still there.
- Before publishing, the workflow checks file length, SHA-256, the Authenticode signature, publisher match, bundle version, inner `.msix` architectures, and that the `Microsoft.WindowsAppRuntime.2` dependency version meets the inner manifest.

## macOS

The 2026-12-17 work was a feasibility check, and the same public pages were rechecked on 2026-12-18. macOS is not integrated, and there is no promised date. [docs/macos-feasibility.md](docs/macos-feasibility.md) records sources and what was not verified.

What that day could confirm: `muse.ai` and the Meta Help Center both describe an official Muse app on Mac. What could not be confirmed is the installer itself: public pages had no `.dmg` or `.pkg` link, and the iTunes Search API returned no separate Mac App Store software record. Install steps are intentionally omitted.

A later mirror happens only if there is an official package that can be fetched again without signing in. Apple code signing and notarization have to be checked on macOS. A structural check on Linux CI is not notarization. The version is not forced to match the Windows package `6.36.100.0` or the iOS listing `21.0`.

## Linux plan

As of 2026-12-18 there is no official Linux desktop client. Snapcraft and the Ubuntu package index were checked that day and had no Meta Muse package, so this project does not provide or recommend any unofficial Linux repack.

If Meta publishes an official Linux desktop client, it will be mirrored the same way:

- take the original package only from an official channel, keeping its format and file name (whether that is `.deb`, `.rpm`, AppImage, or something else);
- compute SHA-256, and also check a GPG signature, repository metadata, or official checksum when Meta provides one;
- add `SHA256SUMS-linux.txt`, a `linux` field on `release-manifest.json`, and a Linux section on the download page;
- add Linux resolution and verification tests in CI.

## How it works

1. **Resolve the official URL**: `scripts/store-link` (C# / .NET 10) reads `WuCategoryId` from Microsoft DisplayCatalog, then calls FE3 `SyncUpdates` and `GetExtendedUpdateInfo2` to get the unmodified `.msixbundle` and dependency URLs on the Microsoft CDN.
2. **Probe the version**: `scripts/probe_release.py` reads the latest main-package version and builds a `muse-app-<version>` tag. An existing Release is skipped. `--force` is supported.
3. **Download and verify**: `scripts/mirror_windows.py` downloads the main package and dependencies, computes SHA-256, and on Windows calls `Get-AuthenticodeSignature`. On Linux, if `osslsigncode` is present, it checks PKCS#7 structure and that the signer is Microsoft Marketplace. That is not a full trust chain. It then parses `AppxBundleManifest.xml` and the inner `AppxManifest.xml`, checks version, publisher, architecture, and dependencies, and writes `release-manifest.json`, checksums, `release-notes.md`, and `Install-Muse.ps1`.
4. **Publish**: `.github/workflows/mirror.yml` uses a nominal hourly probe and can also be started manually. A GitHub scheduled run can arrive late or be dropped. That is not a promise to publish within a set number of hours. A merge to `main` also probes once. That probe does not stand in for a scheduled slot and is not part of the absence gap. A new version becomes a GitHub Release with the assets uploaded. A failed scheduled or manual run opens or comments on [Mirror workflow failed](https://github.com/Happiness-J/muse-app-mirror/issues?q=is%3Aissue+Mirror+workflow+failed), and the mirror badge above turns red. Green only means the latest run succeeded, and that run can be a `push` to `main`. A dropped scheduled slot can leave the badge green. Later failures stay on that same open issue. The next scheduled run opens **Mirror schedule was absent** when the previous scheduled run is more than 6 hours older, and a later on-time scheduled run closes every open issue with that title. A manual run and a `push` run neither open nor close that issue. A store runtime version change with the same Muse package opens **Mirror runtime version changed**. A later probe with the same change comments on that issue and does not open another. It closes every open issue with that title when the store runtime matches the published release again, including after the next Muse release carries the new runtime. It does not republish the same version, and it does not close the failure or absence issue. The troubleshooting entry is [operations](docs/operations.md), under "失败 Issue" and "故障时怎么判断、怎么重试".
5. **Download page**: the static `web/` page reads the latest GitHub Release and shows direct links, checksum files, and release info.

> The version is whatever latest Store package FE3 resolves. DisplayCatalog can lag (on 2026-12-17 the catalog still said `6.27.0.0` while FE3 already returned `6.31.0.0`). The manifest records both.

## Version and release rules

- The current Windows Release tag is `muse-app-<version>`. On 2026-12-23, latest is `muse-app-7.16.0.0` (published `2026-12-23T14:27:12Z`). `muse-app-6.39.200.0`, `muse-app-6.36.100.0`, `muse-app-6.33.100.0`, `muse-app-6.31.0.0`, `muse-app-6.27.0.0`, and `muse-app-6.25.0.0` are still kept, but they are not latest. The one-line command without `-ReleaseTag`, and the download page, follow latest only. Older tags stay, and a newer version does not remove them.
- Published versions, newest first: `7.16.0.0` was published at `2026-12-23T14:27:12Z`, main package 226692270 bytes, and is latest; `6.39.200.0` at `2026-12-22T12:11:40Z`, 222738263 bytes; `6.36.100.0` at `2026-12-19T01:48:20Z`, 222633742 bytes; `6.33.100.0` at `2026-12-18T01:50:11Z`, 222408499 bytes; `6.31.0.0` at `2026-12-17T01:18:08Z`, 222340482 bytes; `6.27.0.0` at `2026-12-16T19:02:00Z`, 222307897 bytes; `6.25.0.0` at `2026-12-16T16:31:28Z`, 222129201 bytes. Those facts only say when this mirror kept that package and how large it is. This repository has no Muse app changelog and does not describe what changed inside the official app.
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
4. The workflow creates a `muse-app-<version>` tag and Release and uploads the Muse package plus both runtimes. Those three files together are about 320 MB in recent releases, and that changes with the version.
5. (Optional) Enable the GitHub Pages download page:
   - In **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**.
   - Push a `web/` change or run **Deploy Download Page** manually. `.github/workflows/pages.yml` publishes `web/`.
   - At `https://<owner>.github.io/muse-app-mirror/` the page infers the repository.
   - For a custom domain or a local preview, set `repo: "owner/muse-app-mirror"` in `web/config.js`.

## Contributing

How to report issues and send changes is in [CONTRIBUTING.en.md](CONTRIBUTING.en.md). That page has the local test command, the branch and pull-request rules, the privacy line, and the rule not to change official packages or the disclaimer.

## Local development

Requirements:

- .NET 10 SDK
- Python 3.12+. The probe uses the standard library only. Install `jsonschema==4.26.0` from `requirements.txt` before a download writes the release manifest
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
│   ├── pages.yml               # publish web/ to GitHub Pages
│   └── arm64-install.yml       # manual install of the latest Release on windows-11-arm; not a probe
├── scripts/
│   ├── store-link/             # DisplayCatalog → FE3 → Microsoft CDN resolver (C#)
│   ├── probe_release.py        # version probe and whether to publish
│   ├── mirror_windows.py       # download, signature/manifest checks, manifest, Install-Muse.ps1
│   ├── publish_release_assets.py  # turn dist/windows into a retryable Release upload plan
│   ├── report_workflow.py      # open, comment, or close the failure issue for a scheduled or manual run
│   └── install-windows.ps1     # installer kept in the repo; the Release asset is that run's Install-Muse.ps1
├── docs/
│   ├── architecture.md         # how probe, download, publish, and the download page connect
│   ├── operations.md           # publishing, failure handling, keeping old versions
│   ├── distribution-channels.md  # whether winget, Scoop, or Chocolatey fits; none is submitted
│   ├── share.md                  # short blurb to forward, one Chinese and one English
│   └── macos-feasibility.md    # macOS check rechecked 2026-12-22; not a supported platform
├── schemas/
│   └── release-manifest.schema.json
├── assets/
│   ├── mirror-banner.svg            # Chinese README banner for wide screens
│   ├── mirror-banner-narrow.svg     # Chinese README banner for narrow screens
│   ├── mirror-banner.en.svg         # English README banner for wide screens
│   ├── mirror-banner-narrow.en.svg  # English README banner for narrow screens
│   └── social-preview.png           # prepared 1280×640 repo social image; committing it does not replace GitHub's card
├── web/                        # download page source: index.html, 404.html, styles.css, app.js, config.js, robots.txt, sitemap.xml
├── tests/
│   ├── test_scripts.py
│   └── store_link_selection/   # C# tests for resolver selection; not part of a release
├── requirements.txt            # pins jsonschema==4.26.0; the probe stays on the standard library, and writing the release manifest needs it
├── CONTRIBUTING.md
├── CONTRIBUTING.en.md
├── SECURITY.md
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

That is usually enterprise or school sideloading policy, an App Installer restriction, or managed-device policy. Stop at the red text the script already printed, and give that line to this PC's administrator. Do not open another window with Run as administrator and run `Add-AppxPackage` there. That still registers Muse only for the account that opened that window, and it is not a way around the policy. A managed device needs an administrator to allow an app from outside the Store. This project will not and cannot bypass those limits.

### How do I know the package was not tampered with?

Download the full set from this repository's Releases. Compare SHA-256 with `SHA256SUMS-windows.txt` or `release-manifest.json`, then check that the Authenticode signature is `Valid`. Do not use files from an unknown cloud drive or a second repack.

### Does it auto-update?

No. This project only finds and archives official new versions. It does not change Muse's update logic and it does not leave a scheduled task on your computer. To move to the current latest build, run the line in [one command](#recommended-one-command) again. It downloads the latest Release and installs over the current one.

### The signing certificate lasts only a few days. Can I still install after it expires?

`signerNotAfter` is not an install deadline. The Store leaf certificate lasts about three days, so that date in `release-manifest.json` can be earlier than the day you download the package. All three published packages have an RFC 3161 timestamp countersignature (unauthenticated attribute `1.3.6.1.4.1.311.3.3.1` in `AppxSignature.p7x`). On 2026-12-17, on a Windows 11 VM, `Get-AuthenticodeSignature` still returned `Status=Valid` and a `TimeStamperCertificate` for both Windows App Runtime dependencies, whose leaf certificates had expired on 2026-12-11. The `6.27.0.0` main-package leaf expired at 2026-12-19T17:18:58Z. After that, on 2026-12-20, the mirror script installed `6.27.0.0` on the same Windows 11 x64 VM: exit code 0, Status Ok, and the signature check was still `Valid`. This is that one build, not a promise for later versions. The fields are in [docs/operations.md](docs/operations.md).

## Security, compliance, and non-goals

- **Will not**: modify, crack, inject, bundle, or repack official installers.
- **Will not**: bypass accounts, regions, licensing, payment, or enterprise/school device policy.
- **Will not**: publish third-party builds of unknown origin or an installer that pretends to be official.
- **Will not**: promise that Muse services work in every region or on every account.
- **Will**: mirror official installers unchanged and publish checksums, signature details, metadata, and the generation process.
- **Will**: extend to macOS and Linux by the same standard after Meta publishes those clients.

The full disclaimer is [DISCLAIMER.md](DISCLAIMER.md).

## License

- Source and docs in this repository: MIT, see [LICENSE](LICENSE). The repository page shows License as Other because the license text says it does not cover the mirrored official installers, so GitHub's detector does not match the standard MIT template. The body is still MIT, and it covers only what this repository wrote.
- Third-party code attribution is in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Upstream installers (Muse, Windows App Runtime, and others) remain under their own copyright and licenses. They are not covered by this repository's MIT License.
