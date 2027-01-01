# muse-app-mirror Install-Muse.ps1
# ScriptVersion: 2026-12-28
# The package version comes from the Release SHA256SUMS, not from this comment.
#Requires -Version 5.1
<#
.SYNOPSIS
    Verify and install the Muse packages downloaded from the unofficial mirror.

.DESCRIPTION
    Checks SHA-256 checksums for all package files in the script directory, installs the matching
    Microsoft Windows App Runtime dependency when needed, and then installs the Muse MSIX bundle.

.PARAMETER Architecture
    Target architecture: auto (default), x64, or arm64.

.PARAMETER VerifyOnly
    Only verify checksums; do not install anything.

.PARAMETER SkipDependencies
    Skip installing the bundled Windows App Runtime dependency package.

.PARAMETER Online
    Download the checksum list and every package it names from a GitHub Release
    before verifying and installing. Files that already match their checksum are
    not downloaded again. Omit it only when every package is already next to the
    script. Running the script from its Release URL turns this on automatically.

.PARAMETER ReleaseTag
    GitHub Release tag to download with -Online. Defaults to the latest release.
    With -WhatIf and without -Online, the preview keeps this tag in the next step.
    A local folder is not checked against the tag.

.PARAMETER WhatIf
    Preview the install and do not register a package. With -Online, stop before
    any download. With -ReleaseTag and without -Online, keep that tag in the
    next step.

.PARAMETER Repository
    GitHub repository that publishes the mirror, in owner/name form.

.PARAMETER Destination
    Directory that receives downloaded files. Defaults to the script directory.
#>
function Install-MuseMirror {
[CmdletBinding(SupportsShouldProcess = $true, PositionalBinding = $false)]
param(
    [string]$InstallCommandPath,
    [ValidateSet('auto', 'x64', 'arm64')]
    [string]$Architecture = 'auto',

    [switch]$VerifyOnly,

    [switch]$SkipDependencies,

    [switch]$Online,

    [string]$ReleaseTag,

    [string]$Repository = 'Happiness-J/muse-app-mirror',

    [string]$Destination
)

$ErrorActionPreference = 'Stop'

# -File binds parameters before any of this file runs, so -Help, a missing
# value, and a repeated switch never reach Stop-Install. The one-line command
# is the path that can say what to do next. A direct -File call of this same
# file is rebound through that path before the install body.
function Remove-DownloadFolderFromThisRun {
    # Stop-Install exits the process, so a catch around the download never runs.
    # A folder this run created is removed here, including a checksum list
    # written before a later file failed. A folder that already existed,
    # and anything outside that folder, is left alone.
    if (-not $script:removeEmptyDownloadFolder) {
        return
    }
    $folder = $script:downloadFolder
    if (-not $folder -or -not (Test-Path -LiteralPath $folder)) {
        return
    }
    Remove-Item -LiteralPath $folder -Recurse -Force -ErrorAction SilentlyContinue
}


function Test-InstallRunsAsAdministrator {
    # A normal window registers the package for this account only.
    # An elevated window registers that same package for every account on this PC.
    # The role check is not available on every PowerShell host. A host that
    # cannot answer is not an elevated window.
    $elevated = $false
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = [Security.Principal.WindowsPrincipal]::new($identity)
        $administratorRole = [Security.Principal.WindowsBuiltInRole]::Administrator
        $elevated = $principal.IsInRole($administratorRole)
    } catch {
        $elevated = $false
    }
    return $elevated
}

function Write-InstallScope {
    param($Version)

    if (Test-InstallRunsAsAdministrator) {
        Write-Host "Muse $Version is installed for every account on this PC (Status Ok). Launch it from the Start menu." -ForegroundColor Green
        Write-Host 'Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.'
        return
    }
    Write-Host "Muse $Version is installed for this account (Status Ok). Launch it from the Start menu." -ForegroundColor Green
    Write-Host 'Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.'
}

function Stop-Install {
    param(
        [int]$Code,
        [string]$Message
    )

    # The message is the red text. The host exit code is set before exit so
    # powershell -File, and the one-line scriptblock, both keep this number.
    # throw would leave that one-line command at 1 for every failure.
    Remove-DownloadFolderFromThisRun
    $Host.SetShouldExit($Code)
    Write-Host $Message -ForegroundColor Red
    exit $Code
}

$previewOnly = [bool]$WhatIfPreference
$WhatIfPreference = $false
$script:installLock = $null
$script:removeEmptyDownloadFolder = $false
# PowerShell 7 renders Write-Warning with ANSI when output is redirected.
# Plain text keeps the same wording as Windows PowerShell 5.1.
if (Get-Variable -Name PSStyle -ErrorAction SilentlyContinue) {
    $PSStyle.OutputRendering = 'PlainText'
}

function Get-NativeArchitecture {
    # The process architecture is the PC's. Offline tests set PROCESSOR_* in
    # their own PowerShell process before they call this script.
    $processorArchitecture = ([string]$env:PROCESSOR_ARCHITECTURE).ToUpperInvariant()
    $processorArchitectureWow = ([string]$env:PROCESSOR_ARCHITEW6432).ToUpperInvariant()
    # An x64 or x86 process on ARM64 still has PROCESSOR_ARCHITEW6432=ARM64.
    # That PC registers the arm64 runtime, not the x64 one.
    if ($processorArchitecture -eq 'ARM64' -or $processorArchitectureWow -eq 'ARM64') {
        return 'arm64'
    }
    if ($processorArchitecture -eq 'AMD64' -or $processorArchitectureWow -eq 'AMD64') {
        return 'x64'
    }

    # A 32-bit Windows PC reports x86. The Store package has x64 and arm64 only.
    # Treating x86 as x64 would download the wrong runtime and then fail the install.
    if ($processorArchitecture -eq 'X86' -and $processorArchitectureWow -ne 'AMD64') {
        return 'x86'
    }

    # An empty or unrecognized architecture is not an x64 PC. Guessing x64
    # would install the x64 runtime and then fail on the Muse package.
    return 'unknown'
}

function Get-TargetArchitecture {
    param([string]$Requested)

    $native = Get-NativeArchitecture
    if ($native -eq 'x86') {
        Stop-Install -Code 10 -Message "This PC is 32-bit (x86). This Muse package only has x64 and arm64, so it cannot be installed here. Nothing was downloaded and nothing was installed. Use a 64-bit PC. Do not add -Architecture x64 and run this command again on this PC."
    }
    if ($native -eq 'unknown') {
        Stop-Install -Code 18 -Message "This PC's processor architecture was not recognized. This Muse package only has x64 and arm64, so it cannot be installed until the architecture is known. Nothing was downloaded and nothing was installed. Use a PC that reports x64 or arm64, then run the same command again. Do not add -Architecture."
    }

    if ($Requested -eq 'auto') {
        return $native
    }

    if ($Requested -ne $native) {
        Stop-Install -Code 11 -Message "This PC is $native, so -Architecture $Requested cannot be installed. Run the command again without -Architecture."
    }

    return $Requested
}

function Get-WindowsBuild {
    # The registry is this PC. A missing key falls through to the OS version.
    $current = $null
    try {
        $current = Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
    } catch {
        $current = $null
    }
    if ($null -ne $current -and [string]$current.CurrentBuildNumber -match '^[0-9]+$') {
        return [int]$current.CurrentBuildNumber
    }
    return [int][Environment]::OSVersion.Version.Build
}

function Get-ManifestPackageIdentity {
    param($Manifest)

    $identity = ""
    if ($null -ne $Manifest -and $null -ne $Manifest.product) {
        $identity = ([string]$Manifest.product.packageIdentity).Trim()
    }
    if (-not $identity -and $null -ne $Manifest -and $null -ne $Manifest.windows) {
        $moniker = ([string]$Manifest.windows.packageMoniker).Trim()
        $separator = $moniker.IndexOf("_")
        if ($separator -gt 0) {
            $identity = $moniker.Substring(0, $separator)
        }
    }
    if ($identity -notmatch '^[A-Za-z0-9][A-Za-z0-9.]{0,63}$') {
        return $null
    }
    return $identity
}

function Test-ManifestHashesMatchChecksumList {
    param(
        $Manifest,
        [string]$ChecksumFile
    )

    # A replaced checksum list can name the bytes now in this folder. Those
    # bytes are still not this release when the manifest lists another hash.
    $listed = @{}
    foreach ($line in Get-Content -LiteralPath $ChecksumFile) {
        $trimmed = $line.Trim()
        if ($trimmed -match '^([0-9a-fA-F]{64})\s{2}(\S+)$') {
            $listed[$Matches[2]] = $Matches[1].ToLowerInvariant()
        }
    }

    $entries = @()
    if ($null -ne $Manifest -and $null -ne $Manifest.windows) {
        $windows = $Manifest.windows
        if ($windows.fileName) {
            $entries += [pscustomobject]@{
                FileName = [string]$windows.fileName
                Sha256 = [string]$windows.sha256
            }
        }
        foreach ($dependency in @($windows.dependencies)) {
            if ($null -ne $dependency -and $dependency.fileName) {
                $entries += [pscustomobject]@{
                    FileName = [string]$dependency.fileName
                    Sha256 = [string]$dependency.sha256
                }
            }
        }
    }

    foreach ($entry in $entries) {
        $declared = $entry.Sha256.Trim().ToLowerInvariant()
        if (-not $declared) {
            Stop-Install -Code 43 -Message "release-manifest.json names $($entry.FileName) but does not list a SHA-256 for it. SHA256SUMS-windows.txt cannot be compared with a missing hash, so this folder cannot be installed. Nothing was installed. Download release-manifest.json again into this same folder. Do not add -Online."
        }
        $checksumName = $entry.FileName
        if (-not $listed.ContainsKey($checksumName)) {
            $dotted = $checksumName.Replace('~', '.')
            if ($listed.ContainsKey($dotted)) {
                $checksumName = $dotted
            } else {
                continue
            }
        }
        $checksumHash = [string]$listed[$checksumName]
        if ($declared -notmatch '^[0-9a-f]{64}$' -or $declared -ne $checksumHash) {
            Stop-Install -Code 43 -Message "SHA256SUMS-windows.txt lists $checksumHash for $checksumName, but release-manifest.json lists $($entry.Sha256.Trim()) for that same file. Those two records are not the same file, so this folder cannot be installed. Nothing was installed. Download SHA256SUMS-windows.txt and release-manifest.json again into this same folder. Do not add -Online."
        }
    }
}


