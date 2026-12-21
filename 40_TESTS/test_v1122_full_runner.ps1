# Exercise the same finalizer as the Full runner without starting the Full suite.
$ErrorActionPreference = 'Stop'
if (!(Select-String -Quiet -LiteralPath "$PSScriptRoot\..\70_LOGS\v1122_r2_full_clean.ps1" -Pattern "^function Complete-FullRun")) { throw "Missing testable Full-run finalizer" }
. "$PSScriptRoot\..\70_LOGS\v1122_r2_full_clean.ps1"
foreach ($expected in @(1, 0)) {
    $out = Join-Path "$PSScriptRoot\..\70_LOGS" ("d118_runner_" + [guid]::NewGuid())
    $fixture = "$out.py"
    @"
import unittest
class Fixture(unittest.TestCase):
    def test_case(self):
        self.assertEqual($expected, 0)
unittest.main()
"@ | Set-Content $fixture
    $process = Start-Process python -ArgumentList @('-B', ('"' + $fixture + '"')) -NoNewWindow -PassThru -RedirectStandardOutput "$out.stdout" -RedirectStandardError "$out.stderr"
    $null = $process.Handle
    $pollJob = Start-Job { Start-Sleep -Seconds 60 }
    $exitCode = Complete-FullRun $process $pollJob $out
    $body = Get-Content $out -Raw
    if ($exitCode -ne $expected -or $body -notmatch "EXIT CODE: $expected\b" -or $body -notmatch 'Ran 1 test' -or (Get-Job -Id $pollJob.Id -ErrorAction SilentlyContinue)) { throw "Invalid exit, summary or poll cleanup ($expected)" }
}


