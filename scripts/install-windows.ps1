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
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('auto', 'x64', 'arm64')]
    [string]$Architecture = 'auto',

    [switch]$VerifyOnly,

    [switch]$SkipDependencies
)

$ErrorActionPreference = 'Stop'
$previewOnly = [bool]$WhatIfPreference
$WhatIfPreference = $false

function Get-TargetArchitecture {
    param([string]$Requested)

    if ($Requested -ne 'auto') {
        return $Requested
    }

    $processorArchitecture = [string]$env:PROCESSOR_ARCHITECTURE
    $processorArchitectureWow = [string]$env:PROCESSOR_ARCHITEW6432
    if ($processorArchitecture -eq 'ARM64' -or $processorArchitectureWow -eq 'ARM64') {
        return 'arm64'
    }

    return 'x64'
}

$architectureName = Get-TargetArchitecture -Requested $Architecture
$packageDir = $PSScriptRoot
$checksumFile = Join-Path $packageDir 'SHA256SUMS-windows.txt'

if (-not (Test-Path -LiteralPath $checksumFile)) {
    throw 'SHA256SUMS-windows.txt was not found next to this script.'
}

Write-Host 'Verifying package checksums...' -ForegroundColor Cyan
$verifiedFiles = 0
foreach ($line in Get-Content -LiteralPath $checksumFile) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith('#')) {
        continue
    }
    if ($trimmed -notmatch '^([0-9a-fA-F]{64})\s{2}(.+)$') {
        throw "Invalid checksum line: $line"
    }

    $expectedHash = $Matches[1].ToLowerInvariant()
    $fileName = $Matches[2]
    $filePath = Join-Path $packageDir $fileName
    if (-not (Test-Path -LiteralPath $filePath)) {
        throw "Missing file listed in SHA256SUMS-windows.txt: $fileName"
    }

    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $filePath).Hash.ToLowerInvariant()
    if ($actualHash -ne $expectedHash) {
        throw "SHA-256 mismatch for $fileName. Expected $expectedHash, got $actualHash."
    }

    Write-Host "  OK  $fileName"
    $verifiedFiles += 1
}

$bundle = Get-ChildItem -LiteralPath $packageDir -Filter 'Facebook.Muse_*.msixbundle' -File |
    Select-Object -First 1
if ($null -eq $bundle) {
    throw "No Facebook.Muse_*.msixbundle file was found in $packageDir."
}

if ($VerifyOnly) {
    Write-Host "Verified $verifiedFiles package(s). Bundle: $($bundle.Name)" -ForegroundColor Green
    return
}

Write-Warning 'This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.'
Write-Host "Detected architecture: $architectureName"

if (-not $SkipDependencies) {
    $dependencies = @(
        Get-ChildItem -LiteralPath $packageDir -Filter '*.appx' -File |
            Where-Object { $_.Name -like "*_${architectureName}__*" } |
            Where-Object { $_.Name -notlike 'Facebook.Muse_*' }
    )

    if ($dependencies.Count -eq 0) {
        Write-Warning "No dependency packages for architecture $architectureName were found next to this script."
    }

    foreach ($dependency in $dependencies) {
        $parts = $dependency.BaseName -split '_'
        $dependencyName = $parts[0]
        $dependencyVersion = $null
        if ($parts.Length -gt 1) {
            try {
                $dependencyVersion = [version]$parts[1]
            } catch {
                $dependencyVersion = $null
            }
        }

        $installed = Get-AppxPackage -Name $dependencyName -ErrorAction SilentlyContinue |
            Where-Object { $_.Architecture.ToString().ToLowerInvariant() -eq $architectureName } |
            Sort-Object Version -Descending |
            Select-Object -First 1

        $needsInstall = $true
        if ($null -ne $installed -and $null -ne $dependencyVersion) {
            if ([version]$installed.Version -ge $dependencyVersion) {
                $needsInstall = $false
            }
        }

        if ($needsInstall) {
            if ($previewOnly) {
                Write-Host "WhatIf: would install dependency $($dependency.Name)." -ForegroundColor DarkYellow
            } else {
                Write-Host "Installing dependency $($dependency.Name)..." -ForegroundColor Cyan
                Add-AppxPackage -Path $dependency.FullName
            }
        } else {
            Write-Host "$dependencyName $($installed.Version) ($architectureName) is already installed."
        }
    }
}

if ($previewOnly) {
    Write-Host "WhatIf: would install $($bundle.Name)." -ForegroundColor DarkYellow
} else {
    Write-Host "Installing $($bundle.Name)..." -ForegroundColor Cyan
    Add-AppxPackage -Path $bundle.FullName
    Write-Host 'Muse installed. Launch it from the Start menu.' -ForegroundColor Green
}
