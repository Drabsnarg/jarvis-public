"""Builder tool (D43): write 30_SCRIPTS/Install-Jarvis.cmd, the ONE downloadable file.

It is a short cmd.exe header followed by an exact copy of 30_SCRIPTS/bootstrap-jarvis.ps1 after a
marker line. The header copies that PowerShell part into one new file in %TEMP%, runs it with
Windows PowerShell (every argument passed on), deletes the copy and returns its exit code. cmd.exe
stops at "exit /b" and never reads the PowerShell part. No compiled code, no build tools; the same
two pieces could later be wrapped as an .exe. test_bootstrap.py checks that the copy is exact.

  python -I -B 30_SCRIPTS\\build_install_cmd.py           write it
  python -I -B 30_SCRIPTS\\build_install_cmd.py --check   exit 1 if it is out of date
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PS1 = os.path.join(HERE, "bootstrap-jarvis.ps1")
CMD = os.path.join(HERE, "Install-Jarvis.cmd")
MARKER = "#=== JARVIS BOOTSTRAP POWERSHELL ===#"

HEADER = [
    "@echo off",
    "rem Jarvis installer (D43). Run it from a normal window: Install-Jarvis.cmd [-WhatIf] [-Tag vX.Y.Z] [-Mode Repair|Uninstall]",
    "rem Everything below the marker line is the PowerShell bootstrap (30_SCRIPTS\\bootstrap-jarvis.ps1), copied as it is.",
    "setlocal",
    'set "JX_CMD=%~f0"',
    'set "JX_PS=%TEMP%\\jarvis-bootstrap-%RANDOM%%RANDOM%.ps1"',
    'if exist "%JX_PS%" ( echo BOOTSTRAP REFUSED: %JX_PS% already exists. Nothing was changed. & exit /b 1 )',
    "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command \"$t = [IO.File]::ReadAllText($env:JX_CMD); "
    "$m = '#=== JARVIS BOOTSTRAP ' + 'POWERSHELL ===#'; $i = $t.IndexOf($m); if ($i -lt 0) { exit 3 }; "
    "[IO.File]::WriteAllText($env:JX_PS, $t.Substring($i + $m.Length).TrimStart([char]13, [char]10), "
    "(New-Object Text.UTF8Encoding($true)))\"",
    "if errorlevel 1 ( echo BOOTSTRAP REFUSED: its PowerShell part could not be unpacked. Nothing was changed. & exit /b 1 )",
    'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%JX_PS%" %*',
    'set "JX_RC=%ERRORLEVEL%"',
    'del "%JX_PS%" >nul 2>&1',
    "exit /b %JX_RC%",
]


def build():
    with open(PS1, "r", encoding="utf-8") as f:
        ps = f.read().replace("\r\n", "\n")
    return "\r\n".join(HEADER + [MARKER]) + "\r\n" + ps.replace("\n", "\r\n")


def main(argv):
    text = build()
    if "--check" in argv:
        try:
            with open(CMD, "r", encoding="utf-8", newline="") as f:
                same = f.read().replace("\r\n", "\n") == text.replace("\r\n", "\n")
        except OSError:
            same = False
        print("Install-Jarvis.cmd is current" if same else "Install-Jarvis.cmd is OUT OF DATE")
        return 0 if same else 1
    with open(CMD, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("WROTE " + CMD)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
