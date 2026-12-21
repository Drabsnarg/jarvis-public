<#
  Clears Python's rebuilt caches from the T: checkout. This is the clearing half of the clear-and-scan
  step in 10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md, authorized by CJ on 2026-11-05 as a runbook step,
  not a one-off. RECOVERY_TOOLS_PREFLIGHT.ps1 -Mode ScanT must run straight after it: that scan, not
  this script, decides whether the step may go on.

  It deletes one thing only: a file in a __pycache__ folder under 20_SRC or 30_SCRIPTS whose name maps
  to a tracked .py source in that folder's parent, as <module>.cpython-<ver>.pyc or
  <module>.cpython-<ver>.opt-<n>.pyc. It then removes the emptied __pycache__ folder, non-recursively.

  Before anything is deleted (audit N1):
  - Every path component, from the drive root through the repo to both tree roots, must be a plain
    folder. A junction or link anywhere on that path is a stop.
  - The whole plan is built and checked. An orphan, a misnamed file, a non-.pyc, a nested folder, a
    reparse point or a tracked file stops the run with nothing deleted.
  Immediately before each deletion the path is checked again: still inside a tree, in a __pycache__,
  with every folder above it plain. That second check can stop a run part-way, and the stop message
  says how many files had gone.

  Any other candidate (a loose .pyc, a .pyd, a .pth, a stray .py) is left for the scan to stop on:
  clearing those is not authorized. 40_TESTS and 70_LOGS are never touched.

  Limit: the rule reads names, not contents. A file with a correct cache name beside a tracked source
  is treated as a rebuilt cache without its bytes being examined. A change between the last check and
  the deletion is the remaining race, which the runbook's exclusive window covers.

  Lives in 10_DOCS because 30_SCRIPTS must not change while the v1.1.7 candidate is open. Pure
  PowerShell and git, so cached Python cannot affect it. Check its git blob before running it.

  -ListOnly   Run every check and print what would be cleared. Changes nothing.

  Exit 0 and a final "CLEARED:" or "WOULD CLEAR:" line, or "CLEAR STOP: <why>" and exit 1.
#>
param(
    [string]$Repo = 'T:\010_AITOOLS\JARVIS-ENGINE',
    [switch]$ListOnly
)

$script:Trees = @('20_SRC', '30_SCRIPTS')
$script:CacheName = '^(?<module>.+)\.cpython-\d+(\.opt-\d+)?\.pyc$'

function Stop-Clear {
    param([string]$Why)
    throw "CLEAR STOP: $Why"
}

