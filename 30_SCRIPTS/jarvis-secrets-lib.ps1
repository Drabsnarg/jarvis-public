<#
  Functions for set-alert-secrets.ps1 (STEP4_DESIGN sections 3 and 9). Dot-source only; defining
  these functions does nothing. Windows PowerShell 5.1 and PowerShell 7.

  Four Credential Manager entries, each typed with no echo (Read-Host -AsSecureString) and handed
  straight to a writer as a SecureString; no plain PowerShell string of a secret is made here:
    Jarvis/alert/email               CJ's own address (the only recipient, and the Gmail login)
    Jarvis/alert/gmail_app_password  a Gmail app password (not the account password)
    Jarvis/alert/ntfy_topic          CJ's ntfy topic (D30 #2, audit S4-07: CJ makes it up and subscribes
                                     to it in the ntfy app FIRST; nothing here makes or shows a topic)
    Jarvis/alert/healthchecks_url    the Healthchecks.io ping URL (https)
  The writer is the compiled CredWrite helper in the script; tests pass a recorder.
  Output is status only, for every branch: "<name>: stored" or "<name>: not stored: <reason>".
#>

$script:AlertSecretNames = @('email', 'gmail_app_password', 'ntfy_topic', 'healthchecks_url')
$script:AlertSecretPrompts = @{
    email = 'Your own email address (alerts go only here; nothing will show)'
    gmail_app_password = 'The Gmail app password for that address (nothing will show)'
    ntfy_topic = 'The ntfy topic you already subscribed to in the ntfy app (16-64 letters, digits, - or _; nothing will show)'
    healthchecks_url = 'The Healthchecks.io ping URL (https://...; nothing will show)'
}

function Get-AlertSecretTarget([string]$Name) {
    if ($script:AlertSecretNames -notcontains $Name) { throw "unknown alert secret: $Name" }
    return 'Jarvis/alert/' + $Name
}

function Set-AlertSecret {
    <# Ask for one secret with no echo and write it. Returns only a status: "stored" or
       "not stored: <reason>" (never the value). $Read returns a SecureString; $Writer(target, secure)
       returns 0 on success. An empty entry is never replaced by anything: it is not stored. #>
    param([string]$Name, [scriptblock]$Read, [scriptblock]$Writer)
    $target = Get-AlertSecretTarget $Name
    $secure = & $Read $script:AlertSecretPrompts[$Name]
    try {
        if ($null -eq $secure -or $secure.Length -eq 0) { return 'not stored: empty' }
        if ($Name -eq 'ntfy_topic' -and $secure.Length -lt 16) { return 'not stored: too short (16 or more characters)' }
        if ($Name -eq 'ntfy_topic' -and $secure.Length -gt 64) { return 'not stored: too long' }
        $code = & $Writer $target $secure
    } finally {
        if ($secure) { $secure.Dispose() }
    }
    switch ($code) { 0 { return 'stored' } -1 { return 'not stored: empty' } -2 { return 'not stored: too long' } default { return "not stored: Windows error $code" } }
}

function Invoke-AlertSecretsSetup {
    <# The whole setup: one status line per secret on the console ("<name>: <status>"); returns how
       many were not stored. Used by set-alert-secrets.ps1; tests pass a fake reader and writer. #>
    param([string[]]$Names, [scriptblock]$Read, [scriptblock]$Writer)
    $bad = 0
    foreach ($n in $Names) {
        $result = Set-AlertSecret -Name $n -Read $Read -Writer $Writer
        Write-Host ("{0}: {1}" -f $n, $result)
        if ($result -ne 'stored') { $bad++ }
    }
    return $bad
}