function Test-SignatureIssuerName {
    param([string]$Issuer)

    # The CN has to be Microsoft Marketplace CA, then the end, a comma, or a
    # space. Microsoft Marketplace CAB shares the prefix and does not pass.
    $normalized = (@($Issuer -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }) -join ', ').ToLowerInvariant()
    $prefix = 'cn=microsoft marketplace ca'
    if (-not $normalized.StartsWith($prefix)) {
        return $false
    }
    return $normalized.Length -eq $prefix.Length -or $normalized[$prefix.Length] -in @(',', ' ')
}

function Test-RecordedPackageSignature {
    param(
        $Manifest,
        [string]$PackageDirectory,
        [string]$BundleName,
        [string]$ArchitectureName,
        [string]$PackageIdentity
    )

    $targets = @()
    if ($null -ne $Manifest -and $null -ne $Manifest.windows) {
        $windows = $Manifest.windows
        $mainName = [string]$windows.fileName
        if (-not $mainName) {
            $mainName = $BundleName
        }
        $mainSignature = $null
        if ($null -ne $windows.verification) {
            $mainSignature = $windows.verification.signature
            if ($null -eq $mainSignature -and $windows.verification.authenticodeStatus) {
                $mainSignature = [pscustomobject]@{ status = [string]$windows.verification.authenticodeStatus }
            }
        }
        $targets += [pscustomobject]@{
            FileName = $mainName
            Signature = $mainSignature
        }
        foreach ($dependency in @($windows.dependencies)) {
            if ($null -eq $dependency -or -not $dependency.fileName) {
                continue
            }
            $dependencyName = [string]$dependency.fileName
            if ($dependencyName -notlike '*.appx' -or $dependencyName -notlike "*_${ArchitectureName}__*" -or $dependencyName -like ($PackageIdentity + '_*')) {
                continue
            }
            $targets += [pscustomobject]@{
                FileName = $dependencyName
                Signature = $dependency.signature
            }
        }
    }

    foreach ($target in $targets) {
        $packagePath = Join-Path $PackageDirectory $target.FileName
        if (-not (Test-Path -LiteralPath $packagePath -PathType Leaf)) {
            continue
        }
        $recorded = $false
        $status = ''
        $issuer = ''
        if ($null -ne $target.Signature) {
            $status = ([string]$target.Signature.status).Trim()
            $issuer = [string]$target.Signature.signerIssuer
            # An old manifest may name the file and hash without a signature
            # object. That is not a failed check. A status or issuer that is
            # present and did not pass still stops before install.
            $recorded = [bool]($status -or $issuer)
        }
        if ($recorded -and $status -ne 'Valid' -and $status -ne 'Pkcs7Verified') {
            $shown = $status
            if (-not $shown) {
                $shown = 'missing'
            }
            Stop-Install -Code 46 -Message "The recorded signature for $($target.FileName) did not pass ($shown). Nothing was installed. Download that file and release-manifest.json again into this same folder. Do not turn certificate checking off."
        }
        if ($recorded -and -not (Test-SignatureIssuerName -Issuer $issuer)) {
            Stop-Install -Code 46 -Message "The recorded signer for $($target.FileName) is not Microsoft Marketplace CA. Nothing was installed. Download that file and release-manifest.json again into this same folder. Do not turn certificate checking off."
        }

        # A manifest with no signature record is not a failed check. The live
        # command is only required once a status or issuer was recorded.
        if (-not $recorded) {
            continue
        }
        if (-not (Get-Command -Name Get-AuthenticodeSignature -ErrorAction SilentlyContinue)) {
            Stop-Install -Code 46 -Message "Get-AuthenticodeSignature is not available, so $($target.FileName) was not checked. Nothing was installed. Run this command in Windows PowerShell, where that command exists. Do not turn certificate checking off."
        }
        $live = $null
        try {
            $live = Get-AuthenticodeSignature -LiteralPath $packagePath -ErrorAction Stop
        } catch {
            $reason = Hide-LocalPath -Text $_.Exception.Message
            Stop-Install -Code 46 -Message "Get-AuthenticodeSignature could not check $($target.FileName). Nothing was installed. Run the same command again. Do not turn certificate checking off. Windows reported: $reason"
        }
        if ($null -eq $live -or [string]$live.Status -ne 'Valid') {
            $liveStatus = if ($null -eq $live) { 'missing' } else { [string]$live.Status }
            if (-not $liveStatus) {
                $liveStatus = 'missing'
            }
            Stop-Install -Code 46 -Message "Authenticode status for $($target.FileName) is $liveStatus, not Valid. Nothing was installed. Delete that file, download it again into this folder, and run the same command again. Do not turn certificate checking off."
        }
        $liveIssuer = ''
        if ($null -ne $live.SignerCertificate) {
            $liveIssuer = [string]$live.SignerCertificate.Issuer
        }
        if (-not (Test-SignatureIssuerName -Issuer $liveIssuer)) {
            Stop-Install -Code 46 -Message "The Authenticode signer for $($target.FileName) is not Microsoft Marketplace CA. Nothing was installed. Delete that file, download it again into this folder, and run the same command again. Do not turn certificate checking off."
        }
    }
}

function Test-MinimumWindowsBuild {
    param([string]$PackageDirectory)

    $manifestPath = Join-Path $PackageDirectory 'release-manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        Stop-Install -Code 17 -Message "release-manifest.json was not found next to the packages, so this PC's Windows build was not compared with this package. Nothing was installed. Download that file into the same folder, then run the command again. The copy already on this PC was left unchanged."
    }
    $manifest = $null
    try {
        $manifest = Get-Content -LiteralPath $manifestPath -Raw -ErrorAction Stop | ConvertFrom-Json
    } catch {
        $reason = Hide-LocalPath -Text $_.Exception.Message
        Stop-Install -Code 17 -Message "Could not read release-manifest.json, so this PC's Windows build was not compared with this package. Nothing was installed. Download that file again into the same folder, then run the command again. The copy already on this PC was left unchanged. Windows reported: $reason"
    }
    $declared = [string]$manifest.windows.minWindowsVersion
    $required = ConvertTo-DottedVersion -Text $declared
    if ($null -eq $required -or $required.Build -le 0) {
        Stop-Install -Code 17 -Message "release-manifest.json has no usable minimum Windows version, so this PC's Windows build was not compared with this package. Nothing was installed. Download that file again into the same folder, then run the command again. The copy already on this PC was left unchanged."
    }
    $build = Get-WindowsBuild
    # A build of 0 means this lookup has no Windows build. That is not an old
    # PC, so it is not compared. A numbered build below the manifest stops.
    if ($build -le 0 -or $build -ge $required.Build) {
        return
    }
    Stop-Install -Code 16 -Message "This PC is Windows build $build. This Muse package needs Windows build $($required.Build) or newer. Nothing was installed. The copy already on this PC was left unchanged. Use a PC on Windows build $($required.Build) or newer, then run the same command again. Do not change -Architecture."
}

function ConvertTo-DottedVersion {
    param([string]$Text)

    # [version]'2.7' is older than [version]'2.7.0.0'. Pad to four parts so a
    # shorter runtime version compares equal to the same number with trailing zeros.
    $parts = @($Text.Trim() -split '\.')
    if ($parts.Count -lt 1 -or $parts.Count -gt 4) {
        return $null
    }
    foreach ($part in $parts) {
        if ($part -notmatch '^[0-9]+$') {
            return $null
        }
    }
    while ($parts.Count -lt 4) {
        $parts += '0'
    }
    return [version]($parts -join '.')
}

function Select-HighestVersion {
    # Appx Version can be a dotted string. Sorting that property as text puts
    # 9.9.9.9 ahead of 10.0.0.0, so the downgrade check would see the lower copy.
    # Compare the padded numbers directly. Piping the package into Sort-Object
    # enumerates its properties, and the caller no longer has the package.
    param($Packages)

    $best = $null
    $bestVersion = $null
    foreach ($package in @($Packages)) {
        if ($null -eq $package) {
            continue
        }
        $compared = ConvertTo-DottedVersion -Text ([string]$package.Version)
        if ($null -eq $best -or ($null -ne $compared -and ($null -eq $bestVersion -or $compared -gt $bestVersion))) {
            $best = $package
            $bestVersion = $compared
        }
    }
    return $best
}

function Get-ReleaseDownloadBase {
    param(
        [string]$Repo,
        [string]$Tag
    )

    # Fixed asset names are served by github.com without the unauthenticated
    # releases API quota. "latest" and a tag both redirect to that tag.
    if ($Tag) {
        return "https://github.com/$Repo/releases/download/$Tag"
    }

    return "https://github.com/$Repo/releases/latest/download"
}

