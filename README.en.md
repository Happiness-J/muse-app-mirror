# muse-app-mirror

Muse for Windows download and install. Use this page when the Microsoft Store will not open, when Muse is installed without the Microsoft Store, or when search in the Store finds nothing. It does not change the Windows region. One Windows PowerShell command installs the official `.msixbundle` with the bytes unchanged. This is not the Microsoft Store entry. It is an unofficial mirror. The latest version is the [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest). A phone, Mac, or Linux machine cannot install it.

One command (Windows PowerShell, latest version):

&amp; ([scriptblock]::Create((irm https://github.com/<wbr>Happiness-J/<wbr>muse-app-mirror/<wbr>releases/<wbr>latest/<wbr>download/<wbr>Install-Muse.ps1))) -Online

> [!IMPORTANT]
> **Unofficial project.** This project is not affiliated with, partnered with, or endorsed by Meta Platforms, Inc. or Microsoft Corporation.  
> It mirrors an official installer unchanged, **without modifying, bundling, cracking, or bypassing** accounts, regions, licensing, or enterprise policy. If the Microsoft Store works for you, use the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M) instead.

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

A green mirror badge only means the latest run of this workflow succeeded. That run can be a `push` to `main`, not a scheduled slot. A dropped scheduled slot can leave the badge green. The [download page](https://happiness-j.github.io/muse-app-mirror/) puts the last successful probe time in the footer, not on the version line.

[![CI](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/ci.yml?label=CI)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/ci.yml)
[![mirror](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/mirror.yml?label=mirror)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/mirror.yml)

> Windows only for now. macOS and Linux are not integrated, and no date is promised.

A Mac or a Linux machine cannot install it. Do not download the `.msixbundle` and try to force it on. Where Meta offers Muse on other platforms is up to Meta's own pages. This page does not add links for those.

macOS recheck: the iOS listing moved from `20.1` to `21.0`. It is still the iOS listing `21.0`, not a Mac package.

## Platform status

| Platform | Status |
| --- | --- |
| Windows | Available. The Microsoft Store `.msixbundle`, plus Windows App Runtime |
| macOS | Not integrated. An official Mac app exists; the package channel is not confirmed. See `docs/macos-feasibility.md` |
| Linux | Not published by Meta yet |

Package identity `Facebook.Muse`, product ID `9PPFK9B2FP5M`, package family name `Facebook.Muse_8xx8rvfyw5nnt`. The main package is neutral and contains x64 and arm64. The runtime is `Microsoft.WindowsAppRuntime.2`.

## Download and install

The same line, with no line break:

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

For a manual download, open **Assets** on the latest Release and download the file whose name starts with `Facebook.Muse_` and ends with `.msixbundle`. Do not take the first row in that list. A name that starts with `uploading-` is a leftover temporary file, not an installer, and not a file to download. Put that package, both runtimes, `SHA256SUMS-windows.txt`, `release-manifest.json`, and `Install-Muse.ps1` in one folder. Do not add `-Online`.

On failure the script prints the reason and the next step. When the copy does not succeed, the line beside the button stays: `Not copied. Select the whole line above and copy it.` When the copy succeeds, the line beside the button says `Copied. Paste it into this PowerShell window and press Enter.` The button returns to `Copy` after a moment, and that success line goes away.

A normal window includes `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` An administrator window instead includes `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` The line `Nothing was installed. Run the same command again without -WhatIf.` belongs to a preview only when this version is not already installed and the command had neither `-Online` nor `-ReleaseTag`. With only `-ReleaseTag`, the line says `without -WhatIf, and keep` and the tag stays. `-WhatIf` with `-Online` stops before any download, at exit 25, because a preview does not download. When this version is already installed, the preview says `Nothing changed` and says that running the same command again without `-WhatIf` changes nothing. A second window on the same folder prints `Another install is already using this folder.` Open Start and search for `Muse`. The first launch stops on a welcome page and asks you to sign in with your own Meta account (the same kind of account used for Facebook or Instagram).

If Muse is already installed, paste the same command above and press Enter. It follows the latest release. When this version is already installed, the window says `Muse` and this version, then `is already installed`, and `Nothing changed`. The next line is the same as a fresh install: a normal window says `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`, and an administrator window says `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`. Remove it for this account only: `Get-AppxPackage Facebook.Muse | Remove-AppxPackage`. To install it again after that, paste the same whole line again. The script sees that this account has no Muse, prints `Installing`, and the exit code is 0. Do not remove Windows App Runtime.

If Muse is open while the runtime or the main package is being installed, the script stops. Close Muse, wait a moment, and run the same command again. If Windows says the deployment service is busy, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The copy already on this PC was left unchanged.

A normal window installs for this Windows account only. An administrator window registers Muse for every account on this PC. Muse in the Start menu is what that registration can see. Do not delete system files or change the registry. If a runtime that is already in use fails to update, Windows can report `0x80073D02`. Do not open another window with Run as administrator and run `Add-AppxPackage`. A runtime version change is recorded and alerted. It does not republish the same version. A repeat `Mirror runtime version changed` comments on that issue and does not open another. When the runtime matches the published release again, it comments if one is already open.

## Verifying the packages

```powershell
(Get-FileHash -Algorithm SHA256 -LiteralPath '.\<package file name>.msixbundle').Hash.ToLowerInvariant()
Get-AuthenticodeSignature -LiteralPath '.\<package file name>.msixbundle' |
  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
```

The printed hash is lowercase. It must match the line for that file in `SHA256SUMS-windows.txt`. `Get-FileHash` prints uppercase by default, so comparing that output to the line character by character does not match. The second line uses `Format-List`. `Status` should be Valid, `StatusMessage` should be `Signature verified.`, and the issuer CN is `Microsoft Marketplace CA` (then the end, a comma, or a space; `CAB` does not count). A leaf `[Not After]` before today, with a timestamp and `Status` still Valid, means the signature is still good. Do not turn certificate checks off. This repository's script does not carry that signature.

`6.27.0.0` still installed after the leaf date `2026-12-19T17:18:58Z`, with Status Valid, Status Ok, and exit code 0. That is this build, not a promise for later versions.

These red lines are the short names. The script prints the next step:

- `Invalid checksum line`: a checksum line is not a 64-character hash, two spaces, and a file name. 40 is also `SHA256SUMS-windows.txt` when that name is a folder. Move that folder aside, then put the checksum file in this same folder. Do not add `-Online` unless you meant to download a new copy. The list was not read, and nothing was installed.
- `Checksum entry is not a plain file name`: the name in the list contains a path, or it starts or ends with `.`. Windows drops a trailing dot before the hash, and a mismatch removes that file. The script now stops before the hash and the removal, and the file stays.
- `SHA256SUMS-windows.txt does not name a` Facebook.Muse `.msixbundle`.
- `Could not read release-manifest.json`: the manifest did not load, so nothing is installed.
- 25 is `-WhatIf` together with `-Online`. A preview does not download, so nothing was downloaded and nothing was installed. Drop `-Online` to preview files already in the folder, or drop `-WhatIf` to download and install. This is not a stopped download, and it is not exit code 30.
- 30 is a package download that stopped. The unfinished download was removed. Files that already match are kept. Without curl.exe this is the same code, and the red text says Could not download. When the red text says `proxy refused`, the next step is to sign in to this network's proxy, or ask whoever runs this network to allow github.com, then run the same command again in this window. Do not turn certificate checking off, and do not open another window with Run as administrator. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops on that sentence. HTTP 407 while checking a tag is exit code 22, not this code.
- 31 is a downloaded file whose byte count does not match the release. The unfinished download was removed. When the manifest lists no size for that file, nothing was downloaded, so there is no unfinished download.
- 42 is a file named by the checksum list that is missing, that file is 0 bytes, or that name is a folder here instead of a file.
- 46 is a recorded signature that did not pass, or the live check did not pass. A status other than Valid or Pkcs7Verified, a signer that is not Microsoft Marketplace CA, no Get-AuthenticodeSignature, that command failing, a live Status other than Valid, or a live signer that is not Microsoft Marketplace CA all stop, and nothing is installed. A recorded result that did not pass, a signer that is not Microsoft Marketplace CA, a live Status other than Valid, or a live signer that is not Microsoft Marketplace CA means download that file and release-manifest.json again. No Get-AuthenticodeSignature means run the same command in Windows PowerShell. That command failing means run the same command again. Do not turn certificate checking off.
- 39 is a name in this folder that is a folder, link, or junction. It was left unchanged, including anything it points at. The next step is to move that name aside, then run the same command again. Nothing was downloaded over it, and nothing was installed.
- 35 is a path that is too long. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is installed. The next step is a shorter folder, or `-Destination` naming a short folder such as `C:\MuseAppMirror`. Chinese characters and spaces in the folder name are fine.
- 10 is 32-bit Windows. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed. The next step is a 64-bit PC. Do not add `-Architecture x64` and run the command again on this PC.
- 11 is a request for the other architecture. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed. The red text names this PC's architecture and says the requested `-Architecture` cannot be installed. The next step is to drop `-Architecture` and run the same command again. Do not switch to the other architecture and try again.
- 16 is a Windows build below the manifest. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops. The files are already in the folder, and nothing is installed. The next step is a PC that meets that line, then the same command again. The red text says `Do not change -Architecture`, so leave `-Architecture` unchanged.
- 18 is an unrecognized architecture. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed. An empty `PROCESSOR_ARCHITECTURE` reaches this code, and the red text is `processor architecture was not recognized`. The next step is a PC that reports x64 or arm64, then the same command again. Do not add `-Architecture`. The published script (ScriptVersion 2026-12-28, 89515 bytes, CRLF, identical to the repository script after newline normalization) already names that next step.
- 26 is the execution policy blocking the downloaded `Install-Muse.ps1` before the script starts. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed. The next step is the one-line command in the window that is already open, or one `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`. Do not run `Set-ExecutionPolicy`, and do not turn security software off. A browser mark on the script is press `R`, not this code.
- 19 is a parameter that was not used as written. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and nothing is downloaded or installed. `-Help` is not a parameter; the next step is `-?`. An unknown parameter such as `-Nope` is dropped. `-Destination`, `-ReleaseTag`, or `-Architecture` with no value needs that value, or the parameter is dropped. `-Architecture ppc` accepts only `auto`, `x64`, or `arm64`. A parameter written twice is written once. A bare extra word is left off. The short `-On` does not download; the red text names the full `-Online`, and the next step is `-Online`.
- Red text says `-ReleaseTag` is not a release name. Red text says `-ReleaseTag` and `was not found`. Another status such as HTTP 500 is exit code 24: check the network, then run the same command again, and do not turn certificate checking off.
- `so that runtime is not downloaded`: this PC does not need the other architecture.
- 50 is the runtime not installing, so Muse was not installed either. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops. When the red text says `confirmation was canceled`, the next step is to run the same command again in this window and confirm. When the red text says `does not have permission`, the next step is for an administrator to allow an app from outside the Store, then run the same command again in this window. Do not open another window with Run as administrator. When the red text includes `PackagesInUseClosed`, the next step is to close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off.
- 52 is the main package not installing. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops, and the copy already on this PC was left unchanged. When the red text says `confirmation was canceled`, the next step is to run the same command again in this window and confirm. When the red text says `does not have permission`, the next step is for an administrator to allow an app from outside the Store, then run the same command again in this window. Do not open another window with Run as administrator. When the red text includes `PackagesInUseClosed`, the next step is to close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Any other failure means install the matching runtime .appx first, then run the same command again.
- If this PC already has a newer Muse, the script stops with exit code 51 and says it will not replace it with an older version. When the red text has no `-ReleaseTag`, the installed copy is left as it is. When the red text includes `-ReleaseTag` and that older tag, remove Muse for this account only, then run the same command again with that same `-ReleaseTag`.
- 53 is the main package handed to Windows without being registered for this account. The published Install-Muse.ps1 (ScriptVersion 2026-12-24) stops. The red text says `Muse was not registered for this account`. The next step is to sign in with the same Windows account used for this install, then run the same command again in this window. When the red text says an administrator blocked it, an administrator allows an app from outside the Store, then run the same command again in this window. Do not open another window with Run as administrator.

The MIT license does not cover the mirrored official installers: they are not covered by this repository's MIT License. The repository page shows License as Other.


A successful scheduled run more than 12 hours older opens `Mirror schedule was absent`. The gap counts only a schedule run whose conclusion is success; a cancelled or failed slot did not probe the store and is not the previous success. A manual run and a `push` run neither open nor close that issue. A failed run opens `Mirror workflow failed`. A draft tag stops the probe, and an unfinished prerelease is not a published package. See `docs/operations.md`.

## Version and release rules

The one-line command without `-ReleaseTag`, and the download page, follow latest only. On 2026-12-25, latest is `muse-app-7.19.0.0`. Older tags stay, and a newer version does not remove them. `muse-app-7.17.0.0` and `muse-app-7.16.0.0` stay too. This repository has no Muse app changelog.

| Version | Published | Bytes |
| --- | --- | --- |
| 7.19.0.0 | 2026-12-25T03:05:00Z | 227714195 bytes, and is latest |
| 7.17.0.0 | 2026-12-24T15:58:22Z | 227432582 |
| 7.16.0.0 | 2026-12-23T14:27:12Z | 226692270 |
| 6.39.200.0 | 2026-12-22T12:11:40Z | 222738263 |
| 6.36.100.0 | 2026-12-19T01:48:20Z | 222633742 |
| 6.33.100.0 | 2026-12-18T01:50:11Z | 222408499 |
| 6.31.0.0 | 2026-12-17T01:18:08Z | 222340482 |
| 6.27.0.0 | 2026-12-16T19:02:00Z | 222307897 |
| 6.25.0.0 | 2026-12-16T16:31:28Z | 222129201 |

## FAQ

**What is this?** An unofficial, byte-for-byte mirror of the official Muse Windows installer (`Facebook.Muse`, from the Microsoft Store, Product ID `9PPFK9B2FP5M`). A scheduled probe watches for new versions, published on [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest). Not affiliated with or endorsed by Meta or Microsoft.

**Where do I download Muse for Windows?** On the [download page](https://happiness-j.github.io/muse-app-mirror/) or from the [latest GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest). The one-line PowerShell command on this page installs the latest official `.msixbundle` as-is, with no Microsoft Store and no region change.

**The Microsoft Store won't open or Muse isn't listed there.** Use the one-line command above: it installs the same official package signed by `Microsoft Marketplace CA`, byte-for-byte identical to the Store one. When the Store works and lists Muse, prefer the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M).

**How does it relate to the Microsoft Store?** It is not a Store entry point and does not change your system region. When the Store works and the app is listed, prefer the [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M). When the Store is unreachable or the app cannot be found, the one-line command installs the same official package.

**Which platforms are supported?** Windows only (x64 and arm64). Phones, Mac, and Linux cannot install it; do not force-install the `.msixbundle` elsewhere. See `docs/macos-feasibility.md` for macOS.

**Is it official? Is it safe?** The main package is the official `.msixbundle` signed by `Microsoft Marketplace CA`. Downloads are verified byte-for-byte against `SHA256SUMS-windows.txt` and `release-manifest.json`, and the installer re-checks them; see "Verifying the packages". This project does not modify, bundle, crack, or bypass accounts, regions, licensing, or enterprise policy.

**How do I update?** Paste the same one-line command again and press Enter. It follows latest; when already on latest it prints `is already installed` and `Nothing changed`. Do not uninstall the Windows App Runtime.

**How do I uninstall?** Run `Get-AppxPackage Facebook.Muse | Remove-AppxPackage` for the current account. To reinstall, paste the same one-line command again.

**Do I need to sign in?** The first Muse launch stops at a welcome page; sign in with your own Meta account there. The installer itself needs no account.

## Contributing

See [CONTRIBUTING.en.md](CONTRIBUTING.en.md). Security reports go through [SECURITY.md](SECURITY.md). The full disclaimer is [DISCLAIMER.md](DISCLAIMER.md). Do not edit that text.


## Local development

`requirements.txt` pins `jsonschema==4.26.0`. Writing the release manifest needs it. The probe uses the standard library only. Separately, the probe stays on the standard library.

```powershell
python3 -m pip install -r requirements.txt
```

## Layout

- `scripts/install-windows.ps1`, published as `Install-Muse.ps1`. A same-version run does not republish packages; when the script on latest differs, only that asset is refreshed
- `scripts/probe_release.py`
- `scripts/mirror_windows.py`
- `scripts/publish_release_assets.py`
- `scripts/report_workflow.py`
- `web/index.html`, the download page source
- `web/app.js`
- `web/styles.css`
- `web/config.js`
- `docs/operations.md`
- `docs/architecture.md`
- `docs/distribution-channels.md`
- `docs/share.md`
- `docs/macos-feasibility.md`
- `web/robots.txt`
- `web/sitemap.xml`
- `web/404.html`
- `.github/workflows/arm64-install.yml`
- `requirements.txt`
- `CONTRIBUTING.en.md`
- `tests/store_link_selection/`
- `assets/social-preview.png` does not replace GitHub's card
- `jsonschema==4.26.0`. writing the release manifest needs it, and the probe stays on the standard library.

## License

Code in this repository is MIT. Official installers are not.
