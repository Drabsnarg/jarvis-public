<#
  Jarvis backup crypto (D30; STEP4_DESIGN section 14). A registered, pinned tool: the core's
  backup job runs it only through the fixed launcher (launcher.run_tool), never any other way.
  Built-in .NET only (Aes, HMACSHA256, RandomNumberGenerator); works in Windows PowerShell 5.1
  and PowerShell 7.

  Scheme: AES-256-CBC (PKCS7) then HMAC-SHA256 over everything before the tag (encrypt-then-MAC).
  From the 32-byte key two keys are derived: enc = HMAC-SHA256(key, "jarvis-backup v1 enc") and
  mac = HMAC-SHA256(key, "jarvis-backup v1 mac").
  File: "JVBKUP01" (8 bytes) | IV (16 random bytes) | ciphertext | tag (32 bytes).

  Use:  -Mode encrypt|decrypt -In <file> -Out <file>; the key arrives on stdin as ONE line of
  base64 (never on the command line, in the environment or in a file). Prints one line:
  "OK <bytes written>", or "REFUSED <reason>" (exit 3: a bad tag, wrong key or a damaged file;
  nothing is written), or "FAILED <reason>" (exit 1). Decryption checks the tag BEFORE it
  decrypts or writes anything. -Out must not exist yet. Dot-sourced without -Mode, it only
  defines its functions (the tests use them for the known-answer checks).
#>
param([string]$Mode, [string]$In, [string]$Out)

$script:JvMagic = [byte[]](0x4A, 0x56, 0x42, 0x4B, 0x55, 0x50, 0x30, 0x31)  # "JVBKUP01"

function Get-JvHmac([byte[]]$Key, [byte[]]$Data) {
    $h = New-Object System.Security.Cryptography.HMACSHA256 -ArgumentList (, $Key)
    try { return $h.ComputeHash($Data) } finally { $h.Dispose() }
}

function Get-JvKeys([byte[]]$Master) {
    if ($null -eq $Master -or $Master.Length -ne 32) { throw 'the key must be 32 bytes' }
    $enc = Get-JvHmac $Master ([Text.Encoding]::ASCII.GetBytes('jarvis-backup v1 enc'))
    $mac = Get-JvHmac $Master ([Text.Encoding]::ASCII.GetBytes('jarvis-backup v1 mac'))
    return @{ Enc = $enc; Mac = $mac }
}

function Invoke-JvAesCbc {
    <# AES-CBC of -Data with -Key/-IV. -NoPadding is for the known-answer tests only. #>
    param([byte[]]$Key, [byte[]]$IV, [byte[]]$Data, [switch]$Decrypt, [switch]$NoPadding)
    $aes = [System.Security.Cryptography.Aes]::Create()
    try {
        $aes.Mode = [System.Security.Cryptography.CipherMode]::CBC
        if ($NoPadding) { $aes.Padding = [System.Security.Cryptography.PaddingMode]::None }
        else { $aes.Padding = [System.Security.Cryptography.PaddingMode]::PKCS7 }
        $aes.Key = $Key
        $aes.IV = $IV
        if ($Decrypt) { $t = $aes.CreateDecryptor() } else { $t = $aes.CreateEncryptor() }
        try { return , $t.TransformFinalBlock($Data, 0, $Data.Length) } finally { $t.Dispose() }
    } finally { $aes.Dispose() }
}

function Test-JvEqual([byte[]]$A, [byte[]]$B) {
    <# Constant-time comparison. #>
    if ($null -eq $A -or $null -eq $B -or $A.Length -ne $B.Length) { return $false }
    $d = 0
    for ($i = 0; $i -lt $A.Length; $i++) { $d = $d -bor ($A[$i] -bxor $B[$i]) }
    return ($d -eq 0)
}

