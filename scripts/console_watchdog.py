"""Hide the console windows that pile up behind the user's back.

THE PROBLEM

Windows gives a console application a console. If the process already
has one, it inherits it and nothing appears on screen. If it does NOT
have one - because it was started with DETACHED_PROCESS, or from a
service, or from another detached process - Windows ALLOCATES A NEW
CONSOLE, and the console host opens a visible window.

Three things in this repo do that:

  1. ``detach.py`` starts the long-lived services with DETACHED_PROCESS.
     The service itself has no console, so when ComfyUI's main.py spawns
     its own child, that child allocates a console and opens a window
     titled with its own executable path.
  2. ``cleanup_bg.py`` shells out to powershell.exe. From a console-less
     parent that allocates a console too.
  3. The agent harness runs each shell command as
     ``pwsh.exe -NonInteractive -Command ...``, which allocates a console
     and opens a window.

The windows stack up and the machine feels unusable.

THE RULE

A console window whose TITLE IS AN ABSOLUTE PATH TO AN EXECUTABLE is a
console that something allocated behind the user's back. A terminal the
user opened has a human title - "claude", "PowerShell", a project name -
and that one is never touched.

This is a watchdog, so it has to be cheap: one EnumWindows pass every
couple of seconds, in a process with no console of its own.

Usage:
    python scripts/console_watchdog.py            # run in the foreground
    python scripts/console_watchdog.py --once     # one pass, then exit
    python scripts/console_watchdog.py --interval 2
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000


def read_pid(pid_file: Path):
    """Return the watchdog's state, or None if it is not running."""
    if not pid_file.exists():
        return None
    try:
        info = json.loads(pid_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    pid = info.get("pid")
    if not pid:
        return None
    out = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
        capture_output=True, text=True, timeout=30,
        creationflags=CREATE_NO_WINDOW,
    ).stdout
    info["alive"] = str(pid) in out
    return info


# One PowerShell pass that lists AND hides the stray console windows.
PS = r"""
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class CW {
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  public delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
}
"@ -ErrorAction SilentlyContinue

$rows = New-Object System.Collections.ArrayList
$cb = [CW+EnumWindowsProc]{
  param($h, $l)
  if ([CW]::IsWindowVisible($h)) {
    $t = New-Object System.Text.StringBuilder 512
    [void][CW]::GetWindowText($h, $t, 512)
    $c = New-Object System.Text.StringBuilder 256
    [void][CW]::GetClassName($h, $c, 256)
    $title = $t.ToString()
    $cls = $c.ToString()
    # A console host whose title is an absolute path to an executable is a
    # console that was ALLOCATED, not one the user opened.
    if ($title -match '^[A-Za-z]:\\.*\.(exe|EXE)$') {
      $p = 0
      [void][CW]::GetWindowThreadProcessId($h, [ref]$p)
      [void][CW]::ShowWindow($h, 0)
      [void]$rows.Add([PSCustomObject]@{ hwnd = $h.ToInt64(); title = $title; cls = $cls; pid = $p })
    }
  }
  return $true
}
[void][CW]::EnumWindows($cb, [IntPtr]::Zero)
ConvertTo-Json -Compress -InputObject @($rows)
"""


def pass_once():
    """Hide every stray console window. Returns what it hid."""
    encoded = __import__("base64").b64encode(PS.encode("utf-16-le")).decode("ascii")
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, text=True, timeout=60,
        creationflags=CREATE_NO_WINDOW,
    )
    raw = (proc.stdout or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = [data]
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description="Hide stray console windows")
    ap.add_argument("--once", action="store_true", help="one pass, then exit")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--daemon", action="store_true",
                    help="start the watchdog detached and return its PID")
    ap.add_argument("--stop", action="store_true", help="stop the running watchdog")
    ap.add_argument("--status", action="store_true", help="report the watchdog state")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    pid_file = root / ".runtime" / "console_watchdog.pid"
    log_file = root / ".runtime" / "console_watchdog.log"

    if args.status:
        info = read_pid(pid_file)
        print(json.dumps(info, indent=2))
        return 0

    if args.stop:
        info = read_pid(pid_file)
        if not info:
            print("watchdog is not running")
            return 0
        subprocess.run(["taskkill", "/PID", str(info["pid"]), "/T", "/F"],
                       capture_output=True, text=True)
        pid_file.unlink(missing_ok=True)
        print(f"stopped watchdog {info['pid']}")
        return 0

    if args.daemon:
        # Detached and console-less: the watchdog itself must never be
        # the thing that opens a window.
        sys.path.insert(0, str(root))
        from scripts.detach import spawn_detached  # noqa: PLC0415

        log_file.parent.mkdir(parents=True, exist_ok=True)
        info = spawn_detached(
            [sys.executable, str(Path(__file__).resolve()),
             "--interval", str(args.interval)],
            log_file, cwd=str(root),
        )
        pid_file.parent.mkdir(parents=True, exist_ok=True)
        pid_file.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(info, indent=2))
        return 0

    if args.once:
        hidden = pass_once()
        for w in hidden:
            print(f"hid {w.get('hwnd')}: {w.get('title')}")
        if not hidden:
            print("no stray console windows")
        return 0

    print(f"watching for stray console windows every {args.interval}s "
          f"(ctrl-c to stop)", flush=True)
    try:
        while True:
            for w in pass_once():
                print(f"hid {w.get('hwnd')}: {w.get('title')}", flush=True)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
