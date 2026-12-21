<#
  Executable-input preflight for P-10, P-11 and the v1.1.32 install runbook. This is
  RECOVERY_TOOLS_PREFLIGHT_v1131.ps1 with the 20_SRC and 30_SCRIPTS tree pins changed to the v1.1.32 audited
  commit (8b5da3cd968190de1b3a0df34d6acb0a1b73cf06, D146). 20_SRC holds the v1.1.32 code (v1.1.31 + the dashboard speed fix); 30_SCRIPTS
  differs from v1.1.31's only by three NEW measurement scripts (v1132_page_timing.py, v1132_chat_timing.py,
  v1132_speed_table.py; no existing script changed). The four pinned recovery-tool blobs and the allowed psutil
  binary are the same at that commit as at v1.1.31's f224209. The v1131 file is left unchanged. Written by the
  builder on 2026-12-01 (v1.1.32 install, D146) as a copy of the v1131 file; comment lines and the two tree
  pins differ.

  As in v1128: a tracked native module listed in $script:AllowedBinaries, at exactly its listed git
  blob, is not an import candidate. The only entry is psutil's extension, tracked since b775feb
  (2026-11-09). Any other .pyd, .pyc, .pyo or .pth, an untracked copy, or a different blob still stops.

  A matching git tree does not pin what Python imports: imports come from the working folder, ignored
  caches included, and -I -B does not stop Python reading an existing cache. So recovery tools run from
  a fresh clone holding exactly the tracked files, or, where a tool cannot leave T:, only after T: is
  shown to hold no import candidates. This script never deletes, moves or edits a candidate. A STOP
  here changes nothing in the checkout it looked at.

  Hooks (audit N4): the clone and the checkout both run with core.hooksPath set to an empty folder
  inside the marker-checked tools folder, so a hook configured globally does not fire.

  Trusted inputs, not controlled here: the Git program and any checkout filter or other executable
  setting in Git's system or global config. A filter runs only where .gitattributes names it, but a
  filter that did run could change bytes in a way git status would not show.

  Lives in 10_DOCS because 30_SCRIPTS must not change while the v1.1.32 candidate is open. Pure
  PowerShell and git, so cached Python cannot affect it. Check its git blob before running it.

  -Mode Clone -Commit <full sha>   Make a new marker-checked folder in TEMP on C:, clone the repo into
                                   <folder>\repo at that commit, and check it. Last line: the folder.
  -Mode Check -Base <folder> -Commit <full sha>
                                   Re-check an existing folder from -Mode Clone. Changes nothing.
  -Mode ScanT                      Check the T: checkout for tools that cannot run from a clone.
                                   Changes nothing.

  Exit 0 and a final OK or folder line, or "PREFLIGHT STOP: <why>" and exit 1.
#>
param(
    [ValidateSet('Clone', 'Check', 'ScanT')][string]$Mode = 'ScanT',
    [string]$Repo = 'T:\010_AITOOLS\JARVIS-ENGINE',
    [string]$Commit = '',
    [string]$Base = ''
)

$script:MarkerName = 'jarvis-recovery-tools.marker'
$script:HooksName = 'no-hooks'
$script:Trees = @('20_SRC', '30_SCRIPTS')
$script:CandidateExt = @('.pyc', '.pyo', '.pyd', '.pth')
$script:AllowedBinaries = @{ '20_SRC\psutil\_psutil_windows.pyd' = '6c73e3667ec530119122b2c8048c5b4ba5c93575' }
$script:PinnedTrees = @{ '30_SCRIPTS' = '7126c84a62aa540af52bcf963169cc9c5c05870c'; '20_SRC' = '98120a2ed6ceb996d22efd4b72dae1f7973ebf23' }
$script:PinnedBlobs = @{
    '30_SCRIPTS/rollback-jarvis.ps1'   = '58920df71bea93dea91aa752140432ae168e15de'
    '30_SCRIPTS/jarvis-deploy-lib.ps1' = '107ed35cb8e177136c0df094518bc043f5a300bd'
    '30_SCRIPTS/jarvis_release.py'     = '35a5616f67fc5fd299c8fbb62aff2512f2931700'
    '30_SCRIPTS/manager-recovery.py'   = '280d1bb9a3a0cdaabefe95eb8c64129bbb54db55'
}