function Protect-JvBytes {
    <# The whole file for -Plain. -IV is for the known-answer tests only; normally it is random. #>
    param([byte[]]$Master, [byte[]]$Plain, [byte[]]$IV)
    $k = Get-JvKeys $Master
    if (-not $IV) {
        $IV = New-Object byte[] 16
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($IV) } finally { $rng.Dispose() }
    }
    $ct = Invoke-JvAesCbc -Key $k.Enc -IV $IV -Data $Plain
    $body = New-Object byte[] (8 + 16 + $ct.Length)
    [Array]::Copy($script:JvMagic, 0, $body, 0, 8)
    [Array]::Copy($IV, 0, $body, 8, 16)
    [Array]::Copy($ct, 0, $body, 24, $ct.Length)
    $tag = Get-JvHmac $k.Mac $body
    $all = New-Object byte[] ($body.Length + 32)
    [Array]::Copy($body, 0, $all, 0, $body.Length)
    [Array]::Copy($tag, 0, $all, $body.Length, 32)
    return , $all
}

function Test-JvTag {
    <# '' if -File (bytes) is a well-formed backup whose tag matches -Master, else why not. #>
    param([byte[]]$Master, [byte[]]$File)
    if ($null -eq $File -or $File.Length -lt (8 + 16 + 16 + 32)) { return 'too short to be a Jarvis backup' }
    for ($i = 0; $i -lt 8; $i++) { if ($File[$i] -ne $script:JvMagic[$i]) { return 'not a Jarvis backup file' } }
    if ((($File.Length - 8 - 16 - 32) % 16) -ne 0) { return 'damaged (bad length)' }
    $k = Get-JvKeys $Master
    $body = New-Object byte[] ($File.Length - 32)
    [Array]::Copy($File, 0, $body, 0, $body.Length)
    $tag = New-Object byte[] 32
    [Array]::Copy($File, $body.Length, $tag, 0, 32)
    if (-not (Test-JvEqual (Get-JvHmac $k.Mac $body) $tag)) { return 'the check failed: a wrong key or a changed file' }
    return ''
}

function Unprotect-JvBytes {
    <# The plain bytes, only after Test-JvTag passed; throws "REFUSED <why>" otherwise. #>
    param([byte[]]$Master, [byte[]]$File)
    $why = Test-JvTag -Master $Master -File $File
    if ($why) { throw "REFUSED $why" }
    $k = Get-JvKeys $Master
    $iv = New-Object byte[] 16
    [Array]::Copy($File, 8, $iv, 0, 16)
    $ct = New-Object byte[] ($File.Length - 8 - 16 - 32)
    [Array]::Copy($File, 24, $ct, 0, $ct.Length)
    return , (Invoke-JvAesCbc -Key $k.Enc -IV $iv -Data $ct -Decrypt)
}

function Invoke-JvMain {
    param([string]$Mode, [string]$In, [string]$Out, [string]$KeyLine)
    try { $master = [Convert]::FromBase64String(("$KeyLine").Trim()) } catch { return @(1, 'FAILED no key') }
    if ($master.Length -ne 32) { return @(1, 'FAILED no key') }
    if (-not $In -or -not (Test-Path -LiteralPath $In -PathType Leaf)) { return @(1, 'FAILED no input') }
    if (-not $Out -or (Test-Path -LiteralPath $Out)) { return @(1, 'FAILED the output already exists') }
    try {
        $data = [IO.File]::ReadAllBytes($In)
        if ($Mode -eq 'encrypt') { $res = Protect-JvBytes -Master $master -Plain $data }
        elseif ($Mode -eq 'decrypt') {
            $why = Test-JvTag -Master $master -File $data
            if ($why) { return @(3, "REFUSED $why") }
            $res = Unprotect-JvBytes -Master $master -File $data
        } else { return @(1, 'FAILED unknown mode') }
        $fs = New-Object System.IO.FileStream($Out, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        try { $fs.Write($res, 0, $res.Length); $fs.Flush($true) } finally { $fs.Dispose() }
        return @(0, "OK $($res.Length)")
    } catch {
        return @(1, 'FAILED ' + $_.Exception.GetType().Name)
    } finally {
        if ($master) { [Array]::Clear($master, 0, $master.Length) }
    }
}

if ($Mode) {
    $line = [Console]::In.ReadLine()
    $r = Invoke-JvMain -Mode $Mode -In $In -Out $Out -KeyLine $line
    $line = $null
    [Console]::Out.WriteLine($r[1])
    exit $r[0]
}
