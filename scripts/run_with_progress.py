"""Run a long command while writing a heartbeat into the project directory.

Why
---
Backlot flags an ``in_progress`` stage as stalled after 10 minutes without
filesystem activity. That is a good rule for a wedged agent - but a single
23-minute local video render writes nothing to ``projects/`` the whole time,
so the board cries "STALLED" while the GPU is 100% busy. The board was right
about the silence and wrong about the cause.

This wrapper closes that gap. It runs the command, writes
``projects/<id>/progress.json`` every 20 seconds with the unit, elapsed time
and ETA, and removes the file when the command exits. The heartbeat file both
resets the board's stall clock and gives the board something real to show.

Usage
-----
    python scripts/run_with_progress.py --project <id> --unit "<label>" \
        [--eta-min N] [--state assets] -- <command> [args...]

Exit code is the command's exit code.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HEARTBEAT_SECONDS = 20


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a long command with a project heartbeat")
    parser.add_argument("--project", required=True)
    parser.add_argument("--unit", required=True, help="label for the work unit being run")
    parser.add_argument("--eta-min", type=float, default=None, help="expected minutes")
    parser.add_argument("--state", default="assets", help="which stage this unit belongs to")
    parser.add_argument("--note", default="")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("no command given")

    project_dir = REPO_ROOT / "projects" / args.project
    progress_path = project_dir / "progress.json"
    started = time.time()

    payload = {
        "project_id": args.project,
        "stage": args.state,
        "unit": args.unit,
        "note": args.note,
        "command": " ".join(command),
        "eta_minutes": args.eta_min,
        "started_at": _now(),
        "updated_at": _now(),
        "elapsed_seconds": 0,
        "status": "running",
        "pid": os.getpid(),
    }
    _write(progress_path, payload)

    try:
        proc = subprocess.Popen(command, cwd=REPO_ROOT)
    except Exception as exc:
        payload["status"] = "failed"
        payload["error"] = str(exc)
        _write(progress_path, payload)
        print(f"run_with_progress: could not start {command[0]!r}: {exc}", file=sys.stderr)
        return 127

    try:
        while proc.poll() is None:
            time.sleep(HEARTBEAT_SECONDS)
            payload["elapsed_seconds"] = round(time.time() - started, 1)
            payload["updated_at"] = _now()
            if args.eta_min:
                eta = args.eta_min * 60 - payload["elapsed_seconds"]
                payload["eta_remaining_seconds"] = round(max(0.0, eta), 1)
            try:
                _write(progress_path, payload)
            except OSError:
                pass
    except KeyboardInterrupt:
        proc.terminate()
        payload["status"] = "interrupted"
        payload["elapsed_seconds"] = round(time.time() - started, 1)
        _write(progress_path, payload)
        return 130

    payload["elapsed_seconds"] = round(time.time() - started, 1)
    payload["updated_at"] = _now()
    payload["status"] = "completed" if proc.returncode == 0 else "failed"
    payload["exit_code"] = proc.returncode
    _write(progress_path, payload)
    print(json.dumps({"unit": args.unit, "exit_code": proc.returncode,
                      "elapsed_seconds": payload["elapsed_seconds"]}))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