function Stop-Preflight([string]$Why) { throw "PREFLIGHT STOP: $Why" }

function Test-PlainFolder {
    <# '' if -Path and every folder above it exist as plain folders (no junction or link), else why not. #>
    param([string]$Path)
    if ($Path -notmatch '^[A-Za-z]:\\') { return "not an absolute drive path ($Path)" }
    $p = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    while ($p) {
        try { $a = [System.IO.File]::GetAttributes($p) } catch { return "cannot read $p" }
        if ($a -band [System.IO.FileAttributes]::ReparsePoint) { return "$p is a junction or link" }
        if (-not ($a -band [System.IO.FileAttributes]::Directory)) { return "$p is not a folder" }
        $p = [System.IO.Path]::GetDirectoryName($p)
    }
    return ''
}

function Test-ToolsParent {
    <# '' if -Path may hold a tools clone: a plain folder on C:, not in C:\Jarvis, else why not. #>
    param([string]$Path)
    $full = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    if ($full -notlike 'C:\?*') { return "not under C:\ ($full)" }
    if ($full -ieq 'C:\Jarvis' -or $full.StartsWith('C:\Jarvis\', [StringComparison]::OrdinalIgnoreCase)) { return "inside C:\Jarvis ($full)" }
    return (Test-PlainFolder $Path)
}

function Get-ImportCandidates {
    <# Every file or folder in 20_SRC and 30_SCRIPTS that Python could load and git does not track:
       caches, native modules, .pth files and stray .py files. Walks the disk itself, so a git ignore
       rule cannot hide one. Paths are relative to -Checkout. #>
    param([string]$Checkout)
    $tracked = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    foreach ($f in @(& git -C $Checkout -c core.quotePath=false ls-files -- $script:Trees)) { $null = $tracked.Add(($f -replace '/', '\')) }
    if ($LASTEXITCODE -ne 0) { Stop-Preflight "git ls-files failed in $Checkout" }
    $root = [System.IO.Path]::GetFullPath($Checkout).TrimEnd('\')
    $found = New-Object System.Collections.ArrayList
    foreach ($t in $script:Trees) {
        foreach ($item in @(Get-ChildItem -LiteralPath (Join-Path $root $t) -Recurse -Force -ErrorAction Stop)) {
            $rel = $item.FullName.Substring($root.Length + 1)
            if ($item.PSIsContainer) {
                if ($item.Name -ieq '__pycache__') { $null = $found.Add("$rel\") }
                continue
            }
            $ext = $item.Extension.ToLowerInvariant()
            if ($ext -eq '.pyd' -and $tracked.Contains($rel) -and $script:AllowedBinaries.ContainsKey($rel)) {
                $blob = "$(& git -C $Checkout hash-object -- $rel)".Trim()
                if ($LASTEXITCODE -ne 0) { Stop-Preflight "git hash-object failed for $rel" }
                if ($blob -ceq $script:AllowedBinaries[$rel]) { continue }
            }
            if ($script:CandidateExt -contains $ext -or $rel -match '(^|\\)__pycache__\\') { $null = $found.Add($rel) }
            elseif ($ext -eq '.py' -and -not $tracked.Contains($rel)) { $null = $found.Add($rel) }
        }
    }
    return @($found)
}

function Get-GitLeftovers {
    <# Every ignored or untracked entry git reports in 20_SRC and 30_SCRIPTS, and every tracked change. #>
    param([string]$Checkout)
    $env:GIT_OPTIONAL_LOCKS = '0'
    $out = @(& git -C $Checkout status --porcelain --ignored --untracked-files=all -- $script:Trees)
    if ($LASTEXITCODE -ne 0) { Stop-Preflight "git status failed in $Checkout" }
    return $out
}

function Assert-Pins {
    <# The frozen tool trees and blobs at HEAD, and the blob of each working file. #>
    param([string]$Checkout)
    foreach ($t in $script:PinnedTrees.Keys) {
        $have = "$(& git -C $Checkout rev-parse "HEAD:$t")".Trim()
        if ($have -ne $script:PinnedTrees[$t]) { Stop-Preflight "$t tree is $have, pinned $($script:PinnedTrees[$t])" }
    }
    foreach ($f in $script:PinnedBlobs.Keys) {
        $have = "$(& git -C $Checkout hash-object -- ($f -replace '/', '\'))".Trim()
        if ($have -ne $script:PinnedBlobs[$f]) { Stop-Preflight "$f is $have, pinned $($script:PinnedBlobs[$f])" }
    }
}

function Assert-NoCandidates {
    param([string]$Checkout)
    $c = @(Get-ImportCandidates $Checkout)
    $g = @(Get-GitLeftovers $Checkout)
    if ($c.Count -or $g.Count) {
        foreach ($x in @($c | Select-Object -First 20)) { Write-Output "  candidate: $x" }
        foreach ($x in @($g | Select-Object -First 20)) { Write-Output "  git: $x" }
        Stop-Preflight "$($c.Count) import candidates and $($g.Count) git entries in $Checkout. Nothing was changed. Clearing them needs a separate CJ authorization."
    }
}

function Assert-ExactClone {
    <# -Clone is at -Commit and holds exactly the tracked files, unchanged, with no link anywhere. #>
    param([string]$Clone, [string]$Commit)
    $head = "$(& git -C $Clone rev-parse HEAD)".Trim()
    if ($head -ne $Commit) { Stop-Preflight "the clone is at $head, not $Commit" }
    if (@(& git -C $Clone status --porcelain --ignored --untracked-files=all).Count) { Stop-Preflight 'the clone holds changed, untracked or ignored files' }
    $root = [System.IO.Path]::GetFullPath($Clone).TrimEnd('\')
    $want = @(& git -C $Clone -c core.quotePath=false ls-files | ForEach-Object { $_ -replace '/', '\' } | Sort-Object)
    $gitDir = "$root\.git"
    $items = @(Get-ChildItem -LiteralPath $root -Recurse -Force -ErrorAction Stop |
        Where-Object { $_.FullName -ne $gitDir -and -not $_.FullName.StartsWith("$gitDir\", [StringComparison]::OrdinalIgnoreCase) })
    if (@($items | Where-Object { $_.Attributes -band [System.IO.FileAttributes]::ReparsePoint }).Count) { Stop-Preflight 'the clone holds a junction or link' }
    $have = @($items | Where-Object { -not $_.PSIsContainer } | ForEach-Object { $_.FullName.Substring($root.Length + 1) } | Sort-Object)
    if (Compare-Object $want $have) { Stop-Preflight 'the clone does not hold exactly the tracked files' }
    Assert-NoCandidates $Clone
    Assert-Pins $Clone
}

function Assert-Marker {
    <# -Folder is the one this script made: the marker is there and names -Commit. #>
    param([string]$Folder, [string]$Commit)
    $m = Join-Path $Folder $script:MarkerName
    if (-not (Test-Path -LiteralPath $m -PathType Leaf)) { Stop-Preflight "no marker in $Folder" }
    $line = @(Get-Content -LiteralPath $m -ErrorAction Stop)[0]
    if ($line -notmatch "^commit=$Commit id=[0-9a-f]{32}$") { Stop-Preflight "the marker in $Folder does not name commit $Commit" }
}

function Get-EmptyHooks {
    <# The folder git is told to use for hooks: in a marker-checked -Folder, plain, and empty. Returns its path. #>
    param([string]$Folder, [string]$Commit)
    Assert-Marker $Folder $Commit
    $hooks = Join-Path $Folder $script:HooksName
    $why = Test-PlainFolder $hooks
    if ($why) { Stop-Preflight $why }
    if (@(Get-ChildItem -LiteralPath $hooks -Force -ErrorAction Stop).Count) { Stop-Preflight "$hooks is not empty" }
    return $hooks
}

function New-ToolsClone {
    <# A new folder under -Parent holding the marker and <folder>\repo at -Commit. Returns the folder. #>
    param([string]$Parent, [string]$Repo, [string]$Commit)
    $id = [guid]::NewGuid().ToString('N')
    $folder = Join-Path $Parent ('jx-recovery-tools-' + $id.Substring(0, 12))
    if (Test-Path -LiteralPath $folder) { Stop-Preflight "$folder already exists" }
    $null = New-Item -ItemType Directory -Path $folder -ErrorAction Stop
    Set-Content -LiteralPath (Join-Path $folder $script:MarkerName) -Value "commit=$Commit id=$id" -Encoding ASCII -ErrorAction Stop
    $null = New-Item -ItemType Directory -Path (Join-Path $folder $script:HooksName) -ErrorAction Stop
    $clone = Join-Path $folder 'repo'
    $hooks = Get-EmptyHooks $folder $Commit
    & git -c "core.hooksPath=$hooks" clone -q --no-hardlinks --no-checkout --template= --config core.autocrlf=false -- $Repo $clone
    if ($LASTEXITCODE -ne 0) { Stop-Preflight "git clone failed ($LASTEXITCODE)" }
    $hooks = Get-EmptyHooks $folder $Commit
    & git -C $clone -c "core.hooksPath=$hooks" -c advice.detachedHead=false checkout -q --detach $Commit
    if ($LASTEXITCODE -ne 0) { Stop-Preflight "commit $Commit could not be checked out" }
    return $folder
}

function Invoke-Preflight {
    if ($Mode -ne 'ScanT' -and $Commit -notmatch '^[0-9a-f]{40}$') { Stop-Preflight 'a full 40-character -Commit is required' }
    if ($Mode -eq 'ScanT') {
        $label = (Get-Volume -DriveLetter ([System.IO.Path]::GetFullPath($Repo).Substring(0, 1)) -ErrorAction Stop).FileSystemLabel
        if ($label -cne 'AITOOLS') { Stop-Preflight "the repo is not on the AITOOLS drive (label '$label')" }
        Assert-Pins $Repo
        Assert-NoCandidates $Repo
        return "OK: no import candidates in $Repo"
    }
    if ($Mode -eq 'Clone') {
        $parent = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\')
        $why = Test-ToolsParent $parent
        if ($why) { Stop-Preflight "TEMP cannot hold the tools clone: $why" }
        $Base = New-ToolsClone -Parent $parent -Repo $Repo -Commit $Commit
    } else {
        $why = Test-ToolsParent (Split-Path -Parent ([System.IO.Path]::GetFullPath($Base).TrimEnd('\')))
        if ($why) { Stop-Preflight "the tools folder is not in a safe place: $why" }
    }
    $why = Test-PlainFolder $Base
    if ($why) { Stop-Preflight $why }
    $null = Get-EmptyHooks $Base $Commit
    Assert-ExactClone (Join-Path $Base 'repo') $Commit
    return $Base
}

# Dot-sourcing defines the functions only (the 70_LOGS test harness does this).
if ($MyInvocation.InvocationName -ne '.') {
    try {
        Invoke-Preflight
        exit 0
    } catch {
        $m = $_.Exception.Message
        if ($m -notlike 'PREFLIGHT STOP:*') { $m = "PREFLIGHT STOP: $m" }
        Write-Output $m
        exit 1
    }
}
