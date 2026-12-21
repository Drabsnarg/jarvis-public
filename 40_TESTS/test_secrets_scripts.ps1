<#
  Tests for 30_SCRIPTS\jarvis-secrets-lib.ps1, run by test_secrets_ps.py in Windows PowerShell 5.1
  and PowerShell 7. Nothing is written to Credential Manager: the writer is a recorder that keeps
  only the target and the secret's length. -Marker is a fake secret that must never be printed.
  Audit S4-07 / D30 #2: no topic is ever made up or shown; every branch prints status only (the
  whole console output of the setup, every stream, is captured and searched for the marker).
  -Lib picks the library under test (the committed one by default).
#>
param([string]$Marker, [string]$Lib)

if (-not $Lib) { $Lib = Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-secrets-lib.ps1' }
. $Lib
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
function Secure([string]$s) {
    $x = New-Object System.Security.SecureString
    foreach ($c in $s.ToCharArray()) { $x.AppendChar($c) }
    $x.MakeReadOnly()
    return $x
}

$script:written = @()
$rec = { param($t, $s) $script:written += , @($t, $s.Length, $s.GetType().Name); 0 }
Check ((Get-AlertSecretTarget 'gmail_app_password') -eq 'Jarvis/alert/gmail_app_password') 'target names'
$threw = $false; try { Get-AlertSecretTarget 'groq' } catch { $threw = $true }
Check $threw 'only the four alert names'

foreach ($n in 'email', 'gmail_app_password', 'healthchecks_url') {
    $r = Set-AlertSecret -Name $n -Read { param($p) Secure $Marker } -Writer $rec
    Check ($r -eq 'stored') "$n stored"
}
Check ($script:written.Count -eq 3 -and ($script:written | ForEach-Object { $_[2] } | Select-Object -Unique) -eq 'SecureString') 'the writer gets only SecureStrings'
Check (($script:written | ForEach-Object { $_[1] }) -notcontains 0) 'with the typed length'

# --- the ntfy topic (S4-07): CJ's own, typed; an empty entry makes nothing and stores nothing
$before = $script:written.Count
$r = Set-AlertSecret -Name 'ntfy_topic' -Read { param($p) New-Object System.Security.SecureString } -Writer $rec
Check ($r -eq 'not stored: empty') "an empty topic is not stored and nothing is made up ($r)"
Check ($script:written.Count -eq $before) 'the writer was not called for it'
Check (-not (Get-Command New-NtfyTopic -ErrorAction SilentlyContinue)) 'there is no topic generator'
$r = Set-AlertSecret -Name 'ntfy_topic' -Read { param($p) Secure 'short-topic' } -Writer $rec
Check ($r -eq 'not stored: too short (16 or more characters)') "a short topic is refused ($r)"
$r = Set-AlertSecret -Name 'ntfy_topic' -Read { param($p) Secure ('x' * 65) } -Writer $rec
Check ($r -eq 'not stored: too long') "a too long topic is refused ($r)"
$r = Set-AlertSecret -Name 'ntfy_topic' -Read { param($p) Secure 'my-own-topic-name-1234' } -Writer $rec
Check ($r -eq 'stored') 'a typed topic is stored as typed'
Check ($script:written[-1][0] -eq 'Jarvis/alert/ntfy_topic' -and $script:written[-1][1] -eq 22) 'with its typed length'
Check ($script:AlertSecretPrompts['ntfy_topic'] -like '*already subscribed*') 'the prompt says to subscribe first'

Check ((Set-AlertSecret -Name 'email' -Read { param($p) Secure 'x' } -Writer { param($t, $s) -2 }) -eq 'not stored: too long') 'too long'
Check ((Set-AlertSecret -Name 'email' -Read { param($p) Secure 'x' } -Writer { param($t, $s) 5 }) -eq 'not stored: Windows error 5') 'a Windows error'
Check ((Set-AlertSecret -Name 'email' -Read { param($p) New-Object System.Security.SecureString } -Writer { param($t, $s) -1 }) -eq 'not stored: empty') 'empty'

# --- every branch of the whole setup prints status only (S4-07 sink test on the console)
$names = @('email', 'gmail_app_password', 'ntfy_topic', 'healthchecks_url')
$readers = @{
    marker = { param($p) Secure ($Marker + '-0123456789') }
    empty = { param($p) New-Object System.Security.SecureString }
    short = { param($p) Secure $Marker.Substring(0, 10) }
}
$writers = @{ ok = { param($t, $s) 0 }; empty = { param($t, $s) -1 }; long = { param($t, $s) -2 }; winerr = { param($t, $s) 1312 } }
$allowed = '^(email|gmail_app_password|ntfy_topic|healthchecks_url): (stored|not stored: (empty|too long|too short \(16 or more characters\)|Windows error \d+))$'
$branches = 0
foreach ($rk in $readers.Keys) {
    foreach ($wk in $writers.Keys) {
        $out = & { $bad = Invoke-AlertSecretsSetup -Names $names -Read $readers[$rk] -Writer $writers[$wk]; "bad=$bad" } *>&1
        $text = ($out | ForEach-Object { "$_" }) -join "`n"
        $lines = @($out | ForEach-Object { "$_" } | Where-Object { $_ -notlike 'bad=*' })
        $branches++
        Check (-not $text.Contains($Marker)) "setup output holds no secret (reader $rk, writer $wk)"
        Check ($lines.Count -eq 4 -and @($lines | Where-Object { $_ -notmatch $allowed }).Count -eq 0) "status lines only (reader $rk, writer $wk): $($lines -join ' | ')"
    }
}
Check ($branches -eq 12) 'all reader/writer branches ran'

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
