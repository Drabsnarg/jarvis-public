param(
    [string]$WheelDirectory = (Join-Path (Split-Path $PSScriptRoot -Parent) '70_LOGS\gmail_wheels'),
    [string]$Output = (Join-Path $PSScriptRoot 'requirements-gmail-triage-win-py312.lock')
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Split-Path $PSScriptRoot -Parent)).Path
$wheelRoot = (Resolve-Path -LiteralPath $WheelDirectory).Path
if (-not $wheelRoot.StartsWith((Join-Path $repo '70_LOGS'), [StringComparison]::OrdinalIgnoreCase)) { throw 'Wheel folder must be under 70_LOGS' }
if (-not $Output.StartsWith((Join-Path $repo '30_SCRIPTS'), [StringComparison]::OrdinalIgnoreCase)) { throw 'Lock must be under 30_SCRIPTS' }
$rows = @('# Optional Gmail triage client; Windows CPython 3.12 wheel lock.', '# Install only in an isolated development environment with --require-hashes.', '# Source: PyPI official Google client and resolved transitive wheels, 2026-11-08.')
$wheels = @(Get-ChildItem -LiteralPath $wheelRoot -File -Filter '*.whl' | Sort-Object Name)
if ($wheels.Count -lt 4) { throw 'Incomplete wheel set' }
foreach ($wheel in $wheels) {
    if ($wheel.BaseName -notmatch '^(.+?)-([0-9][^-]*)-') { throw "Unexpected wheel name: $($wheel.Name)" }
    $package = $Matches[1].Replace('_','-')
    $version = $Matches[2]
    $hash = (Get-FileHash -LiteralPath $wheel.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $rows += "$package==$version --hash=sha256:$hash"
}
[System.IO.File]::WriteAllLines($Output, $rows, (New-Object System.Text.UTF8Encoding($false)))
Write-Output "Wrote $($wheels.Count) pinned wheel hashes to $Output"
