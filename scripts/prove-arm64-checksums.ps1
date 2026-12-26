# Compare every package named by SHA256SUMS-windows.txt with the file beside it.
# The current Muse release has one bundle and two runtimes. A later release can
# add another listed *_arm64__ runtime. Counting those files as exactly 3 would
# fail that install after the packages were already registered.
param(
    [Parameter(Mandatory = $true)]
    [string]$Destination
)

$ErrorActionPreference = 'Stop'
$sumsPath = Join-Path $Destination 'SHA256SUMS-windows.txt'
if (-not (Test-Path -LiteralPath $sumsPath -PathType Leaf)) {
    throw "SHA256SUMS-windows.txt was not found in $Destination"
}

$expected = @{}
foreach ($raw in Get-Content -LiteralPath $sumsPath) {
    $line = $raw.TrimEnd()
    if ($line.Length -eq 0) { continue }
    if ($line -notmatch '^([0-9a-fA-F]{64})  (\S+)$') {
        throw "Invalid checksum line in SHA256SUMS-windows.txt"
    }
    $name = $Matches[2]
    if ($expected.ContainsKey($name)) {
        throw "SHA256SUMS-windows.txt lists $name more than once"
    }
    $expected[$name] = $Matches[1]
}

$packages = @(
    Get-ChildItem -LiteralPath $Destination -File |
        Where-Object { $_.Extension -in '.msixbundle', '.appx' } |
        Sort-Object -Property Name
)
if ($packages.Count -lt 1) {
    throw "No package files were found in $Destination"
}

$seen = @{}
foreach ($package in $packages) {
    $name = $package.Name
    if (-not $expected.ContainsKey($name)) {
        throw "SHA256SUMS-windows.txt does not name $name"
    }
    $check = Get-FileHash -Algorithm SHA256 -LiteralPath $package.FullName
    if (-not $check.Hash.Equals($expected[$name], [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "SHA-256 does not match for $name"
    }
    Write-Host "OK  $name"
    $seen[$name] = $true
}

foreach ($name in @($expected.Keys | Sort-Object)) {
    if (-not $seen.ContainsKey($name)) {
        throw "SHA256SUMS-windows.txt names $name, but that package is not in $Destination"
    }
}

if ($seen.Count -ne $expected.Count) {
    throw "Checksum count $($seen.Count) does not match the list $($expected.Count)."
}
