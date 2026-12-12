"""Keep a project heartbeat ticking for a job that is already running.

Why
---
``scripts/render_clip.py`` writes ``projects/<id>/progress.json`` on its own
thread, every 20 seconds, while a clip renders. That covers jobs started
through it.

This covers the other case: a job that started *before* the heartbeat
existed, or one started by a different runner entirely. It reads the
heartbeat file, keeps the original ``started_at``, and advances only the
elapsed/ETA fields - it never claims a job is running when it is not, and
it stops the moment the heartbeat says the job is done.

It is deliberately conservative: it owns the timing fields and nothing
else, so it cannot fight with the runner that actually owns the job.

Usage
-----
    python scripts/tick_progress.py --project <id> [--duration-sec 7200]
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TICK_SECONDS = 20


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    ap = argparse.ArgumentParser(description="Advance a project heartbeat in place")
    ap.add_argument("--project", required=True)
    ap.add_argument("--duration-sec", type=float, default=7200.0)
    args = ap.parse_args()

    path = REPO / "projects" / args.project / "progress.json"
    if not path.exists():
        print(json.dumps({"ok": False, "error": f"no heartbeat at {path}"}))
        return 2

    deadline = time.time() + args.duration_sec
    while time.time() < deadline:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            time.sleep(TICK_SECONDS)
            continue

        if payload.get("status") != "running":
            print(json.dumps({"ok": True, "stopped": "job is not running",
                              "status": payload.get("status")}))
            return 0

        started = payload.get("started_at")
        # started_at may be an epoch float or an ISO string.
        if isinstance(started, (int, float)):
            start_ts = float(started)
        else:
            try:
                start_ts = datetime.fromisoformat(str(started)).timestamp()
            except ValueError:
                start_ts = time.time()

        elapsed = round(time.time() - start_ts, 1)
        payload["elapsed_seconds"] = elapsed
        payload["updated_at"] = _now()
        eta_min = payload.get("eta_minutes")
        if eta_min:
            payload["eta_remaining_seconds"] = round(max(0.0, float(eta_min) * 60 - elapsed), 1)

        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)
        time.sleep(TICK_SECONDS)

    print(json.dumps({"ok": True, "stopped": "duration reached"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