function Test-Reparse {
    param($Item)
    return [bool]($Item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
}

function Test-PlainDir {
    <# '' if -Path and every folder above it, up to the drive root, are plain folders, else why not. #>
    param([string]$Path)
    $p = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    while ($p) {
        try { $a = [System.IO.File]::GetAttributes($p) } catch { return "cannot read $p" }
        if ($a -band [System.IO.FileAttributes]::ReparsePoint) { return "$p is a junction or link" }
        if (-not ($a -band [System.IO.FileAttributes]::Directory)) { return "$p is not a folder" }
        $p = [System.IO.Path]::GetDirectoryName($p)
    }
    return ''
}

function Assert-Checkout {
    <# The repo must be a plain folder path and a git top level on the drive labeled exactly AITOOLS.
       Returns its full path. #>
    param([string]$Path)
    $root = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    $label = (Get-Volume -DriveLetter $root.Substring(0, 1) -ErrorAction Stop).FileSystemLabel
    if ($label -cne 'AITOOLS') { Stop-Clear "the repo is not on the AITOOLS drive (label '$label')" }
    $why = Test-PlainDir $root
    if ($why) { Stop-Clear $why }
    $top = & git -C $root rev-parse --show-toplevel
    if ($LASTEXITCODE -ne 0) { Stop-Clear "$root is not a git checkout" }
    if ([System.IO.Path]::GetFullPath($top).TrimEnd('\') -ine $root) { Stop-Clear "$root is not the top of its git checkout" }
    return $root
}

function Assert-TreeRoots {
    <# Both tree roots exist as plain folders inside the checkout, before any walk starts. #>
    param([string]$Root)
    foreach ($t in $script:Trees) {
        $start = Join-Path $Root $t
        if (-not (Test-Path -LiteralPath $start -PathType Container)) { Stop-Clear "$start is missing" }
        $why = Test-PlainDir $start
        if ($why) { Stop-Clear $why }
    }
}

function Get-TrackedFiles {
    <# The tracked files in the trees, as git spells them. A tracked file in a __pycache__ is not a
       rebuilt cache, so that is a stop. #>
    param([string]$Root)
    $set = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::Ordinal)
    foreach ($f in @(& git -C $Root -c core.quotePath=false ls-files -- $script:Trees)) { $null = $set.Add($f) }
    if ($LASTEXITCODE -ne 0) { Stop-Clear "git ls-files failed in $Root" }
    $hit = @($set | Where-Object { $_ -match '(^|/)__pycache__/' })
    if ($hit.Count -gt 0) { Stop-Clear "git tracks a file in a __pycache__ folder: $($hit[0])" }
    return , $set
}

function Get-CacheFolders {
    <# Every __pycache__ under the trees. Walks by hand, so it never enters a reparse point: any reparse
       point at all is a stop, because a junction could lead outside the checkout. #>
    param([string]$Root)
    $found = New-Object System.Collections.ArrayList
    foreach ($t in $script:Trees) {
        $stack = New-Object System.Collections.Stack
        $stack.Push((Join-Path $Root $t))
        while ($stack.Count -gt 0) {
            foreach ($item in @(Get-ChildItem -LiteralPath $stack.Pop() -Force -ErrorAction Stop)) {
                if (Test-Reparse $item) { Stop-Clear "reparse point in the tree: $($item.FullName)" }
                if (-not $item.PSIsContainer) { continue }
                if ($item.Name -ieq '__pycache__') { $null = $found.Add($item.FullName) } else { $stack.Push($item.FullName) }
            }
        }
    }
    return @($found)
}

function Get-CacheFiles {
    <# The files in one __pycache__. Each must be a plain file whose name maps to a tracked source in
       the folder's parent. Anything else is a stop. #>
    param([string]$Folder, [string]$Root, $Tracked)
    $parent = ((Split-Path -Parent $Folder).Substring($Root.Length + 1)) -replace '\\', '/'
    $files = New-Object System.Collections.ArrayList
    foreach ($item in @(Get-ChildItem -LiteralPath $Folder -Force -ErrorAction Stop)) {
        if ($item.PSIsContainer -or (Test-Reparse $item)) { Stop-Clear "not a plain file: $($item.FullName)" }
        if ($item.Name -cnotmatch $script:CacheName) { Stop-Clear "not a cache file name: $($item.FullName)" }
        $source = "$parent/$($Matches['module']).py"
        if (-not $Tracked.Contains($source)) { Stop-Clear "orphan cache, no tracked source $($source): $($item.FullName)" }
        $null = $files.Add($item.FullName)
    }
    return @($files)
}

function Get-ClearPlan {
    <# Every check that can stop the run with nothing deleted. Returns the folders, their files and a count. #>
    param([string]$Root)
    Assert-TreeRoots $Root
    $tracked = Get-TrackedFiles $Root
    $folders = @(Get-CacheFolders $Root)
    $plan = @{}
    $count = 0
    foreach ($f in $folders) {
        $plan[$f] = @(Get-CacheFiles $f $Root $tracked)
        $count += $plan[$f].Count
    }
    return @{ Folders = $folders; Files = $plan; Count = $count }
}

function Assert-StillInside {
    <# Containment again, immediately before a deletion. -Path is a file in a __pycache__, or with
       -Folder the __pycache__ itself. #>
    param([string]$Path, [string]$Root, [switch]$Folder)
    $full = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    $cache = if ($Folder) { $full } else { Split-Path -Parent $full }
    if ((Split-Path -Leaf $cache) -ine '__pycache__') { Stop-Clear "not in a __pycache__ folder: $full" }
    $inside = @($script:Trees | Where-Object { $cache.StartsWith("$Root\$_\", [StringComparison]::OrdinalIgnoreCase) })
    if ($inside.Count -ne 1) { Stop-Clear "outside 20_SRC and 30_SCRIPTS: $full" }
    $why = Test-PlainDir $cache
    if ($why) { Stop-Clear $why }
    if (-not $Folder) {
        try { $a = [System.IO.File]::GetAttributes($full) } catch { Stop-Clear "cannot read $full" }
        if ($a -band ([System.IO.FileAttributes]::ReparsePoint -bor [System.IO.FileAttributes]::Directory)) { Stop-Clear "not a plain file: $full" }
    }
}

function Invoke-ClearPlan {
    <# Deletes the plan's files, then its emptied folders, re-checking before each deletion. #>
    param([string]$Root, $Plan)
    $done = 0
    try {
        foreach ($f in $Plan.Folders) {
            foreach ($file in $Plan.Files[$f]) {
                Assert-StillInside $file $Root
                Remove-Item -LiteralPath $file -Force -ErrorAction Stop
                $done++
            }
            Assert-StillInside $f $Root -Folder
            [System.IO.Directory]::Delete($f, $false)
        }
    } catch {
        $m = $_.Exception.Message -replace '^CLEAR STOP: ', ''
        Stop-Clear "$m ($done of $($Plan.Count) files were deleted before this stop)"
    }
}

function Invoke-Clear {
    $root = Assert-Checkout $Repo
    $plan = Get-ClearPlan $root
    $summary = "$($plan.Count) .pyc files in $($plan.Folders.Count) __pycache__ folders under 20_SRC and 30_SCRIPTS"
    if ($ListOnly) {
        foreach ($f in $plan.Folders) { "$($plan.Files[$f].Count)  $($f.Substring($root.Length + 1))" }
        return "WOULD CLEAR: $summary. Nothing was changed."
    }
    Invoke-ClearPlan $root $plan
    $left = @(Get-CacheFolders $root)
    if ($left.Count -gt 0) { Stop-Clear "$($left.Count) __pycache__ folders are still there after clearing" }
    return "CLEARED: $summary"
}

# Dot-sourcing defines the functions only (the 70_LOGS test harness does this).
if ($MyInvocation.InvocationName -ne '.') {
    try {
        Invoke-Clear
        exit 0
    } catch {
        $m = $_.Exception.Message
        if ($m -notlike 'CLEAR STOP:*') { $m = "CLEAR STOP: $m" }
        Write-Output $m
        exit 1
    }
}
