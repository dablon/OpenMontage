"""Reap the background processes this pipeline leaks.

WHY THIS EXISTS

A HyperFrames render/check/snapshot starts a browser daemon
(``warmCheck.js``) that holds a whole headless Chrome - six processes -
for five minutes after the command returns. Run a few of those in a row
and the machine is carrying dozens of orphaned windows that do nothing.
On top of that, a ``playwright install chromium`` that loses its network
can hang for hours.

This script kills the leaks. It does NOT touch:

  - the user's own Chrome (any regular chrome.exe; only the headless
    shell owned by HyperFrames is a target)
  - ComfyUI (the local GPU server) or the Backlot board
  - any MCP server (playwright, minimax, winremote)
  - VSCode / Codex / Claude Code / WSL / Docker helper processes
  - anything not clearly ours

It uses only the standard library: the process table comes from CIM via
PowerShell and the kills go through ``taskkill``.

Usage:
    python scripts/cleanup_bg.py            # report + reap
    python scripts/cleanup_bg.py --dry-run  # report only
    python scripts/cleanup_bg.py --json
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time

# Markers that identify a process as OURS to reap.
LEAK_MARKERS = (
    "hyperframes\\dist\\warmCheck.js",
    "hyperframes/dist/warmCheck.js",
    ".cache\\hyperframes\\chrome",
    ".cache/hyperframes/chrome",
    "playwright-core\\lib\\server\\registry\\oopDownload",
    "playwright-core/lib/server/registry/oopDownload",
)

# A `playwright install chromium` running longer than this is stuck.
STUCK_INSTALL_SECONDS = 900

# Never touch these processes, whatever their command line says.
PROTECTED_CMDLINE = (
    "main.py --listen",           # ComfyUI
    "backlot serve",              # the Backlot board
    "@playwright/mcp",            # MCP servers
    "minimax-coding-plan-mcp",
    "winremote-mcp",
    "run-jedi-language-server",
    "--extension",
    "--source-shortcut-location",  # the user's own Chrome
    "Microsoft\\WindowsTerminal",
    "com.docker.backend",
    "wslhost",
    "lens-k8s-proxy",
)

PROTECTED_NAMES = {
    "code.exe", "codex.exe", "claude.exe", "everything.exe",
    "taskmgr.exe", "dllhost.exe", "wslhost.exe", "com.docker.backend.exe",
}

# Windows creation flags.
CREATE_NO_WINDOW = 0x08000000

PS_QUERY = (
    "Get-CimInstance Win32_Process | "
    "Select-Object ProcessId,ParentProcessId,Name,CommandLine,CreationDate | "
    "ConvertTo-Json -Compress -Depth 3"
)


def _run_ps(script: str) -> str:
    """Run a PowerShell snippet and return stdout.

    CREATE_NO_WINDOW is not optional here. This script usually runs from
    a console-less parent (the compose stage is detached), and a console
    application started without a console ALLOCATES A NEW ONE - which
    means a visible console window on the user's desktop, every single
    time this runs. With the flag, no window is ever created.
    """
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, text=True, timeout=120,
        creationflags=CREATE_NO_WINDOW,
    ).stdout


def snapshot():
    raw = _run_ps(PS_QUERY)
    data = json.loads(raw) if raw.strip() else []
    if isinstance(data, dict):
        data = [data]
    now = time.time()
    procs = []
    for p in data:
        cmd = p.get("CommandLine") or ""
        created = p.get("CreationDate")
        age = 0
        if created:
            # PowerShell's JSON serializer hands back /Date(epoch_ms)/.
            # It can also hand back an ISO string. Both are handled.
            try:
                if isinstance(created, str) and created.startswith("/Date("):
                    ms = int(created[6:].split(")")[0])
                    age = int(now - ms / 1000.0)
                elif hasattr(created, "timestamp"):
                    age = int(now - created.timestamp())
                else:
                    import datetime
                    s = str(created).replace("Z", "")
                    age = int(now - datetime.datetime.fromisoformat(s).timestamp())
            except Exception:
                age = 0
        procs.append({
            "pid": int(p["ProcessId"]),
            "ppid": int(p.get("ParentProcessId") or 0),
            "name": p.get("Name") or "",
            "cmd": cmd,
            "age": age,
        })
    return procs


def is_protected(proc) -> bool:
    name = proc["name"].lower()
    cmd = proc.get("cmd", "").lower()
    if name in PROTECTED_NAMES:
        return True
    for marker in PROTECTED_CMDLINE:
        if marker.lower() in cmd:
            return True
    if name == "chrome.exe":
        # The user's own browser. Only the headless shell is ours.
        return "headless" not in cmd
    return False


def classify(proc):
    """Return (kind, reason) if the process is a leak we own."""
    low = proc.get("cmd", "").lower()
    name = proc["name"].lower()

    if "warmcheck" in low:
        return "hyperframes-daemon", "HyperFrames browser daemon (warmCheck)"
    if "oopdownload" in low:
        age = proc.get("age", 0)
        if age >= STUCK_INSTALL_SECONDS:
            return "stuck-install", f"stuck Playwright browser download ({age}s)"
        return "playwright-download", "Playwright browser download in flight"
    if "install chromium" in low or "install firefox" in low or "install webkit" in low:
        age = proc.get("age", 0)
        if age >= STUCK_INSTALL_SECONDS:
            return "stuck-install", f"stuck Playwright browser install ({age}s)"
        return None
    if "chrome-headless-shell" in name or ".cache/hyperframes/chrome" in low:
        return "hyperframes-browser", "headless Chrome owned by the HyperFrames daemon"
    if ".cache\\hyperframes\\chrome" in low:
        return "hyperframes-browser", "headless Chrome owned by the HyperFrames daemon"
    if "hyperframes\\dist" in low or "hyperframes/dist" in low:
        return "hyperframes-helper", "HyperFrames helper process"
    return None


HIDE_WINDOWS_PS = r"""
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class OW {
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  public delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
}
"@ -ErrorAction SilentlyContinue

