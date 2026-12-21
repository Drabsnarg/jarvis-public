<#
  Tests for the venv destination guard in 30_SCRIPTS\setup-dev-venv.ps1 (audit S2-4). Pester-free:
    powershell -NoProfile -ExecutionPolicy Bypass -File 40_TESTS\test_setup_dev_venv.ps1
  Prints one line per check and "RESULT: PASS" or "RESULT: FAIL"; exit code 0 or 1.

  The script is NEVER run: only its function definitions are taken from its parse tree and loaded.
  Paths are disposable folders under %TEMP% on C:, removed at the end. Real junctions are made only
  inside that folder and only point inside it; they are removed with "cmd /c rmdir" (which removes
  the link, never its target) before the folder is deleted. The AITOOLS volume is always a fake
  answer from an injected resolver: nothing here points at, asks to write to, or links to T:.
  The real resolver is used read-only (volume and path questions about the temp folder and C:\).
#>
$ErrorActionPreference = 'Stop'
$script:pass = 0
$script:fail = 0

function Check([string]$Name, [bool]$Condition, [string]$Detail = '') {
    if ($Condition) { $script:pass++; Write-Output ("ok    {0}" -f $Name) }
    else { $script:fail++; Write-Output ("FAIL  {0} {1}" -f $Name, $Detail) }
}

function Refused([string]$Name, $Why, [string]$Word) {
    Check $Name ([bool]$Why -and ([string]$Why).Contains($Word)) ("got: '{0}'" -f $Why)
}

$target = Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\setup-dev-venv.ps1'
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($target, [ref]$tokens, [ref]$errors)
if ($errors.Count) { Write-Output 'FAIL  the script does not parse'; Write-Output 'RESULT: FAIL'; exit 1 }
$text = Get-Content -LiteralPath $target -Raw

# --- static: the destination is fixed, and checked before anything runs from it
$params = @($ast.ParamBlock.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath })
Check 'no free VenvDir parameter' (-not ($params -contains 'VenvDir')) ("params: {0}" -f ($params -join ','))
Check 'the approved path is a constant' ($text -match "(?m)^\`$ApprovedVenvDir = 'C:\\JarvisDev\\venv'\s*$")
$iMain = $text.IndexOf('# ---- main')
Check 'the script marks where its main part starts' ($iMain -ge 0)
$body = if ($iMain -ge 0) { $text.Substring($iMain) } else { '' }
$iPath = $body.IndexOf('Test-JarvisVenvPath -Path $ApprovedVenvDir')
$iVenv = $body.IndexOf('& $Python -m venv')
$iPy = $body.IndexOf('Test-JarvisVenvPython -VenvDir $ApprovedVenvDir')
$iRun = $body.IndexOf('& $venvPython')
Check 'destination checked before the venv is created' ($iPath -ge 0 -and $iVenv -gt $iPath)
Check 'the venv python is validated before it is run' ($iPy -ge 0 -and $iRun -gt $iPy)

# --- load only the function definitions (the script body never runs)
$funcs = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)
foreach ($f in $funcs) { . ([ScriptBlock]::Create($f.Extent.Text)) }
$have = (Get-Command Test-JarvisVenvPath -ErrorAction SilentlyContinue) -and
        (Get-Command Test-JarvisVenvPython -ErrorAction SilentlyContinue) -and
        (Get-Command New-JarvisVenvResolver -ErrorAction SilentlyContinue)
Check 'guard functions exist' ([bool]$have)
if (-not $have) { Write-Output ('RESULT: FAIL ({0} passed, {1} failed)' -f $script:pass, $script:fail); exit 1 }

$real = New-JarvisVenvResolver
$tmp = [System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), 'jx-venvtest-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
[void][System.IO.Directory]::CreateDirectory($tmp)
$links = New-Object System.Collections.Generic.List[string]