function Get-InstallLockPath {
    param([string]$Folder)

    # .NET GetFullPath follows the process working directory. Set-Location
    # changes only the PowerShell location, so a relative -Destination would
    # lock a different folder from the one this script reads. Root the
    # relative path at the PowerShell location first.
    $rooted = $Folder
    if (-not [System.IO.Path]::IsPathRooted($Folder)) {
        $rooted = Join-Path (Get-Location).Path $Folder
    }
    $full = [System.IO.Path]::GetFullPath($rooted)
    $digest = [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($full.TrimEnd('\', '/').ToLowerInvariant())
    )
    $name = ([System.BitConverter]::ToString($digest)).Replace('-', '').ToLowerInvariant().Substring(0, 32)
    return (Join-Path ([System.IO.Path]::GetTempPath()) ("muse-app-mirror-" + $name + ".lock"))
}

function Enter-InstallLock {
    param([string]$Folder)

    $path = Get-InstallLockPath -Folder $Folder
    # DeleteOnClose removes this lock when the handle closes, including
    # when Stop-Install exits the process. The path is still this folder's
    # own lock, so another window sharing it is unchanged.
    $stream = [System.IO.FileStream]::new(
        $path,
        [System.IO.FileMode]::OpenOrCreate,
        [System.IO.FileAccess]::ReadWrite,
        [System.IO.FileShare]::None,
        4096,
        [System.IO.FileOptions]::DeleteOnClose
    )
    try {
        $stream.SetLength(0)
        $bytes = [System.Text.Encoding]::UTF8.GetBytes([string]$PID)
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush()
    } catch {
        $stream.Dispose()
        throw
    }
    $script:installLock = $stream
}

function Exit-InstallLock {
    if ($null -ne $script:installLock) {
        $script:installLock.Dispose()
        $script:installLock = $null
    }
}

function Hide-LocalPath {
    param([string]$Text)

    # FileStream names the lock file. That path sits in the temp folder and
    # includes the account name. The red text is pasted into issues, so an
    # account folder is replaced. The Windows error itself stays. A path with
    # no account folder, such as a runner work folder, stays too.
    $account = '(?:Users|Documents and Settings)'
    $windowsAccount = '[A-Za-z]:\\(?:[^\s\\]+\\)*' + $account + '\\[^\s]+'
    $uncAccount = '\\\\(?:[^\s\\]+\\)+' + $account + '\\[^\s]+'
    $unixAccount = '(?:/Users/|/home/)[^\s]+'
    $localPath = '(?i)' + $windowsAccount + '|' + $uncAccount + '|' + $unixAccount
    $hidden = [regex]::Replace([string]$Text, $localPath, {
        param($match)
        $value = $match.Value
        $parts = @($value -split '[\\/]')
        $leaf = [string]$parts[-1]
        if ($leaf -match '\.') { return '[local path]\' + $leaf }
        return '[local path]'
    })
    if ($hidden.Length -gt 300) {
        $hidden = $hidden.Substring(0, 300)
    }
    return $hidden
}

function Test-HttpsUrl {
    param([string]$Url)

    $parsed = $Url -as [uri]
    if ($null -eq $parsed -or $parsed.Scheme -ne 'https' -or $parsed.IsUnc) {
        Stop-Install -Code 12 -Message "Refusing a download URL that is not https: $Url"
    }
}

function Get-CurlHttpStatus {
    param(
        [string]$CurlPath,
        [string]$Url
    )

    # Ask only for the status. --retry is off so a missing tag is one 404,
    # and a proxy or rate limit stays that status instead of looking missing.
    # Write to files. Assigning native output with 2>&1 fails on Windows
    # PowerShell 7 before curl.exe can run.
    $statusFile = Join-Path ([System.IO.Path]::GetTempPath()) ([System.IO.Path]::GetRandomFileName())
    $errorFile = Join-Path ([System.IO.Path]::GetTempPath()) ([System.IO.Path]::GetRandomFileName())
    $nativePreference = $null
    if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
        $nativePreference = $PSNativeCommandUseErrorActionPreference
        $PSNativeCommandUseErrorActionPreference = $false
    }
    try {
        & $CurlPath --silent --show-error --location --proto-redir =https --output NUL --write-out '%{http_code}' $Url 1> $statusFile 2> $errorFile
        $exitCode = $LASTEXITCODE
        # Read after the redirection closes. Windows PowerShell can still
        # hold the file when ReadAllText runs in the same statement as the
        # native command, and that is a file lock, not a missing tag.
        $status = ''
        $detail = ''
    } finally {
        if ($null -ne $nativePreference) {
            $PSNativeCommandUseErrorActionPreference = $nativePreference
        }
        if (Test-Path -LiteralPath $statusFile) {
            $status = ([System.IO.File]::ReadAllText($statusFile)).Trim()
        }
        if (Test-Path -LiteralPath $errorFile) {
            $detail = ([System.IO.File]::ReadAllText($errorFile)).Trim()
        }
        Remove-Item -LiteralPath $statusFile, $errorFile -Force -ErrorAction SilentlyContinue
    }
    if ($exitCode -ne 0) {
        # curl names the temp file it used. That path includes the account
        # folder. The red text is pasted into issues, so a local path is
        # replaced before the length cap. The host error itself stays.
        $detail = Hide-LocalPath -Text $detail
        Stop-Install -Code 20 -Message "Could not reach GitHub to check -ReleaseTag (curl.exe exit $exitCode). This does not mean the tag is missing. Check the network and run the same command again. Nothing was downloaded and nothing was installed. curl.exe reported: $detail"
    }
    if ($status -notmatch '^[0-9]{3}$') {
        # curl can print a local temp path when the status is not three digits.
        # The red text is pasted into issues, so hide that path before exit 20.
        $status = Hide-LocalPath -Text $status
        Stop-Install -Code 20 -Message "Could not read the GitHub response for -ReleaseTag. This does not mean the tag is missing. Check the network and run the same command again. Nothing was downloaded and nothing was installed. curl.exe reported: $status"
    }
    return $status
}

function Test-ReleaseTagExists {
    param(
        [string]$Repo,
        [string]$Tag
    )

    if (-not $Tag) {
        return
    }

    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if (-not $curl) {
        return
    }
    $url = "https://github.com/$Repo/releases/download/$Tag/SHA256SUMS-windows.txt"
    Test-HttpsUrl -Url $url
    $status = Get-CurlHttpStatus -CurlPath $curl.Source -Url $url
    if ($status -eq '200') {
        return
    }
    if ($status -eq '404') {
        Stop-Install -Code 21 -Message "-ReleaseTag $Tag was not found. The name is allowed, but this repository has no release with that tag. Nothing was downloaded and nothing was installed. Use the tag from the Release page, for example -ReleaseTag muse-app-6.33.100.0, or run the same command again without -ReleaseTag to install the latest release."
    }
    if ($status -eq '407') {
        Stop-Install -Code 22 -Message "Could not check -ReleaseTag $Tag because this PC's proxy refused the request (HTTP 407). This does not mean the tag is missing. Sign in to this network's proxy, or ask whoever runs it to allow github.com, then run the same command again in this window. Do not turn certificate checking off, and do not open another window with Run as administrator. Nothing was downloaded and nothing was installed."
    }
    if ($status -eq '403' -or $status -eq '429') {
        Stop-Install -Code 23 -Message "Could not check -ReleaseTag $Tag because GitHub refused or limited the request (HTTP $status). This does not mean the tag is missing. Wait, then run the same command again. Nothing was downloaded and nothing was installed."
    }
    Stop-Install -Code 24 -Message "Could not check -ReleaseTag $Tag (HTTP $status). This does not mean the tag is missing. Check the network and run the same command again. Do not turn certificate checking off. Nothing was downloaded and nothing was installed."
}

function Test-DownloadTargetStaysInFolder {
    param(
        [string]$FileName,
        [string]$TargetPath
    )

    # Move-Item -Force follows a symlink or junction and writes the file it
    # points at. A download name that is not a normal file in this folder is
    # left untouched. The same check covers the checksum list and a package.
    if (-not (Test-Path -LiteralPath $TargetPath)) {
        return
    }
    $item = Get-Item -LiteralPath $TargetPath -Force
    $linked = [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    if ($item.PSIsContainer -or $linked) {
        Stop-Install -Code 39 -Message "$FileName in this folder is a folder, link, or junction, not the downloaded file. It was left unchanged, including anything it points at. Move that name aside, then run the same command again. Nothing was downloaded over it, and no package was installed."
    }
}

function Save-ReleaseFile {
    param(
        [string]$Url,
        [string]$FileName,
        [string]$TargetPath,
        [long]$ExpectedSize = 0
    )

    Test-DownloadTargetStaysInFolder -FileName $FileName -TargetPath $TargetPath

    Test-HttpsUrl -Url $Url

    # A predictable sibling such as "<name>.download" can be planted as a directory,
    # junction, or symlink before this script runs. Download into a new random file
    # in the user temp directory, then replace the destination.
    $partPath = Join-Path ([System.IO.Path]::GetTempPath()) ('muse-app-mirror-part-' + [System.IO.Path]::GetRandomFileName())
    # Ctrl+C stops this process before finally, and before the red line that
    # says the unfinished download was removed. A random temp name is not the
    # package. Drop anything this download already wrote as soon as it exists.
    if (Get-Command -Name Register-EngineEvent -ErrorAction SilentlyContinue) {
        $null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -Action {
            if ($partPath -and (Test-Path -LiteralPath $partPath)) {
                Remove-Item -LiteralPath $partPath -Force -ErrorAction SilentlyContinue
            }
        }.GetNewClosure()
    }
    $curlErrorFile = $null
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    try {
        if ($curl) {
            # Invoke-WebRequest on this Windows build stopped a roughly 220 MB asset at 20 MB.
            # curl retries a fresh random file; it does not resume a planted file.
            # --location follows GitHub's release redirect, but only to https.
            # A redirect to file, http, or another scheme is refused.
            Write-Host "  Still working on $FileName. A slow connection can sit here for several minutes. This is not stuck, and nothing is installed yet."
            # --progress-bar is the only output while a large file is moving.
            # --silent would leave a slow download of a few hundred MB looking frozen.
            # Windows 10 ships curl 7.55.1. --retry-all-errors arrived in curl
            # 7.71.0, so that curl exits 2 before any byte is written. --retry
            # covers timeouts and HTTP 5xx. A refused connection is exit 7 and
            # is not one of those. --retry-connrefused has been in curl since
            # 7.52.0, so 7.55.1 retries that refusal instead of stopping.
            # stderr names the HTTP status for exit 22. PowerShell 7 can stop
            # the native command before $LASTEXITCODE is set when that stream
            # is assigned with 2>&1. Write it to a file instead.
            $curlErrorFile = Join-Path ([System.IO.Path]::GetTempPath()) ('muse-app-mirror-curl-' + [System.IO.Path]::GetRandomFileName())
            # PowerShell 7 turns a native non-zero exit into a statement-ending
            # error when this preference is true. curl writes the HTTP status
            # to stderr and exits 22, 23, 60, or 6. That error used to leave
            # the window at exit 1 before the red text below could name it.
            # Windows PowerShell 5.1 has no such preference. The tag check
            # already turns this off. Put the caller's value back afterward.
            $nativePreference = $null
            if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
                $nativePreference = $PSNativeCommandUseErrorActionPreference
                $PSNativeCommandUseErrorActionPreference = $false
            }
            try {
                & $curl.Source --fail --location --proto-redir =https --progress-bar --show-error --retry 5 --retry-connrefused --retry-delay 2 --output $partPath $Url 2> $curlErrorFile
            } finally {
                if ($null -ne $nativePreference) {
                    $PSNativeCommandUseErrorActionPreference = $nativePreference
                }
            }
            if ($LASTEXITCODE -ne 0) {
                $curlExit = $LASTEXITCODE
                $curlDetail = ''
                if (Test-Path -LiteralPath $curlErrorFile) {
                    $curlDetail = ([System.IO.File]::ReadAllText($curlErrorFile)).Trim()
                }
                if ($curlExit -eq 22) {
                    # Windows 10 curl 7.55.1 --retry repeats 500, 502, 503,
                    # and 504. 408, 429, 522, and 524 are not in that list.
                    # 407 and 403 are not either. Exit 22 after a retried
                    # status is not one more wait.
                    if ($curlDetail -match 'returned error: 403') {
                        Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit 22, HTTP 403). GitHub refused this download before any retry. This is not a rate limit, and it is not a missing release. Wait, then run the same command again. Do not turn certificate checking off, and do not open another window with Run as administrator. The unfinished download was removed. Files that already match are kept. No package was installed."
                    }
                    if ($curlDetail -match 'returned error: 407') {
                        Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit 22, HTTP 407). This PC's proxy refused the download. Sign in to this network's proxy, or ask whoever runs it to allow github.com, then run the same command again in this window. Do not turn certificate checking off, and do not open another window with Run as administrator. The unfinished download was removed. Files that already match are kept. No package was installed."
                    }
                    # Windows 10 curl 7.55.1 retries 500, 502, 503, and 504.
                    # 408, 429, 522, and 524 were added in later curl. 7.55.1
                    # returns those on the first response, so they are not 6 tries.
                    if ($curlDetail -match 'returned error: (500|502|503|504)') {
                        Stop-Install -Code 30 -Message "Could not download $FileName after 6 attempts (curl.exe exit 22, HTTP 500, 502, 503, or 504). curl.exe already retried this server response. Wait, then run the same command again. This is not a proxy refusal, and it is not a missing release. Do not turn certificate checking off, and do not open another window with Run as administrator. The unfinished download was removed. Files that already match are kept. No package was installed."
                    }
                    if ($curlDetail -match 'returned error: (408|429|522|524)') {
                        Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit 22, HTTP 408, 429, 522, or 524). Windows 10 curl 7.55.1 does not retry this response, so this was one try. Wait, then run the same command again. This is not a proxy refusal, and it is not a missing release. Do not turn certificate checking off, and do not open another window with Run as administrator. The unfinished download was removed. Files that already match are kept. No package was installed."
                    }
                    Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit 22). The lines above from curl.exe name an HTTP status this script does not classify. Check that status, then run the same command again. Do not turn certificate checking off, and do not open another window with Run as administrator. The unfinished download was removed. Files that already match are kept. No package was installed."
                }
                if ($curlExit -eq 60) {
                    Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit 60). Windows 10 curl 7.55.1 does not retry a TLS certificate check, so this was one try. The TLS certificate check failed. Stop there. Do not turn certificate checking off, and do not bypass this network's policy. Ask whoever runs this network to fix the TLS certificate, then run the same command again in this window. This is not a full disk, and it is not a missing release. The unfinished download was removed. Files that already match are kept. No package was installed."
                }
                if ($curlExit -eq 23) {
                    Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit 23). Windows 10 curl 7.55.1 does not retry a write that the disk could not finish, so this was one try. The download could not be written because the disk is full. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. The unfinished download was removed. Files that already match are kept. No package was installed."
                }
                if ($curlExit -eq 6) {
                    Stop-Install -Code 30 -Message "Could not download $FileName after 6 attempts (curl.exe exit 6). Windows 10 curl 7.55.1 retries a name that could not be resolved. Check the network connection and run the same command again. This is not a proxy refusal, a rate limit, or a full disk. The unfinished download was removed. Files that already match are kept. No package was installed."
                }
                if ($curlExit -eq 5 -or $curlExit -eq 28) {
                    Stop-Install -Code 30 -Message "Could not download $FileName after 6 attempts (curl.exe exit $curlExit). Windows 10 curl 7.55.1 retries a proxy name it could not resolve and a transfer that timed out. Exit 5 means it could not resolve the proxy name, and exit 28 means the whole operation timed out. curl.exe already retried this failure. Check the network connection and run the same command again. This is not a proxy refusal, a rate limit, or a full disk. The unfinished download was removed. Files that already match are kept. No package was installed."
                }
                Stop-Install -Code 30 -Message "Could not download $FileName (curl.exe exit $curlExit). curl.exe did not retry this failure. Windows 10 curl 7.55.1 retries a name that could not be resolved, a connection that timed out, a refused connection, and an HTTP 500, 502, 503, or 504 response. It does not retry HTTP 408, 429, 522, or 524. Check the network connection and run the same command again. This is not a proxy refusal, a rate limit, or a full disk. The unfinished download was removed. Files that already match are kept. No package was installed."
            }
        } else {
            try {
                Invoke-WebRequest -Uri $Url -OutFile $partPath -UseBasicParsing
            } catch {
                # The host names the temp file. That path includes the account
                # folder. The red text is pasted into issues, so an account
                # folder is replaced. The Windows error itself stays.
                $reason = Hide-LocalPath -Text $_.Exception.Message
                if ($reason -match 'disk|space|空间不足|0x80070070') {
                    Stop-Install -Code 30 -Message "Could not download $FileName because the disk is full. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. The unfinished download was removed. Files that already match are kept. No package was installed. Windows reported: $reason"
                }
                Stop-Install -Code 30 -Message "Could not download $FileName. Check the network connection and run the same command again. The unfinished download was removed. Files that already match are kept. No package was installed. Windows reported: $reason"
            }
        }

        if (-not (Test-Path -LiteralPath $partPath -PathType Leaf)) {
            Stop-Install -Code 32 -Message "Download for $FileName did not produce a file. The unfinished download was removed. Nothing was installed. Run the same command again. Files that already match are kept."
        }
        $downloaded = Get-Item -LiteralPath $partPath
        if (-not $downloaded.PSIsContainer -and $downloaded.Length -eq 0) {
            Stop-Install -Code 31 -Message "Downloaded $FileName is 0 bytes, so this copy cannot be installed. The unfinished download was removed. Run the same command again. No package was installed."
        }
        if (-not $downloaded.PSIsContainer -and $ExpectedSize -gt 0 -and $downloaded.Length -ne $ExpectedSize) {
            Stop-Install -Code 31 -Message "Downloaded $FileName is $($downloaded.Length) bytes; the release lists $ExpectedSize. The unfinished download was removed. Run the same command again. No package was installed."
        }
        if ($downloaded.PSIsContainer) {
            Stop-Install -Code 32 -Message "Download for $FileName did not produce a file. The unfinished download was removed. Nothing was installed. Run the same command again. Files that already match are kept."
        }

        try {
            Move-Item -LiteralPath $partPath -Destination $TargetPath -Force -ErrorAction Stop
        } catch {
            # Move-Item names the destination. That path includes the
            # account folder. The red text is pasted into issues, so an
            # account folder is replaced. The Windows error itself stays.
            $reason = Hide-LocalPath -Text $_.Exception.Message
            if ($reason -match 'denied|拒绝访问|unauthorized|0x80070005') {
                Stop-Install -Code 33 -Message "Could not save $FileName because this folder refused the write. Run the command again from a folder you can write, or add -Destination and name that folder. No package was installed. Windows reported: $reason"
            }
            if ($reason -match 'disk|space|空间不足|0x80070070') {
                Stop-Install -Code 34 -Message "Could not save $FileName because the disk is full. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. No package was installed. Windows reported: $reason"
            }
            if ($reason -match 'too long|路径太长|0x800700CE') {
                Stop-Install -Code 35 -Message "Could not save $FileName because this folder's path is too long. Pick a shorter folder, or add -Destination and name a short folder such as C:\MuseAppMirror. Chinese characters and spaces in the folder name are fine. No package was installed. Windows reported: $reason"
            }
            if ($reason -match 'being used by another process|used by another process|sharing violation|0x80070020') {
                Stop-Install -Code 38 -Message "Could not save $FileName because another program has that file open. Close Muse, File Explorer preview, and any antivirus scan of this folder, then run the same command again in this window. Do not turn security software off. Files that already match are kept. No package was installed. Windows reported: $reason"
            }
            Stop-Install -Code 35 -Message "Could not save $FileName into this folder. Pick a folder you can write, or add -Destination and name that folder, then run the same command again. No package was installed. Windows reported: $reason"
        }
    } finally {
        if ($partPath -and (Test-Path -LiteralPath $partPath)) {
            Remove-Item -LiteralPath $partPath -Force -ErrorAction SilentlyContinue
        }
        if ($curlErrorFile -and (Test-Path -LiteralPath $curlErrorFile)) {
            Remove-Item -LiteralPath $curlErrorFile -Force -ErrorAction SilentlyContinue
        }
    }
}