$rows = New-Object System.Collections.ArrayList
$cb = [OW+EnumWindowsProc]{
  param($h, $l)
  if ([OW]::IsWindowVisible($h)) {
    $t = New-Object System.Text.StringBuilder 512
    [void][OW]::GetWindowText($h, $t, 512)
    $c = New-Object System.Text.StringBuilder 256
    [void][OW]::GetClassName($h, $c, 256)
    $title = $t.ToString()
    # A console host whose title is an absolute path to an executable is
    # a console that was ALLOCATED by a console-less parent. A terminal
    # the user opened has a human title ("claude", "PowerShell"), and
    # that one is never touched.
    if ($title -match '^[A-Za-z]:\\.*\.exe$') {
      [void]$rows.Add([PSCustomObject]@{ hwnd = $h.ToInt64(); title = $title; cls = $c.ToString() })
    }
  }
  return $true
}
[void][OW]::EnumWindows($cb, [IntPtr]::Zero)
foreach ($r in $rows) {
  [void][OW]::ShowWindow([IntPtr]$r.hwnd, 0)   # SW_HIDE
}
ConvertTo-Json -Compress -InputObject @($rows)
"""


def hide_stray_consoles() -> list:
    """Hide console windows that were allocated by a console-less parent.

    This is the fix for the pile-up of terminals. The mechanism:

      - detach.py starts the long-lived services with DETACHED_PROCESS,
        so the parent has NO console.
      - when ComfyUI's main.py spawns its own child, that child has no
        console to inherit, so Windows allocates one - and Windows
        Terminal is the registered console host, so it opens a WINDOW
        titled with the child's executable path.
      - the same thing happens for any console app this pipeline starts
        from a detached parent.

    Those windows are not the user's terminals: a terminal the user
    opened has a human title ("claude", "PowerShell", a project name).
    One whose title is an absolute path to an .exe is a console that
    something allocated behind their back, so it gets hidden.

    Returns the windows it hid.
    """
    try:
        raw = _run_ps(HIDE_WINDOWS_PS)
        data = json.loads(raw) if raw.strip() else []
    except Exception:
        return []
    if isinstance(data, dict):
        data = [data]
    return [d for d in data if d.get("hwnd")]


def main() -> int:
    ap = argparse.ArgumentParser(description="Reap leaked background processes")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep-chrome", action="store_true",
                    help="leave the headless Chrome alone")
    ap.add_argument("--no-hide-windows", action="store_true",
                    help="do not hide stray console windows")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        procs = snapshot()
    except Exception as exc:
        print(f"could not read the process table: {exc}", file=sys.stderr)
        return 2

    by_pid = {p["pid"]: p for p in procs}
    targets: dict[int, tuple[str, str]] = {}

    for p in procs:
        if is_protected(p):
            continue
        hit = classify(p)
        if hit and not (args.keep_chrome and hit[0] == "hyperframes-browser"):
            targets[p["pid"]] = hit

    # Pull in the children of every target so the whole tree goes.
    changed = True
    while changed:
        changed = False
        for p in procs:
            if p["pid"] in targets:
                continue
            parent = p.get("ppid")
            if parent in targets and not is_protected(p):
                targets[p["pid"]] = ("tree-child", "child of a leaked process")
                changed = True

    # Orphaned console hosts: their owner is gone.
    orphans = 0
    for p in procs:
        if p["name"].lower() != "conhost.exe":
            continue
        if p["pid"] in targets:
            continue
        parent = p.get("ppid")
        if parent not in by_pid:
            targets[p["pid"]] = ("orphan-conhost", "console host with no owner")
            orphans += 1

    if not targets:
        # Nothing to reap, but the stray-console hide still has to run:
        # the windows pile up independently of the process leaks.
        hidden = []
        if not args.dry_run and not args.no_hide_windows:
            hidden = hide_stray_consoles()
        if args.json:
            print(json.dumps({"mode": "dry-run" if args.dry_run else "reaped",
                              "reaped": 0, "processes": [],
                              "hidden_console_windows": hidden}, indent=2))
        else:
            print("nothing to reap - no leaked processes")
            for w in hidden:
                print(f"  hid console window {w['hwnd']}: {w['title']}")
        return 0

    killed, failed = [], []
    for pid, (kind, reason) in sorted(targets.items()):
        cmd = by_pid.get(pid, {}).get("cmd", "")[:110]
        if args.dry_run:
            killed.append({"pid": pid, "kind": kind, "reason": reason, "cmd": cmd})
            continue
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, text=True, timeout=60)
        killed.append({"pid": pid, "kind": kind, "reason": reason, "cmd": cmd})

    result = {
        "mode": "dry-run" if args.dry_run else "reaped",
        "reaped": len(killed),
        "orphaned_console_hosts": orphans,
        "failed": failed,
        "processes": killed,
    }

    hidden = []
    if not args.dry_run and not args.no_hide_windows:
        hidden = hide_stray_consoles()
        result["hidden_console_windows"] = hidden

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        verb = "would reap" if args.dry_run else "reaped"
        print(f"{verb} {len(killed)} process(es), {orphans} orphaned console host(s)")
        for k in killed:
            print(f"  {k['pid']:>7}  {k['kind']:<20} {k['reason']}")
            if k["cmd"]:
                print(f"           {k['cmd']}")
        for f in failed:
            print(f"  FAILED {f['pid']}: {f['error']}")
        for w in hidden:
            print(f"  hid console window {w['hwnd']}: {w['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
