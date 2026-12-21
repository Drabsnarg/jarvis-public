<#
  READ-ONLY probe for Codex's C1. Run it in Windows PowerShell 5.1 under the module path to test.

  It reads each named script with the PowerShell parser, takes every command name the script calls,
  and asks this shell to resolve each one. It runs none of them. One line per name that is not
  a script function:

    NATIVE  <name> <module>            resolved from Windows PowerShell's own files
    FOREIGN <name> <module> <path>     resolved from code outside them (a cmdlet is judged by its assembly)
    MISSING <name>                     did not resolve, the failure Codex saw

  Exit 0 if every name is NATIVE, 1 otherwise. `-Tolerate` names that are expected to be absent
  (programs and helpers a script defines at run time) are printed as SKIPPED.
#>
param(
    [Parameter(Mandatory = $true)][string[]]$Scripts,
    [string[]]$Tolerate = @()
)
$native = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0'
$bad = 0
Write-Output "shell: $($PSVersionTable.PSVersion) $($PSVersionTable.PSEdition)"
Write-Output "PSModulePath: $env:PSModulePath"
# Through -File a comma list arrives as one string, so split it here.
$Scripts = @($Scripts | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Tolerate = @($Tolerate | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
# Functions any named script defines count for all of them: the scripts dot-source each other.
$defined = @()
foreach ($script in $Scripts) {
    if (Test-Path -LiteralPath $script -PathType Leaf) {
        $tokens = $null; $errors = $null
        $tree = [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$errors)
        $defined += @($tree.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true) | ForEach-Object { $_.Name })
    }
}
foreach ($script in $Scripts) {
    if (-not (Test-Path -LiteralPath $script -PathType Leaf)) { $bad++; Write-Output "NOFILE  $script"; continue }
    $tokens = $null; $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$errors)
    $names = @($ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true) |
        ForEach-Object { $_.GetCommandName() } | Where-Object { $_ } | Sort-Object -Unique)
    Write-Output "== $script ($($names.Count) names)"
    if ($names.Count -eq 0) { $bad++; Write-Output "NOCOMMANDS $script" }
    foreach ($name in $names) {
        if ($defined -contains $name) { continue }
        if ($Tolerate -contains $name) { Write-Output "SKIPPED $name"; continue }
        $c = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($null -eq $c) { $bad++; Write-Output "MISSING $name"; continue }
        if ($c.CommandType -eq 'Application') { Write-Output "NATIVE  $name application"; continue }
        # A cmdlet runs from its assembly. Its module label can name a manifest it never loaded.
        $path = "$($c.Module.Path)"
        if ($c.CommandType -eq 'Cmdlet') { $path = "$($c.ImplementingType.Assembly.Location)" }
        if (-not $path -or $path.StartsWith($native, [StringComparison]::OrdinalIgnoreCase) -or $path -like "$env:WINDIR\Microsoft.Net\*") {
            Write-Output "NATIVE  $name $($c.ModuleName)"
        } else { $bad++; Write-Output "FOREIGN $name $($c.ModuleName) $path" }
    }
}
Write-Output "PROBLEMS: $bad"
if ($bad) { exit 1 }
exit 0