function Save-ReleaseFileUnlessCurrent {
    param(
        [string]$Url,
        [string]$FileName,
        [string]$TargetPath
    )

    # Download beside a random name. Replace the current file only when it differs.
    # The destination check also runs before the download, so a link is not fetched first.
    Test-DownloadTargetStaysInFolder -FileName $FileName -TargetPath $TargetPath
    $incoming = Join-Path ([System.IO.Path]::GetTempPath()) ([System.IO.Path]::GetRandomFileName())
    Save-ReleaseFile -Url $Url -FileName $FileName -TargetPath $incoming
    try {
        $incomingItem = Get-Item -LiteralPath $incoming -Force
        if ($incomingItem.PSIsContainer) {
            Stop-Install -Code 32 -Message "Download for $FileName did not produce a file. The unfinished download was removed. Nothing was installed. Run the same command again. Files that already match are kept."
        }
        $incomingHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $incoming).Hash.ToLowerInvariant()
        if (Test-Path -LiteralPath $TargetPath) {
            $existing = Get-Item -LiteralPath $TargetPath -Force
            if (-not $existing.PSIsContainer) {
                $currentHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $TargetPath).Hash.ToLowerInvariant()
                if ($currentHash -eq $incomingHash) {
                    Write-Host "  keep  $FileName (already matches this release)"
                    return
                }
            }
            Write-Host "  replace  $FileName (the copy here does not match this release, so it will be downloaded again)"
        } else {
            Write-Host "  download  $FileName" -ForegroundColor Cyan
        }
        try {
            Move-Item -LiteralPath $incoming -Destination $TargetPath -Force -ErrorAction Stop
        } catch {
            # Move-Item names the destination. That path includes the
            # account folder. The red text is pasted into issues, so an
            # account folder is replaced. The Windows error itself stays.
            $reason = Hide-LocalPath -Text $_.Exception.Message
            if ($reason -match 'denied|拒绝访问|unauthorized|0x80070005') {
                Stop-Install -Code 33 -Message "Could not save $FileName because this folder refused the write. Run the command again from a folder you can write, or add -Destination and name that folder. No package was installed. Windows reported: $reason"
            }
            if ($reason -match 'disk|space|空间不足|0x80070070') {
                Stop-Install -Code 34 -Message "Could not save $FileName because the disk is full. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. No package was installed. Windows reported: $reason"
            }
            if ($reason -match 'too long|路径太长|0x800700CE') {
                Stop-Install -Code 35 -Message "Could not save $FileName because this folder's path is too long. Pick a shorter folder, or add -Destination and name a short folder such as C:\MuseAppMirror. Chinese characters and spaces in the folder name are fine. No package was installed. Windows reported: $reason"
            }
            if ($reason -match 'being used by another process|used by another process|sharing violation|0x80070020') {
                Stop-Install -Code 38 -Message "Could not save $FileName because another program has that file open. Close Muse, File Explorer preview, and any antivirus scan of this folder, then run the same command again in this window. Do not turn security software off. Files that already match are kept. No package was installed. Windows reported: $reason"
            }
            Stop-Install -Code 35 -Message "Could not save $FileName into this folder. Pick a folder you can write, or add -Destination and name that folder, then run the same command again. No package was installed. Windows reported: $reason"
        }
    } finally {
        if (Test-Path -LiteralPath $incoming) {
            Remove-Item -LiteralPath $incoming -Force -ErrorAction SilentlyContinue
        }
    }
}

