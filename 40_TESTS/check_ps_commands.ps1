<#
  A108-01: every command a shipped .ps1 calls must exist. Run by test_ps_commands.py in Windows
  PowerShell 5.1 and PowerShell 7. For each file in -Files: parse it with the PowerShell AST, follow its
  dot-sourced files ('. (Join-Path $PSScriptRoot ''x.ps1'')' and the like, resolved statically), and
  check that every command name resolves to a function defined in that file or a dot-sourced one, a
  cmdlet / alias / module function of this PowerShell, or a known external program. A call through
  a variable (& $x) has no static name and is not checked. Reads only; runs none of the files.
  Prints "UNRESOLVED <file>:<line> <name>" per miss and "RESULT: PASS|FAIL (<n> files, <m> calls)".
#>
# -Files and -Known are '|'-separated (powershell -File cannot pass an array).
param([Parameter(Mandatory = $true)][string]$Files, [string]$Known = '')
$File = @($Files -split '\|' | Where-Object { $_ })

$script:asts = @{}
function Get-A108Ast([string]$path) {
    if (-not $script:asts.ContainsKey($path)) {
        $tokens = $null; $errors = $null
        $ast = [System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
        if ($errors.Count) { throw "parse error in ${path}: $($errors[0].Message) (line $($errors[0].Extent.StartLineNumber))" }
        $script:asts[$path] = $ast
    }
    return $script:asts[$path]
}

function Resolve-A108DotSource($cmd, [string]$dir) {
    <# The file a dot-source names, from the string literals in its expression joined as path parts. #>
    $parts = @($cmd.CommandElements[0].FindAll({ param($n) $n -is [System.Management.Automation.Language.StringConstantExpressionAst] }, $true) |
        ForEach-Object { $_.Value } | Where-Object { $_ -like '*.ps1' })
    if ($parts.Count -ne 1) { throw "cannot resolve the dot-source at line $($cmd.Extent.StartLineNumber): $($cmd.Extent.Text)" }
    $base = $dir
    if ($cmd.CommandElements[0].Extent.Text -match 'Split-Path -Parent \$PSScriptRoot') { $base = Split-Path -Parent $dir }
    $p = [System.IO.Path]::GetFullPath((Join-Path $base $parts[0]))
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "the dot-sourced file is missing: $p" }
    return $p
}

function Get-A108Closure([string]$path, [hashtable]$seen) {
    <# This file and every file it dot-sources, recursively. #>
    if ($seen.ContainsKey($path)) { return }
    $seen[$path] = $true
    $ast = Get-A108Ast $path
    $dots = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] -and
        $n.InvocationOperator -eq [System.Management.Automation.Language.TokenKind]::Dot }, $true)
    foreach ($d in $dots) { Get-A108Closure (Resolve-A108DotSource $d (Split-Path -Parent $path)) $seen }
}

$knownSet = @{}
foreach ($k in @($Known -split '\|' | Where-Object { $_ })) { $knownSet[$k.ToLowerInvariant()] = $true }
$misses = 0; $calls = 0
# A library (jarvis-install-lib.ps1, for one) uses functions its caller dot-sources first, so a file
# that another listed file dot-sources is checked inside that caller's closure, not on its own.
$closures = @{}
foreach ($f in $File) {
    $path = [System.IO.Path]::GetFullPath($f)
    $seen = @{}
    Get-A108Closure $path $seen
    $closures[$path] = @($seen.Keys)
}
$entries = @($closures.Keys | Where-Object { $p = $_; -not @($closures.Keys | Where-Object { $_ -ne $p -and $closures[$_] -contains $p }).Count })
$reported = @{}
foreach ($entry in ($entries | Sort-Object)) {
    $defined = @{}
    foreach ($p in $closures[$entry]) {
        (Get-A108Ast $p).FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true) |
            ForEach-Object { $defined[$_.Name.ToLowerInvariant()] = $true }
    }
    foreach ($p in $closures[$entry]) {
        $cmds = (Get-A108Ast $p).FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] -and
            $n.InvocationOperator -ne [System.Management.Automation.Language.TokenKind]::Dot }, $true)
        foreach ($c in $cmds) {
            $name = $c.GetCommandName()
            if (-not $name) { continue }
            $calls++
            $low = $name.ToLowerInvariant()
            if ($defined.ContainsKey($low) -or $knownSet.ContainsKey($low)) { continue }
            $rawHits = @(Get-Command -Name $name -CommandType Cmdlet, Alias, Function -ErrorAction SilentlyContinue)
            $hit = $rawHits | Where-Object { $_.CommandType -ne 'Function' -or $_.Source } | Select-Object -First 1
            if ($hit) { continue }
            $key = "{0}:{1} {2}" -f $p, $c.Extent.StartLineNumber, $name
            if ($reported.ContainsKey($key)) { continue }
            $reported[$key] = $true
            $misses++
            Write-Host ("UNRESOLVED {0} (loaded by {1})" -f $key, (Split-Path -Leaf $entry))
        }
    }
}
Write-Host ("CHECKED: {0} entry scripts covering {1} files" -f $entries.Count, $File.Count)
Write-Host ("RESULT: {0} ({1} files, {2} calls)" -f $(if ($misses) { "FAIL ($misses)" } else { 'PASS' }), $File.Count, $calls)
if ($misses) { exit 1 }
exit 0