function New-TestJunction([string]$Link, [string]$To) {
    cmd /c mklink /J "$Link" "$To" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "mklink failed for $Link" }
    $links.Add($Link)
}
function Remove-TestJunction([string]$Link) {
    cmd /c rmdir "$Link" | Out-Null
    [void]$links.Remove($Link)
}
function With([hashtable]$Changes) {
    $r = @{}; foreach ($k in $real.Keys) { $r[$k] = $real[$k] }
    foreach ($k in $Changes.Keys) { $r[$k] = $Changes[$k] }
    return $r
}

try {
    $long = & $real.FinalPath $tmp  # the temp folder with 8.3 short names expanded
    $dev = [System.IO.Path]::Combine($long, 'JarvisDev')
    $approved = [System.IO.Path]::Combine($dev, 'venv')
    $aitools = [pscustomobject]@{ Guid = '\\?\Volume{000000a1-0000-0000-0000-000000000000}\'; Serial = '41377'; Label = 'AITOOLS' }

    # --- the approved path itself, absent, on the real C: volume: allowed
    Check 'absent approved path on C: passes' ($null -eq (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $real))
    Check 'trailing slash and case are the same path' ($null -eq (Test-JarvisVenvPath -Path ($approved.ToUpper() + '\') -Approved $approved -Resolver $real))

    # --- only exactly the approved path
    foreach ($p in @("$long\Other\venv", "$approved-2", "$dev", 'D:\JarvisDev\venv', 'JarvisDev\venv', '\\server\share\venv',
                     '\\?\C:\JarvisDev\venv', "$approved`:stream", '', "$long\JarvisDev\x\..\venv2")) {
        Refused ("only the approved path: '{0}'" -f $p) (Test-JarvisVenvPath -Path $p -Approved $approved -Resolver $real) ''
    }
    Refused 'a different path names the approved one' (Test-JarvisVenvPath -Path "$long\Other\venv" -Approved $approved -Resolver $real) 'only'

    # --- a parent junction (the audit's case, kept inside temp)
    $elsewhere = [System.IO.Path]::Combine($long, 'elsewhere')
    [void][System.IO.Directory]::CreateDirectory($elsewhere)
    New-TestJunction $dev $elsewhere
    Refused 'parent junction refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $real) 'link or junction'
    Refused 'parent junction refused for the python check too' (Test-JarvisVenvPython -VenvDir $approved -Approved $approved -Resolver $real) 'link or junction'
    Remove-TestJunction $dev
    Check 'junction target untouched' (@([System.IO.Directory]::GetFileSystemEntries($elsewhere)).Count -eq 0)

    # --- the destination itself a junction
    [void][System.IO.Directory]::CreateDirectory($dev)
    New-TestJunction $approved $elsewhere
    Refused 'destination junction refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $real) 'link or junction'
    Remove-TestJunction $approved

    # --- a file in the way
    [System.IO.File]::WriteAllText($approved, 'x')
    Refused 'a file where the folder goes is refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $real) 'not a folder'
    [System.IO.File]::Delete($approved)

    # --- a redirect only the final-path check sees
    $redirect = With @{ FinalPath = { param($p) 'T:\010_AITOOLS\fake' } }
    Refused 'redirect seen by the final path refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $redirect) 'resolves elsewhere'

    # --- volume identity, fail closed (fake answers only)
    $onT = With @{ VolumeOf = { param($p) [pscustomobject]@{ Guid = '\\?\Volume{000000a1-0000-0000-0000-000000000000}\'; Serial = '41377'; Label = 'renamed' } };
                   AitoolsVolumes = { , @($aitools) } }
    Refused 'AITOOLS volume by identity, any label or letter' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $onT) 'AITOOLS'
    $serialOnly = With @{ VolumeOf = { param($p) [pscustomobject]@{ Guid = '\\?\Volume{0000000c-1}\'; Serial = '41377'; Label = 'Windows' } };
                          AitoolsVolumes = { , @($aitools) } }
    Refused 'AITOOLS serial alone refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $serialOnly) 'AITOOLS'
    $labelled = With @{ VolumeOf = { param($p) [pscustomobject]@{ Guid = '\\?\Volume{0000000c-2}\'; Serial = '7'; Label = 'AITOOLS' } } }
    Refused 'a volume labelled AITOOLS refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $labelled) 'AITOOLS'
    $unknown = With @{ VolumeOf = { param($p) $null } }
    Refused 'unknown volume refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $unknown) 'cannot be identified'
    $noLabel = With @{ VolumeOf = { param($p) [pscustomobject]@{ Guid = '\\?\Volume{0000000c-3}\'; Serial = '7'; Label = $null } } }
    Refused 'unreadable label (null) refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $noLabel) 'cannot be identified'
    $otherVol = With @{ VolumeOf = { param($p) if ($p.Length -le 3) { [pscustomobject]@{ Guid = 'g-root'; Serial = '1'; Label = 'Windows' } }
                                               else { [pscustomobject]@{ Guid = 'g-other'; Serial = '2'; Label = 'Data' } } } }
    Refused 'a different volume from C:\ refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $otherVol) 'same volume'
    $listFails = With @{ AitoolsVolumes = { throw 'listing volumes stopped early (Windows error 5)' } }
    Refused 'volume list error refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $listFails) 'could not be read'
    $listNull = With @{ AitoolsVolumes = { $null } }
    Refused 'volume list null refused' (Test-JarvisVenvPath -Path $approved -Approved $approved -Resolver $listNull) 'could not be read'

    # --- an existing environment's python
    $scripts = [System.IO.Path]::Combine($approved, 'Scripts')
    Refused 'no python yet is reported' (Test-JarvisVenvPython -VenvDir $approved -Approved $approved -Resolver $real) 'does not exist'
    [void][System.IO.Directory]::CreateDirectory($scripts)
    [System.IO.File]::WriteAllText([System.IO.Path]::Combine($scripts, 'python.exe'), '')
    Check 'python at the approved path passes' ($null -eq (Test-JarvisVenvPython -VenvDir $approved -Approved $approved -Resolver $real))
    $pyElsewhere = With @{ FinalPath = { param($p) if ($p -like '*python.exe') { 'T:\010_AITOOLS\fake\python.exe' } else { & $real.FinalPath $p } } }
    Refused 'python resolving elsewhere refused' (Test-JarvisVenvPython -VenvDir $approved -Approved $approved -Resolver $pyElsewhere) 'resolves elsewhere'
    Refused 'python check with another venv path refused' (Test-JarvisVenvPython -VenvDir "$long\Other\venv" -Approved $approved -Resolver $real) 'only'
    [System.IO.Directory]::Delete($scripts, $true)
    $pyTarget = [System.IO.Path]::Combine($long, 'pyelsewhere')
    [void][System.IO.Directory]::CreateDirectory($pyTarget)
    [System.IO.File]::WriteAllText([System.IO.Path]::Combine($pyTarget, 'python.exe'), '')
    New-TestJunction $scripts $pyTarget
    Refused 'Scripts junction refused' (Test-JarvisVenvPython -VenvDir $approved -Approved $approved -Resolver $real) 'link or junction'
    Remove-TestJunction $scripts
}
finally {
    foreach ($l in @($links)) { cmd /c rmdir "$l" | Out-Null }
    $left = @(Get-ChildItem -LiteralPath $tmp -Recurse -Force -Attributes ReparsePoint -ErrorAction SilentlyContinue)
    if ($left.Count -eq 0) { [System.IO.Directory]::Delete($tmp, $true) }
    else { Write-Output ("FAIL  links left in {0}; not deleted" -f $tmp); $script:fail++ }
}
Check 'temp fixture removed' (-not (Test-Path -LiteralPath $tmp))

if ($script:fail -eq 0) { Write-Output ('RESULT: PASS ({0} checks)' -f $script:pass); exit 0 }
Write-Output ('RESULT: FAIL ({0} passed, {1} failed)' -f $script:pass, $script:fail)
exit 1