function Receive-ReleasePackages {
    param(
        [string]$Repo,
        [string]$Tag,
        [string]$TargetDirectory
    )

    if ($Repo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {
        Stop-Install -Code 12 -Message "-Repository $Repo is not owner/name. Run the same command again and leave -Repository off. Nothing was downloaded and nothing was installed."
    }

    # A release tag is one name, such as muse-app-6.33.100.0. A space, slash,
    # or question mark is not a tag. Stop before creating a folder or downloading.
    if ($Tag -and $Tag -notmatch '^[A-Za-z0-9._-]{1,128}$') {
        Stop-Install -Code 13 -Message "-ReleaseTag $Tag is not a release name. Use the tag from the Release page, for example -ReleaseTag muse-app-6.33.100.0, or run the same command again without -ReleaseTag to install the latest release. Nothing was downloaded and nothing was installed."
    }

    # A well-formed tag can still be absent. A 404 stops here. A proxy,
    # rate limit, or connection failure says so, and is not reported as a missing tag.
    Test-ReleaseTagExists -Repo $Repo -Tag $Tag

    try {
        New-Item -ItemType Directory -Force -Path $TargetDirectory -ErrorAction Stop | Out-Null
    } catch {
        $reason = $_.Exception.Message
        if ($reason -match 'denied|拒绝访问|unauthorized|0x80070005') {
            Stop-Install -Code 33 -Message "Could not create the download folder because this account cannot write there. Pick a folder you can write, or add -Destination and name that folder. No package was installed. Windows reported: $reason"
        }
        if ($reason -match 'disk|space|空间不足|0x80070070') {
            Stop-Install -Code 34 -Message "Could not create the download folder because the disk is full. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again. No package was installed. Windows reported: $reason"
        }
        if ($reason -match 'too long|路径太长|0x800700CE') {
            Stop-Install -Code 35 -Message "Could not create the download folder because this path is too long. Pick a shorter folder, or add -Destination and name a short folder such as C:\MuseAppMirror. Chinese characters and spaces in the folder name are fine. No package was installed. Windows reported: $reason"
        }
        Stop-Install -Code 35 -Message "Could not create the download folder. No package was installed. Windows reported: $reason"
    }
    # The package lands in the destination, but curl writes it first as a new
    # random file in the Windows temp directory. A full temp disk still fails
    # the download when the destination itself has room. Check both before
    # any byte is requested. The same disk is checked once.
    $spaceRoots = @(
        [System.IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $TargetDirectory).Path)
    )
    $tempRoot = [System.IO.Path]::GetPathRoot([System.IO.Path]::GetTempPath())
    if ($tempRoot -and ($spaceRoots -notcontains $tempRoot)) {
        $spaceRoots += $tempRoot
    }
    foreach ($folderRoot in $spaceRoots) {
        $driveName = $folderRoot.TrimEnd('\', '/')
        # A drive letter is "C:\". A UNC share is "\\server\share".
        # "/" is not a drive name. Get-PSDrive rejects an empty name before -ErrorAction can hide it.
        $spaceName = $null
        if ($driveName.Length -ge 2 -and $driveName[1] -eq ':') {
            $spaceName = $driveName.Substring(0, 1)
        } elseif ($driveName.StartsWith('\\') -and $driveName.Length -gt 2) {
            $spaceName = $driveName
        }
        if ($spaceName) {
            $drive = Get-PSDrive -Name $spaceName -ErrorAction SilentlyContinue
            if ($null -ne $drive -and $null -ne $drive.Free -and $drive.Free -lt 700MB) {
                Stop-Install -Code 36 -Message "Not enough free disk space to download Muse and its runtime (about 220 MB for Muse in recent releases, plus about 50 MB for the runtime). Free at least 700 MB on $folderRoot, then run the same command again. No package was installed."
            }
        }
    }

    $downloadBase = Get-ReleaseDownloadBase -Repo $Repo -Tag $Tag
    Test-HttpsUrl -Url "$downloadBase/SHA256SUMS-windows.txt"
    $releaseLabel = if ($Tag) { $Tag } else { 'latest' }
    Write-Host "Downloading release files from $Repo ($releaseLabel)..." -ForegroundColor Cyan
    Write-Host "  This step saves the checksum list, then each package. A finished file that already matches is kept."

    $checksumPath = Join-Path $TargetDirectory 'SHA256SUMS-windows.txt'
    Save-ReleaseFileUnlessCurrent -Url "$downloadBase/SHA256SUMS-windows.txt" -FileName 'SHA256SUMS-windows.txt' -TargetPath $checksumPath

    $manifestPath = Join-Path $TargetDirectory 'release-manifest.json'
    Save-ReleaseFileUnlessCurrent -Url "$downloadBase/release-manifest.json" -FileName 'release-manifest.json' -TargetPath $manifestPath
    $sizeByName = @{}
    try {
        $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        $candidates = @($manifest.windows)
        if ($manifest.windows.dependencies) {
            $candidates += @($manifest.windows.dependencies)
        }
        foreach ($candidate in $candidates) {
            if ($candidate.fileName -and $candidate.contentLength) {
                # Manifest fileName may still use the package moniker's "~".
                # Release asset names replace that character with ".".
                $assetName = [string]$candidate.fileName
                $sizeByName[$assetName] = [int64]$candidate.contentLength
                $sizeByName[$assetName.Replace('~', '.')] = [int64]$candidate.contentLength
            }
        }
    } catch {
        Stop-Install -Code 37 -Message "Could not read release-manifest.json from $Repo. No package was installed. Download the packages from the Release page instead, then run Install-Muse.ps1 in that folder without -Online. Windows reported: $($_.Exception.Message)"
    }

    foreach ($line in Get-Content -LiteralPath $checksumPath) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#')) {
            continue
        }
        if ($trimmed -notmatch '^([0-9a-fA-F]{64})\s{2}(\S+)$') {
            Stop-Install -Code 40 -Message "Invalid checksum line in SHA256SUMS-windows.txt: $line. That line is not a 64-character hash, two spaces, and one file name, so this checksum list cannot be used. Nothing else is downloaded and nothing is installed. Run the same command again. If the same red line comes back, download the packages from the Release page and run Install-Muse.ps1 in that folder without -Online."
        }

        $expectedHash = $Matches[1].ToLowerInvariant()
        $fileName = $Matches[2]
        # Windows drops a trailing dot before the hash. "package." then names
        # "package", and a mismatch removes that other file. Stop first.
        if ($fileName -match '[\\/]' -or $fileName -match '^\.' -or $fileName.EndsWith('.')) { 
            Stop-Install -Code 41 -Message "Checksum entry is not a plain file name: $fileName. A checksum line has to name one file in this folder, not a path, so this checksum list cannot be used. Nothing is downloaded and nothing is installed. Download SHA256SUMS-windows.txt from the Release page again into this same folder. Do not add -Online unless you meant to download a new copy."
        }

        $filePath = Join-Path $TargetDirectory $fileName
        # The checksum list names both runtime architectures. Online install
        # only needs the one this PC can register. A file already here is still
        # checked, so a bad copy is not left behind for the offline verify.
        $otherRuntime = $fileName -like '*.appx' -and $fileName -like '*_*__*' -and $fileName -notlike '*.msixbundle' -and $fileName -notlike "*_${architectureName}__*"
        if ($otherRuntime -and -not (Test-Path -LiteralPath $filePath)) {
            Write-Host "  skip  $fileName (this PC is $architectureName, so that runtime is not downloaded)"
            continue
        }
        if (Test-Path -LiteralPath $filePath) {
            $existingHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $filePath).Hash.ToLowerInvariant()
            if ($existingHash -eq $expectedHash) {
                Write-Host "  keep  $fileName (already matches this release)"
                continue
            }
            Write-Host "  replace  $fileName (the copy here does not match this release, so it will be downloaded again)"
        }

        $expectedSize = 0
        if ($sizeByName.ContainsKey($fileName)) {
            $expectedSize = $sizeByName[$fileName]
        }
        if ($expectedSize -le 0) {
            Stop-Install -Code 31 -Message "release-manifest.json does not list a size for $fileName, so this file cannot be downloaded. Nothing was installed. Download the packages from the Release page, then run Install-Muse.ps1 in that folder without -Online."
        }
        $fileUrl = "$downloadBase/$([uri]::EscapeDataString($fileName))"
        Test-HttpsUrl -Url $fileUrl
        Write-Host "  download  $fileName" -ForegroundColor Cyan
        Save-ReleaseFile -Url $fileUrl -FileName $fileName -TargetPath $filePath -ExpectedSize $expectedSize
    }

    Write-Host "Downloaded packages for release $releaseLabel. Next: checksums." -ForegroundColor Green
}

