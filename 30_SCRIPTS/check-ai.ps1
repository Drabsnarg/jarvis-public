<#
.SYNOPSIS
  Check the local AI (Ollama) on this PC, read-only (D38). CJ runs it.

.DESCRIPTION
  Asks Ollama at 127.0.0.1 which models are installed (GET /api/tags) and lists them. Nothing else
  is contacted: only http://127.0.0.1:<port>, never a proxy, never the internet. It changes nothing:
  no download, no install, no Jarvis setting.
  With -Run it also sends ONE tiny prompt ("Reply with the one word: ready") to one model and shows
  the answer, how long it took, the model's speed (tokens a second) and its load time. Without -Run
  no prompt is ever sent.
  A109-01: the prompt is sent with "think": false, so a thinking model (qwen3) answers at once and
  this small ping tests the connection, not the thinking. An empty answer is said plainly.
  A109C (P12-03): thinking is never printed as the answer. A finished <think>...</think> block is
  removed, and an unfinished <think> (the model ran out of budget mid-thought) is removed to the end;
  if nothing is left, the script says why and exits 1.

.PARAMETER Run
  Also send the one tiny test prompt.
.PARAMETER Model
  The model for -Run (default: the first one Ollama lists).
.PARAMETER Port
  Ollama's port on this PC (default 11434).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\check-ai.ps1
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\check-ai.ps1 -Run -Model qwen3:8b
#>
[CmdletBinding()]
param([switch]$Run, [string]$Model = '', [ValidateRange(1, 65535)][int]$Port = 11434, [int]$TimeoutSeconds = 120)

$base = "http://127.0.0.1:$Port"

function Invoke-OllamaLoopback {
    <# One HTTP request to 127.0.0.1 only, with no proxy. Returns @{ Code; Text } or throws. #>
    param([string]$Method, [string]$Path, [string]$Body, [int]$Timeout)
    $uri = [Uri]("$base$Path")
    if ($uri.Scheme -ne 'http' -or $uri.Host -ne '127.0.0.1') { throw 'only http://127.0.0.1 is allowed' }
    $req = [System.Net.HttpWebRequest]::Create($uri)
    $req.Method = $Method
    $req.Proxy = $null
    $req.Timeout = $Timeout * 1000
    $req.ReadWriteTimeout = $Timeout * 1000
    $req.UserAgent = 'jarvis-check-ai'
    if ($Body) {
        $bytes = [Text.Encoding]::UTF8.GetBytes($Body)
        $req.ContentType = 'application/json'
        $req.ContentLength = $bytes.Length
        $s = $req.GetRequestStream()
        try { $s.Write($bytes, 0, $bytes.Length) } finally { $s.Dispose() }
    }
    try { $resp = $req.GetResponse() } catch [System.Net.WebException] {
        if ($_.Exception.Response) { $resp = $_.Exception.Response } else { throw }
    }
    try {
        $r = New-Object System.IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
        try { $text = $r.ReadToEnd() } finally { $r.Dispose() }
        return @{ Code = [int]$resp.StatusCode; Text = $text }
    } finally { $resp.Close() }
}

Write-Host "Local AI check (read-only): Ollama at $base"
try {
    $t = Invoke-OllamaLoopback -Method 'GET' -Path '/api/tags' -Timeout 10
} catch {
    Write-Host "OLLAMA: NOT ANSWERING ($($_.Exception.Message))."
    Write-Host 'Start Ollama (its tray icon or the Ollama app), then run this again.'
    exit 1
}
if ($t.Code -ne 200) { Write-Host "OLLAMA: ANSWERED WITH AN ERROR (HTTP $($t.Code))."; exit 1 }
try { $names = @(($t.Text | ConvertFrom-Json).models | ForEach-Object { "$($_.name)" } | Where-Object { $_ }) } catch {
    Write-Host 'OLLAMA: ANSWERED IN A WAY THIS SCRIPT DOES NOT UNDERSTAND.'
    exit 1
}
Write-Host 'OLLAMA: ANSWERING'
if ($names.Count -eq 0) {
    Write-Host 'MODELS: none installed. Pull one, for example: ollama pull qwen3:8b'
    exit 1
}
Write-Host "MODELS: $($names.Count) installed"
foreach ($n in $names) { Write-Host "  - $n" }
if (-not $Run) {
    Write-Host 'No prompt was sent. Add -Run to send one tiny test prompt.'
    exit 0
}
if (-not $Model) { $Model = $names[0] }
if ($names -notcontains $Model) { Write-Host "RUN: REFUSED: '$Model' is not one of the installed models above."; exit 1 }
$body = @{ model = $Model; stream = $false; think = $false; options = @{ num_predict = 64 }
           messages = @(@{ role = 'user'; content = 'Reply with the one word: ready' }) } | ConvertTo-Json -Depth 5 -Compress
$watch = [Diagnostics.Stopwatch]::StartNew()
try { $c = Invoke-OllamaLoopback -Method 'POST' -Path '/api/chat' -Body $body -Timeout $TimeoutSeconds } catch {
    Write-Host "RUN: FAILED ($($_.Exception.Message)) after $([int]$watch.Elapsed.TotalSeconds) s."
    exit 1
}
$watch.Stop()
if ($c.Code -ne 200) { Write-Host "RUN: FAILED (HTTP $($c.Code))."; exit 1 }
try { $reply = $c.Text | ConvertFrom-Json } catch { $reply = $null }
if ($null -eq $reply) { Write-Host 'RUN: FAILED (Ollama answered in a way this script does not understand).'; exit 1 }
$answer = "$($reply.message.content)" -replace '(?s)<think>.*?</think>', ''
$answer = $answer -replace '(?s)<think>.*$', ''
$cutThinking = "$($reply.message.content)" -match '<think>'
$answer = $answer.Trim()
$thought = "$($reply.message.thinking)".Trim()
if (-not $answer) {
    if ($thought -or $cutThinking -or "$($reply.done_reason)" -eq 'length') {
        Write-Host "RUN: NO ANSWER: the model used its whole budget thinking ($($thought.Length) thinking characters, done_reason '$($reply.done_reason)'). Ollama may be too old to switch thinking off; update it and try again."
    } else {
        Write-Host "RUN: NO ANSWER: the model sent back an empty answer (done_reason '$($reply.done_reason)')."
    }
    exit 1
}
if ($answer.Length -gt 200) { $answer = $answer.Substring(0, 200) + '...' }
Write-Host ("RUN: OK with {0} in {1:N1} s. Its answer: {2}" -f $Model, $watch.Elapsed.TotalSeconds, $answer)
$speed = 'not reported'
try {
    $n = [double]$reply.eval_count; $ns = [double]$reply.eval_duration
    if ($n -gt 0 -and $ns -gt 0) { $speed = ('{0:N1} tokens/s ({1} tokens)' -f ($n / ($ns / 1e9)), [int]$n) }
} catch { }
$load = 'not reported'
try { if ($null -ne $reply.load_duration) { $load = ('{0:N2} s' -f ([double]$reply.load_duration / 1e9)) } } catch { }
Write-Host "SPEED: $speed. LOAD TIME: $load (near 0 when the model was already loaded)."
Write-Host 'Next: in the dashboard, Settings > AI brain, pick this model.'
exit 0
