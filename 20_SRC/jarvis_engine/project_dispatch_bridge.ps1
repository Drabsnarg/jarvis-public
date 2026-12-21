param([Parameter(Mandatory=$true)][string]$RequestPath)
$ErrorActionPreference = 'Stop'
# Model text is stdin data. It is never evaluated or interpolated into PowerShell source.
$invocation = Get-Content -LiteralPath $RequestPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not [IO.Path]::IsPathRooted($invocation.executable) -or [IO.Path]::GetExtension($invocation.executable) -ne '.exe') {
    throw 'A configured native executable is required'
}
if ($invocation.max_seconds -lt 30 -or $invocation.max_seconds -gt 1800) { throw 'Invalid time limit' }
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = $invocation.executable
$start.Arguments = $invocation.arguments
$start.WorkingDirectory = $invocation.project
$start.UseShellExecute = $false
$start.CreateNoWindow = $true
$start.RedirectStandardInput = $true
$child = New-Object System.Diagnostics.Process
$child.StartInfo = $start
try {
    $null = $child.Start()
    $inputBytes = [System.Text.Encoding]::UTF8.GetBytes([string]$invocation.prompt + [Environment]::NewLine)
    $child.StandardInput.BaseStream.Write($inputBytes, 0, $inputBytes.Length)
    $child.StandardInput.BaseStream.Flush()
    $child.StandardInput.Close()
    if (-not $child.WaitForExit([int]$invocation.max_seconds * 1000)) { throw 'Owned CLI deadline exceeded' }
    exit $child.ExitCode
} finally {
    # The core's held Job Object owns this entire tree and closes it on exit/Stop/shutdown.
    $child.Dispose()
}