$architectureName = Get-TargetArchitecture -Requested $Architecture
if (-not $InstallCommandPath) {
    $InstallCommandPath = $PSCommandPath
}
if (-not $InstallCommandPath) {
    $InstallCommandPath = $MyInvocation.PSCommandPath
}
$installCommandPath = $InstallCommandPath
$installScriptRoot = $PSScriptRoot
if (-not $installScriptRoot -and $installCommandPath -and ($installCommandPath -notmatch '(?i)^https?://')) {
    $installScriptRoot = Split-Path -Parent $installCommandPath
}
# A release URL in $PSCommandPath means this file was run from the Release.
$invokedFromRelease = [bool]($installCommandPath -and ($PSCommandPath -match '(?i)^https?://' -or $installCommandPath -match '(?i)^https?://'))
if ($Destination) {
    # A value that is only spaces is still bound. It is not a folder, and
    # New-Item reports success for it before Resolve-Path throws. Stop before
    # the install lock, a download, or that uncaught error.
    if ($Destination.Trim().Length -eq 0) {
        Stop-Install -Code 35 -Message "-Destination needs a folder path. A value that is only spaces is not a folder. Run the same command again with a folder for -Destination, or drop -Destination. Nothing was downloaded and nothing was installed."
    }
    $packageDir = $Destination
} elseif ($invokedFromRelease -or -not $installScriptRoot) {
    $packageDir = Join-Path ([Environment]::GetFolderPath('UserProfile')) 'MuseAppMirror'
} else {
    $packageDir = $installScriptRoot
}
$packageDirExisted = Test-Path -LiteralPath $packageDir
try {
    Enter-InstallLock -Folder $packageDir
} catch {
    $lockReason = Hide-LocalPath -Text $_.Exception.Message
    $lockBusy = $lockReason -match 'being used by another process|used by another process|sharing violation|0x80070020'
    if ($lockBusy) {
        Stop-Install -Code 14 -Message "Another install is already using this folder. Wait until that window finishes, then run this command again. This window did not download or install anything. Windows reported: $lockReason"
    }
    Stop-Install -Code 14 -Message "Could not create the install lock for this folder, so this window did not download or install anything. This is not another window using the folder. Check that this account can create a file in the Windows temp folder, then run the same command again. Windows reported: $lockReason"
}
try {
    if ($previewOnly -and ($Online -or $invokedFromRelease)) {
        # -WhatIf previews the install. It does not download a release first.
        Stop-Install -Code 25 -Message "-WhatIf only previews an install, so it does not download. -Online downloads before that preview. Run the same command again without -Online to preview files already in this folder, or without -WhatIf to download and install. Nothing was downloaded and nothing was installed."
    }
    if ($Online -or $invokedFromRelease) {
        if (-not $packageDirExisted) {
            $script:downloadFolder = $packageDir
            $script:removeEmptyDownloadFolder = $true
        }
        try {
            Receive-ReleasePackages -Repo $Repository -Tag $ReleaseTag -TargetDirectory $packageDir
        } catch {
            Remove-DownloadFolderFromThisRun
            throw
        }
        $script:removeEmptyDownloadFolder = $false
    }
    $checksumFile = Join-Path $packageDir 'SHA256SUMS-windows.txt'

    if (-not (Test-Path -LiteralPath $checksumFile)) {
        Stop-Install -Code 15 -Message 'SHA256SUMS-windows.txt was not found next to this script. Put the checksum file in the same folder as the packages, or run the command again with -Online. No package was installed.'
    }

    # Get-Content throws exit 1 when this name is a directory. A download that
    # lands on a folder or link already stops at 39. This is the offline path,
    # before any line is read and before Get-FileHash.
    $checksumItem = Get-Item -LiteralPath $checksumFile -Force
    if ($checksumItem.PSIsContainer) {
        Stop-Install -Code 40 -Message 'SHA256SUMS-windows.txt in this folder is a folder, not the checksum file. Move that folder aside, download the checksum file into this same folder, and run the script again. Do not add -Online unless you meant to download a new copy. Nothing was installed.'
    }

    Write-Host 'Verifying package checksums...' -ForegroundColor Cyan
    $verifiedFiles = 0
    $verifiedNames = @()
    foreach ($line in Get-Content -LiteralPath $checksumFile) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#')) {
            continue
        }
        if ($trimmed -notmatch '^([0-9a-fA-F]{64})\s{2}(\S+)$') {
            Stop-Install -Code 40 -Message "Invalid checksum line in SHA256SUMS-windows.txt: $line. That line is not a 64-character hash, two spaces, and one file name, so this checksum list cannot be used. Nothing is installed. Download SHA256SUMS-windows.txt from the Release page again into this same folder. Do not add -Online unless you meant to download a new copy."
        }

        $expectedHash = $Matches[1].ToLowerInvariant()
        $fileName = $Matches[2]
        # Windows drops a trailing dot before the hash. "package." then names
        # "package", and a mismatch removes that other file. Stop first.
        if ($fileName -match '[\\/]' -or $fileName -match '^\.' -or $fileName.EndsWith('.')) {
            Stop-Install -Code 41 -Message "Checksum entry is not a plain file name: $fileName. A checksum line has to name one file in this folder, not a path, so this checksum list cannot be used. Nothing is downloaded and nothing is installed. Download SHA256SUMS-windows.txt from the Release page again into this same folder. Do not add -Online unless you meant to download a new copy."
        }
        $filePath = Join-Path $packageDir $fileName
        if (-not (Test-Path -LiteralPath $filePath)) {
            # Online mode does not download the other architecture. A folder that
            # already has every file, including a manual download, still checks all of them.
            $otherRuntime = ($Online -or $invokedFromRelease) -and $fileName -like '*.appx' -and $fileName -like '*_*__*' -and $fileName -notlike '*.msixbundle' -and $fileName -notlike "*_${architectureName}__*"
            if ($otherRuntime) {
                Write-Host "  skip  $fileName (not downloaded; this PC is $architectureName)"
                continue
            }
            Stop-Install -Code 42 -Message "Missing file listed in SHA256SUMS-windows.txt: $fileName. Download that file into this same folder, then run it again. No package was installed."
        }

        $listedFile = Get-Item -LiteralPath $filePath -Force
        if ($listedFile.PSIsContainer) {
            Stop-Install -Code 42 -Message "SHA256SUMS-windows.txt names $fileName, but that name is a folder in this directory, not the package file. Move the folder aside, download the file into this same folder, and run the script again. No package was installed."
        }
        if ($listedFile.Length -eq 0) {
            Stop-Install -Code 42 -Message "File listed in SHA256SUMS-windows.txt is 0 bytes: $fileName. Delete that file, download it again into this folder, and run the script again. No package was installed."
        }
        $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $filePath).Hash.ToLowerInvariant()
        if ($actualHash -ne $expectedHash) {
            # A failed copy left in this folder fails the next run the same way.
            # Remove only this file. The checksum list and the other packages stay.
            Remove-Item -LiteralPath $filePath -Force -ErrorAction SilentlyContinue
            if (Test-Path -LiteralPath $filePath) {
                Stop-Install -Code 43 -Message "SHA-256 mismatch for $fileName. Expected $expectedHash, got $actualHash. That file is still in this folder because it could not be removed. Close Muse, File Explorer preview, and any antivirus scan of this folder, then delete $fileName and run this script again. No package was installed."
            }
            Stop-Install -Code 43 -Message "SHA-256 mismatch for $fileName. Expected $expectedHash, got $actualHash. That file was removed. Download it again into this same folder, then run this script again. Files that already match are kept. No package was installed."
        }

        Write-Host "  OK  $fileName"
        $verifiedFiles += 1
        $verifiedNames += $fileName
    }

    $manifestPath = Join-Path $packageDir 'release-manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        Stop-Install -Code 45 -Message "release-manifest.json was not found next to the packages, so this script cannot tell which .msixbundle is Muse. Nothing was installed. Download release-manifest.json from the Release page into this same folder, then run Install-Muse.ps1 again. Do not add -Online. The copy already on this PC was left unchanged."
    }
    $packageManifest = $null
    try {
        $packageManifest = Get-Content -LiteralPath $manifestPath -Raw -ErrorAction Stop | ConvertFrom-Json
    } catch {
        $reason = Hide-LocalPath -Text $_.Exception.Message
        Stop-Install -Code 45 -Message "Could not read release-manifest.json, so this script cannot tell which .msixbundle is Muse. Nothing was installed. Download that file again into the same folder, then run the command again. The copy already on this PC was left unchanged. Windows reported: $reason"
    }
    $packageIdentity = Get-ManifestPackageIdentity -Manifest $packageManifest
    if (-not $packageIdentity) {
        Stop-Install -Code 45 -Message "release-manifest.json has no usable package identity, so this script cannot tell which .msixbundle is Muse. Nothing was installed. Download that file again into the same folder, then run the command again. The copy already on this PC was left unchanged."
    }
    Test-ManifestHashesMatchChecksumList -Manifest $packageManifest -ChecksumFile $checksumFile
    $bundlePattern = '^([0-9a-fA-F]{64})\s{2}(' + [regex]::Escape($packageIdentity) + '_.*\.msixbundle)$'
    $bundleName = @(
        Get-Content -LiteralPath $checksumFile |
            ForEach-Object { $_.Trim() } |
            Where-Object { $_ -match $bundlePattern } |
            ForEach-Object { $Matches[2] }
    ) | Select-Object -First 1
    if (-not $bundleName) {
        Stop-Install -Code 44 -Message "SHA256SUMS-windows.txt does not name a $packageIdentity msixbundle. Download the file whose name starts with ${packageIdentity}_ and ends with .msixbundle into this folder, then run the script again. No package was installed."
    }
    $bundle = Get-Item -LiteralPath (Join-Path $packageDir $bundleName)
    if ($null -eq $bundle) {
        Stop-Install -Code 44 -Message "No $packageIdentity msixbundle named by SHA256SUMS-windows.txt was found in $packageDir."
    }

    if ($VerifyOnly) {
        Write-Host "Verified $verifiedFiles package(s). Bundle: $($bundle.Name). Checksums match, so nothing was installed." -ForegroundColor Green
        Write-Host 'Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.'
        return
    }

    # Checksums only say the bytes match this release. The recorded
    # Authenticode result still has to be a passing status from the right
    # signer, and the check itself has to be available, before any package
    # is installed. -VerifyOnly already returned above.
    Test-RecordedPackageSignature -Manifest $packageManifest -PackageDirectory $packageDir -BundleName $bundleName -ArchitectureName $architectureName -PackageIdentity $packageIdentity

    Test-MinimumWindowsBuild -PackageDirectory $packageDir

    Write-Warning 'This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.'
    Write-Host "Detected architecture: $architectureName"

    if (-not $SkipDependencies) {
        $dependencies = @(
            $verifiedNames |
                Where-Object { $_ -like '*.appx' } |
                Where-Object { $_ -like "*_${architectureName}__*" } |
                Where-Object { $_ -notlike ($packageIdentity + '_*') } |
                ForEach-Object { Get-Item -LiteralPath (Join-Path $packageDir $_) }
        )

        if ($dependencies.Count -eq 0) {
            Write-Warning "No dependency packages for architecture $architectureName were found next to this script. Download the .appx whose name contains _${architectureName}__ into this folder. If Windows later says a component is missing, install that runtime before the Muse package."
        }

        foreach ($dependency in $dependencies) {
            $parts = $dependency.BaseName -split '_'
            $dependencyName = $parts[0]
            $dependencyVersion = $null
            if ($parts.Length -gt 1) {
                $dependencyVersion = ConvertTo-DottedVersion -Text $parts[1]
            }

            $installed = Select-HighestVersion (Get-AppxPackage -Name $dependencyName -ErrorAction SilentlyContinue |
                Where-Object { $_.Architecture.ToString().ToLowerInvariant() -eq $architectureName } |
                Where-Object { [string]$_.Status -eq 'Ok' })
            $needsInstall = $true
            $installedVersion = $null
            if ($null -ne $installed) {
                $installedVersion = ConvertTo-DottedVersion -Text ([string]$installed.Version)
            }
            if ($null -ne $installedVersion -and $null -ne $dependencyVersion -and $installedVersion -ge $dependencyVersion) {
                $needsInstall = $false
            }

            if ($needsInstall) {
                if ($previewOnly) {
                    Write-Host "WhatIf: would install dependency $($dependency.Name)." -ForegroundColor DarkYellow
                } else {
                    Write-Host "Installing dependency $($dependency.Name)..." -ForegroundColor Cyan
                    Write-Host "  Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself."
                    try {
                        Add-AppxPackage -Path $dependency.FullName -ErrorAction Stop
                    } catch {
                        $reason = Hide-LocalPath -Text $_.Exception.Message
                        if ($reason -match 'PackagesInUseClosed') {
                            Stop-Install -Code 50 -Message "The runtime was not installed, so Muse was not installed either. The copy already on this PC was left unchanged. Windows could not finish because Muse is still open, or the deployment service is busy (HRESULT 0x80070005, PackagesInUseClosed). Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. Windows reported: $reason"
                        }
                        if ($reason -match 'canceled by the user|cancelled by the user|0x800704C7') {
                            Stop-Install -Code 50 -Message "The runtime was not installed, so Muse was not installed either. The copy already on this PC was left unchanged. The confirmation was canceled, so nothing was installed. Run the same command again and confirm that prompt. Do not open another window with Run as administrator. Windows reported: $reason"
                        }
                        if ($reason -match 'Access is denied|0x80070005|denied|拒绝访问|unauthorized') {
                            Stop-Install -Code 50 -Message "The runtime was not installed, so Muse was not installed either. The copy already on this PC was left unchanged. This account does not have permission to install it. An administrator has to allow an app from outside the Store, then run the same command again in this window. Do not open another window with Run as administrator. Windows reported: $reason"
                        }
                        Stop-Install -Code 50 -Message "The runtime was not installed, so Muse was not installed either. The copy already on this PC was left unchanged. If Windows says an administrator blocked it, an administrator has to allow an app from outside the Store. Otherwise run the same command again. Windows reported: $reason"
                    }
                    $registeredRuntime = Select-HighestVersion (Get-AppxPackage -Name $dependencyName -ErrorAction SilentlyContinue |
                        Where-Object { $_.Architecture.ToString().ToLowerInvariant() -eq $architectureName } |
                        Where-Object { [string]$_.Status -eq 'Ok' })
                    $registeredRuntimeVersion = $null
                    if ($null -ne $registeredRuntime) {
                        $registeredRuntimeVersion = ConvertTo-DottedVersion -Text ([string]$registeredRuntime.Version)
                    }
                    if ($null -eq $registeredRuntimeVersion -or ($null -ne $dependencyVersion -and $registeredRuntimeVersion -lt $dependencyVersion)) {
                        $runtimePackages = @(Get-AppxPackage -Name $dependencyName -ErrorAction SilentlyContinue |
                            Where-Object { $_.Architecture.ToString().ToLowerInvariant() -eq $architectureName })
                        $otherRuntime = Select-HighestVersion $runtimePackages
                        $reportedRuntimeStatus = if ($null -eq $otherRuntime) { 'not registered' } else { [string]$otherRuntime.Status }
                        Stop-Install -Code 50 -Message "The runtime was not registered for this account (Status $reportedRuntimeStatus), so Muse was not installed either. The copy already on this PC was left unchanged. Sign in with the same Windows account you used for this install, then run the same command again. If Windows says an administrator blocked it, an administrator has to allow an app from outside the Store."
                    }
                }
            } else {
                Write-Host "$dependencyName $($installed.Version) ($architectureName) is already installed. Skipping that runtime."
            }
        }
    }

    $installedMuse = Select-HighestVersion (Get-AppxPackage -Name $packageIdentity -ErrorAction SilentlyContinue |
        Where-Object { [string]$_.Status -eq 'Ok' })
    $bundleVersionPattern = '^' + [regex]::Escape($packageIdentity) + '_(\d+(?:\.\d+){1,3})_'
    $bundleVersion = $null
    if ($bundle.Name -match $bundleVersionPattern) {
        $bundleVersion = ConvertTo-DottedVersion -Text $Matches[1]
    }
    $installedMuseVersion = $null
    if ($null -ne $installedMuse) {
        $installedMuseVersion = ConvertTo-DottedVersion -Text ([string]$installedMuse.Version)
    }
    $sameInstalled = $null -ne $installedMuseVersion -and $null -ne $bundleVersion -and $installedMuseVersion -eq $bundleVersion

    if ($previewOnly) {
        if (-not $sameInstalled) {
            Write-Host "WhatIf: would install $($bundle.Name)." -ForegroundColor DarkYellow
            # -Online already stopped above, so this preview is a local folder.
            # Dropping -ReleaseTag here would install a different package later.
            $kept = @()
            if ($ReleaseTag) {
                $kept += "-ReleaseTag $ReleaseTag"
            }
            $again = 'without -WhatIf'
            if ($kept.Count -gt 0) {
                $again = 'without -WhatIf, and keep ' + ($kept -join ' ')
            }
            Write-Host "Nothing was installed. Run the same command again $again."
        } else {
            Write-Host "Muse $($installedMuse.Version) is already installed (Status Ok). Nothing changed." -ForegroundColor Green
            Write-Host 'Nothing was installed. This version is already installed, so running the same command again without -WhatIf changes nothing.'
        }
    } else {
        if ($bundle.Name -match $bundleVersionPattern) {
            if ($null -ne $installedMuseVersion -and $null -ne $bundleVersion -and $installedMuseVersion -gt $bundleVersion) {
                if ($ReleaseTag) {
                    Stop-Install -Code 51 -Message "Muse $($installedMuse.Version) is already installed. Windows will not replace it with older version $bundleVersion from -ReleaseTag $ReleaseTag. To install the latest release, run this command again without -ReleaseTag. To install this older release, remove Muse for this account first, then run the same command again with -ReleaseTag $ReleaseTag. The installed copy was left unchanged."
                }
                Stop-Install -Code 51 -Message "Muse $($installedMuse.Version) is already installed. Windows will not replace it with older version $bundleVersion. To install the latest release, run this command again without -ReleaseTag. The installed copy was left unchanged."
            }
            if ($sameInstalled) {
                # Nothing was registered again. The next line still has to name
                # the same scope a fresh install would have named.
                Write-Host "Muse $($installedMuse.Version) is already installed (Status Ok). Nothing changed." -ForegroundColor Green
                Write-InstallScope -Version $installedMuse.Version
                return
            }
        }

        Write-Host "Installing $($bundle.Name)..." -ForegroundColor Cyan
        try {
            Add-AppxPackage -Path $bundle.FullName -ErrorAction Stop
        } catch {
            $reason = Hide-LocalPath -Text $_.Exception.Message
            if ($reason -match 'PackagesInUseClosed') {
                Stop-Install -Code 52 -Message "Muse was not installed, and the copy already on this PC was left unchanged. Windows could not finish because Muse is still open, or the deployment service is busy (HRESULT 0x80070005, PackagesInUseClosed). Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. Windows reported: $reason"
            }
            if ($reason -match 'canceled by the user|cancelled by the user|0x800704C7') {
                Stop-Install -Code 52 -Message "Muse was not installed, and the copy already on this PC was left unchanged. The confirmation was canceled, so nothing was installed. Run the same command again and confirm that prompt. Do not open another window with Run as administrator. Windows reported: $reason"
            }
            if ($reason -match 'Access is denied|0x80070005|denied|拒绝访问|unauthorized') {
                Stop-Install -Code 52 -Message "Muse was not installed, and the copy already on this PC was left unchanged. This account does not have permission to install it. An administrator has to allow an app from outside the Store, then run the same command again in this window. Do not open another window with Run as administrator. Windows reported: $reason"
            }
            Stop-Install -Code 52 -Message "Muse was not installed, and the copy already on this PC was left unchanged. If Windows says an administrator blocked it, an administrator has to allow an app from outside the Store. Otherwise install the matching runtime .appx first, then run this script again. Windows reported: $reason"
        }
        $registeredPackages = @(Get-AppxPackage -Name $packageIdentity -ErrorAction SilentlyContinue)
        $registeredMuse = Select-HighestVersion ($registeredPackages | Where-Object { [string]$_.Status -eq 'Ok' })
        if ($null -eq $registeredMuse) {
            $otherMuse = Select-HighestVersion $registeredPackages
            $reportedStatus = if ($null -eq $otherMuse) { 'not registered' } else { [string]$otherMuse.Status }
            Stop-Install -Code 53 -Message "Muse was not registered for this account. Windows reported Status $reportedStatus. Sign in with the same Windows account you used for this install, then run the command again. If Windows says an administrator blocked it, an administrator has to allow an app from outside the Store."
        }
        $registeredMuseVersion = ConvertTo-DottedVersion -Text ([string]$registeredMuse.Version)
        $namedBundleVersion = $null
        if ($bundle.Name -match $bundleVersionPattern) {
            $namedBundleVersion = ConvertTo-DottedVersion -Text $Matches[1]
        }
        if ($null -ne $namedBundleVersion -and $null -ne $registeredMuseVersion -and $registeredMuseVersion -ne $namedBundleVersion) {
            if ($registeredMuseVersion -lt $namedBundleVersion) {
                Stop-Install -Code 54 -Message "Muse $($registeredMuse.Version) is still registered for this account, not $($Matches[1]) from this folder. Windows did not replace the older copy. Close Muse, then run the same command again. The registered copy was left unchanged."
            }
            Stop-Install -Code 54 -Message "Muse $($registeredMuse.Version) is registered for this account, not $($Matches[1]). The package from this folder was not the one Windows registered. Run the command again without -ReleaseTag to install the latest release. The registered copy was left unchanged."
        }
        Write-InstallScope -Version $registeredMuse.Version
    }
} finally {
    Exit-InstallLock
}

}

