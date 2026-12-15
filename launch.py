"""Run a reviewed drawing JSX on Windows or package it with a portable launcher."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


def illustrator(explicit=None):
    """Prefer explicit configuration. Never guess between multiple installations."""
    selected = explicit or os.getenv("ILLUSTRATOR_EXE")
    if selected:
        path = Path(selected).expanduser().resolve()
        if path.name.lower() != "illustrator.exe" or not path.is_file():
            raise ValueError("Specify a valid Illustrator.exe using --exe.")
        return path
    found = shutil.which("Illustrator.exe")
    if found:
        return Path(found).resolve()
    apps = set()
    for key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        if os.getenv(key):
            folder = Path(os.environ[key]) / "Adobe"
            apps.update(p.resolve() for p in folder.glob(
                "Adobe Illustrator*/Support Files/Contents/Windows/Illustrator.exe"
            ) if p.is_file())
    if len(apps) == 1:
        return apps.pop()
    raise ValueError("No unique Illustrator installation. Specify --exe or ILLUSTRATOR_EXE.")


# The JSX remains readable below the CMD header. Pass paths through the environment,
# never interpolate a file name or the drawing data into the PowerShell program.
HEADER = r"""@echo off
setlocal DisableDelayedExpansion
set "AI_LAUNCHER=%~f0"
powershell.exe -NoProfile -NonInteractive -Command ^
 "$ErrorActionPreference='Stop'; $self=$env:AI_LAUNCHER; ^
 $exe=$env:ILLUSTRATOR_EXE; ^
 if(!$exe){$exe=(Get-Command Illustrator.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source}; ^
 if(!$exe){$apps=@(Get-ChildItem -Path (Join-Path $env:ProgramFiles 'Adobe\Adobe Illustrator*\Support Files\Contents\Windows\Illustrator.exe') -File -ErrorAction SilentlyContinue); if($apps.Count -eq 1){$exe=$apps[0].FullName}}; ^
 if(!$exe -or ![IO.File]::Exists($exe) -or [IO.Path]::GetFileName($exe) -ne 'Illustrator.exe'){throw 'Set ILLUSTRATOR_EXE to the full path of Illustrator.exe and try again.'}; ^
 $text=[IO.File]::ReadAllText($self,[Text.Encoding]::UTF8); $mark='//--'+'BEGIN-ILLUSTRATOR-JSX--'; $i=$text.IndexOf($mark); ^
 if($i -lt 0){throw 'Missing JSX'}; $body=$text.Substring($i+$mark.Length).TrimStart([char[]]@(13,10)); ^
 $dest=[IO.Path]::Combine([IO.Path]::GetDirectoryName($self),'Drawing_'+[Guid]::NewGuid().ToString('N')+'.jsx'); ^
 $stream=[IO.File]::Open($dest,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write); ^
 try{$bytes=[Text.Encoding]::UTF8.GetBytes($body); $stream.Write($bytes,0,$bytes.Length)}finally{$stream.Dispose()}; ^
 Write-Host $dest; & $exe $dest"
if errorlevel 1 (
  echo Illustrator launch failed. Check the message above.
  pause
  exit /b 1
)
exit /b 0
//--BEGIN-ILLUSTRATOR-JSX--
"""


def package(source):
    code = source.read_text(encoding="utf-8-sig")
    if not code.strip() or "\0" in code:
        raise ValueError("Expected a nonempty, UTF-8 drawing script.")
    target = source.with_suffix(".cmd")
    with target.open("x", encoding="utf-8", newline="\r\n") as output:
        output.write(HEADER.replace(" ^\n ", " "))
        output.write(code)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path, help="Reviewed UTF-8 JSX file")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--exe", type=Path, help="Full path to Illustrator.exe")
    mode.add_argument("--one-click", action="store_true", help="Create a standalone CMD without running it")
    args = parser.parse_args()
    src = args.script.resolve()
    if src.suffix.lower() != ".jsx" or not src.is_file():
        parser.error("Provide the path of an existing .jsx file.")
    try:
        if args.one_click:
            print("Created:", package(src))
            return
        if sys.platform != "win32":
            parser.error("Automatic launch requires Windows. Load the JSX in Illustrator manually.")
        exe = illustrator(args.exe)
        subprocess.Popen([str(exe), str(src)], cwd=str(src.parent))
        print("Sent to Illustrator. Check the AI_ output folder and Check.txt for the result.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
