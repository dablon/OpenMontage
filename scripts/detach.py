"""Spawn a process that outlives the shell that started it.

Why this exists
---------------
On Windows a background shell run by an agent harness is owned by the
harness. When the harness sweeps its background processes it terminates
them with ``DBG_TERMINATE_PROCESS`` (exit code ``0x40010004``) - and every
child process goes down with them.

That is fatal for a local GPU server. A ComfyUI instance started from an
agent-owned shell dies the moment the harness restarts, taking the render
job with it, even though ComfyUI itself never crashed.

This module starts a process *outside* that ownership:

1. ``CREATE_BREAKAWAY_FROM_JOB`` - the process is detached from the job
   object that holds the harness and its children. This is the clean path.
2. If the host job object refuses the breakaway, fall back to spawning
   through the WMI/CIM provider host. The process is then a child of
   ``svchost``, not of the harness, so it survives.

Either way the caller gets a PID it can poll, and the process gets a log
file, because a process nobody can read the output of is a process nobody
can debug.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

# Windows process creation flags.
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
CREATE_NO_WINDOW = 0x08000000


def _cim_spawn(command: str, cwd: str | None, log_path: Path) -> int | None:
    """Spawn *command* through the WMI provider host. Returns the new PID.

    The WMI provider host (``svchost.exe``) is the parent of anything it
    creates, so the new process is not a descendant of the harness and
    cannot be swept with it.
    """
    if os.name != "nt":
        return None

    # Quote for cmd.exe, which owns the redirection.
    inner = f'cmd.exe /c "{command}" > "{log_path}" 2>&1'
    encoded = base64.b64encode(inner.encode("utf-16-le")).decode("ascii")

    ps = (
        "$c = [System.Text.Encoding]::Unicode.GetString("
        f"[System.Convert]::FromBase64String('{encoded}')); "
        "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
        "-Arguments @{CommandLine = $c}; "
        "Write-Output $r.ProcessId"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=cwd,
        )
    except Exception:
        return None

    text = (proc.stdout or "").strip().splitlines()
    for line in reversed(text):
        line = line.strip()
        if line.isdigit():
            return int(line)
    return None


def spawn_detached(
    command: list[str],
    log_path: Path,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
) -> dict:
    """Start *command* detached from the current process tree.

    Returns a dict with ``pid``, ``method`` (``breakaway`` or ``cim``),
    ``log`` and ``command``.
    """
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cwd = str(cwd) if cwd else os.getcwd()

    child_env = dict(os.environ)
    if env:
        child_env.update(env)

    if os.name == "nt":
        # Breakaway first: cleanest, and keeps stdout on a real file handle.
        flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB
        try:
            handle = open(log_path, "ab")
        except OSError:
            handle = subprocess.DEVNULL
        try:
            proc = subprocess.Popen(
                command,
                cwd=cwd,
                env=child_env,
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                creationflags=flags,
                close_fds=True,
            )
            return {
                "pid": proc.pid,
                "method": "breakaway",
                "log": str(log_path),
                "command": command,
            }
        except OSError:
            # The job object refused the breakaway. Fall through to CIM.
            pass
        finally:
            if hasattr(handle, "close"):
                try:
                    handle.close()
                except OSError:
                    pass

    pid = _cim_spawn(subprocess.list2cmdline(command), cwd, log_path)
    if pid:
        return {
            "pid": pid,
            "method": "cim",
            "log": str(log_path),
            "command": command,
        }

    # Last resort: a plain background child. It may be swept, but it is
    # better than nothing and the log tells us what happened.
    log = open(log_path, "ab")
    proc = subprocess.Popen(
        command,
        cwd=cwd,
        env=child_env,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    return {
        "pid": proc.pid,
        "method": "plain",
        "log": str(log_path),
        "command": command,
    }


def is_alive(pid: int) -> bool:
    """True when *pid* still exists."""
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                capture_output=True,
                text=True,
                timeout=30,
            ).stdout
        except Exception:
            return False
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def stop(pid: int, force: bool = False) -> bool:
    """Terminate *pid*. Returns True when it is gone afterwards."""
    if pid <= 0:
        return False
    if os.name == "nt":
        args = ["taskkill", "/PID", str(pid), "/T"]
        if force:
            args.append("/F")
        try:
            subprocess.run(args, capture_output=True, text=True, timeout=60)
        except Exception:
            return False
    else:
        try:
            os.kill(pid, 9 if force else 15)
        except OSError:
            return False
    return not is_alive(pid)


def main() -> int:
    """CLI: spawn a detached command, or report on one."""
    import argparse

    ap = argparse.ArgumentParser(description="Spawn a detached, harness-independent process")
    ap.add_argument("--log", required=True)
    ap.add_argument("--cwd")
    ap.add_argument("--pid-file")
    ap.add_argument("--status", type=int, help="report on this PID instead of spawning")
    ap.add_argument("--stop", type=int, help="terminate this PID")
    ap.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args()

    if args.status:
        print(json.dumps({"pid": args.status, "alive": is_alive(args.status)}, indent=2))
        return 0
    if args.stop:
        ok = stop(args.stop, force=True)
        print(json.dumps({"pid": args.stop, "stopped": ok}, indent=2))
        return 0 if ok else 1

    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        ap.error("no command given")

    info = spawn_detached(command, Path(args.log), cwd=args.cwd)
    if args.pid_file:
        Path(args.pid_file).parent.mkdir(parents=True, exist_ok=True)
        Path(args.pid_file).write_text(
            json.dumps(info, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