$mirrorParameterNames = @(
    'Architecture',
    'VerifyOnly',
    'SkipDependencies',
    'Online',
    'ReleaseTag',
    'Repository',
    'Destination',
    'WhatIf',
    'Confirm'
)
foreach ($token in @($args)) {
    if ($token -notmatch '^[-/]([^:]+)(?::.*)?$') {
        continue
    }
    $given = $Matches[1]
    if ($given -eq '?' -or $given -eq 'Help' -or $given -eq 'h') {
        continue
    }
    $exact = @($mirrorParameterNames | Where-Object { $_ -eq $given })
    if ($exact.Count -eq 1) {
        continue
    }
    $prefix = @($mirrorParameterNames | Where-Object { $_.StartsWith($given) })
    if ($prefix.Count -eq 1) {
        $next = "-$given is not a parameter of this script. The full name is -$($prefix[0]). Run the same command again with -$($prefix[0]). Nothing was downloaded and nothing was installed."
    } elseif ($prefix.Count -gt 1) {
        $listed = ($prefix | ForEach-Object { "-$_" }) -join ', '
        $next = "-$given matches more than one parameter ($listed). Run the same command again with the full name. Nothing was downloaded and nothing was installed."
    } else {
        continue
    }
    Write-Host $next -ForegroundColor Red
    $Host.SetShouldExit(19)
    exit 19
}
function Get-ScriptBlockedNextStep {
    param([string]$Reason)

    # Windows stops a .ps1 before any of this file runs when the execution
    # policy is Restricted or AllSigned. The one-line command is typed into
    # an open window, so that policy does not block it. Bypass here is only
    # the one powershell -File process. This script never calls Set-ExecutionPolicy.
    if ($Reason -match 'running scripts is disabled|execution of scripts is disabled|not digitally signed') {
        return "PowerShell refused to run this script because the execution policy blocked it. Nothing was downloaded and nothing was installed. Paste the one-line command into this window, or run this file once with powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1. Do not run Set-ExecutionPolicy, and do not turn security software off. Windows reported: $Reason"
    }
    return "PowerShell refused to run this script. Nothing was downloaded and nothing was installed. Paste the one-line command into this window and press Enter. Do not run Set-ExecutionPolicy, and do not turn security software off. Windows reported: $Reason"
}

function Test-DownloadedScriptMark {
    param([string]$Path)

    # A browser download can mark Install-Muse.ps1. Windows PowerShell 5.1
    # then asks [R] Run once before this file runs. That prompt is not an
    # execution-policy block, and it is not a reason to change the policy.
    if (-not $Path -or $Path -match '(?i)^https?://') {
        return
    }
    $mark = $Path + ':Zone.Identifier'
    $marked = $false
    if (Get-Command -Name Get-Content -ErrorAction SilentlyContinue) {
        try {
            $stream = Get-Content -LiteralPath $mark -Stream Zone.Identifier -ErrorAction Stop
            if ($stream -match 'ZoneId=3') {
                $marked = $true
            }
        } catch {
            $marked = $false
        }
    }
    if (-not $marked) {
        return
    }
    Write-Host "Windows marked the downloaded Install-Muse.ps1. At [R] Run once and [V] Never run, press R and Enter. That runs this copy once. Do not change the execution policy, and do not turn security software off. Nothing has been installed yet."
}

try {
    $outerCommandPath = $PSCommandPath
    if (-not $outerCommandPath) {
        $outerCommandPath = $MyInvocation.PSCommandPath
    }
    # irm into a scriptblock has no path. $PSScriptRoot is also empty there.
    # The file URL that fetched this body is the script, and it is not a folder
    # on this PC, so downloads still go to MuseAppMirror.
    if (-not $outerCommandPath -and $MyInvocation.MyCommand -and $MyInvocation.MyCommand.ScriptBlock) {
        $blockFile = [string]$MyInvocation.MyCommand.ScriptBlock.File
        if ($blockFile -match '(?i)^https?://') {
            $outerCommandPath = $blockFile
        }
    }
    Test-DownloadedScriptMark -Path $outerCommandPath
    Install-MuseMirror -InstallCommandPath $outerCommandPath @args
    $installExit = $LASTEXITCODE
    if ($null -eq $installExit) {
        $installExit = 0
    }
    exit $installExit
} catch [System.Management.Automation.PSSecurityException] {
    $next = Get-ScriptBlockedNextStep -Reason $_.Exception.Message
    Write-Host $next -ForegroundColor Red
    $Host.SetShouldExit(26)
    exit 26
} catch [System.Management.Automation.ParameterBindingException] {
    $failed = $_.Exception
    $name = [string]$failed.ParameterName
    $errorId = [string]$_.FullyQualifiedErrorId
    if ($errorId -like 'NamedParameterNotFound*') {
        if ($name -eq 'Help' -or $name -eq 'h') {
            $next = "-$name is not a parameter. Run the same command again with -? to list the parameters. Nothing was downloaded and nothing was installed."
        } else {
            $next = "-$name is not a parameter of this script. Run the same command again without -$name. To list the parameters, run the same command with -?. Nothing was downloaded and nothing was installed."
        }
    } elseif ($errorId -like 'MissingArgument*') {
        $next = "-$name needs a value after it. Run the same command again with a value for -$name, or drop -$name. Nothing was downloaded and nothing was installed."
    } elseif ($errorId -like 'AmbiguousParameter*') {
        $next = "-$name matches more than one parameter. Run the same command again with the full name, or run it with -? to list the parameters. Nothing was downloaded and nothing was installed."
    } elseif ($errorId -like 'ParameterAlreadyBound*') {
        $next = "-$name is already set. Run the same command again with -$name only once. Nothing was downloaded and nothing was installed."
    } elseif ($errorId -like 'ParameterArgumentValidationError*' -and $name -eq 'Architecture') {
        $next = "-Architecture only accepts auto, x64, or arm64. Run the same command again with one of those, or drop -Architecture. Nothing was downloaded and nothing was installed."
    } elseif ($errorId -like 'PositionalParameterNotFound*') {
        $next = "This script does not take a bare extra word. Run the same command again with -? and use only the names it lists. Nothing was downloaded and nothing was installed."
    } else {
        $next = "The parameters could not be read. Run the same command again with -? and use only the names it lists. Nothing was downloaded and nothing was installed."
    }
    Write-Host $next -ForegroundColor Red
    $Host.SetShouldExit(19)
    exit 19
}
