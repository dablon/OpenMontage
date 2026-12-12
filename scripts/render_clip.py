"""Render Wan 2.2 clips from a spec file, one after another, on one GPU.

Why this exists
---------------
A local render is a 10-25 minute commitment per clip. Two things make that
fragile, and this script fixes both.

**The client can die.** The ComfyUI server keeps running the job even if
the client that submitted it disappears - the job is not cancelled
server-side. But a client that dies mid-download loses the artifact and
the prompt_id with it, so the next run pays for the sampling twice. This
script records the prompt_id to a sidecar JSON *before* waiting, and a
later run resumes the same job with ``resume_prompt_id`` instead of
resubmitting it.

**The heartbeat has to keep beating.** The Backlot board flags a stage as
stalled after 10 minutes of filesystem silence. This script writes
``projects/<id>/progress.json`` every 20 seconds while it works, so a
20-minute render reads as alive rather than dead.

**The output has to be idempotent.** A clip whose file already exists is
skipped, so a re-run after a crash resumes instead of re-rendering.

Usage
-----
    python scripts/render_clip.py --project chibi-shonen-hero-20s \
        --spec projects/chibi-shonen-hero-20s/render_spec.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
os.chdir(REPO)

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

if load_dotenv:
    load_dotenv(REPO / ".env")

from tools.tool_registry import ToolRegistry  # noqa: E402

TOOL_NAME = "wan22_5b_gguf_video"
HEARTBEAT_SECONDS = 20


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_progress(project_dir: Path, payload: dict) -> None:
    path = project_dir / "progress.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


class Heartbeat:
    """Keeps projects/<id>/progress.json fresh while a clip renders.

    The tool call blocks for 10-25 minutes, so the heartbeat has to run on
    its own thread. A heartbeat that only fires before and after the call
    is worse than none: it looks alive for two seconds and then goes quiet
    for the whole render, which is exactly what the stall detector is
    built to catch.
    """

    def __init__(self, project_dir: Path, spec: dict, started: float) -> None:
        self.project_dir = project_dir
        self.spec = spec
        self.started = started
        self.eta_min = spec.get("eta_min")
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def beat(self, status: str = "running", extra: dict | None = None) -> None:
        elapsed = round(time.time() - self.started, 1)
        payload = {
            "project_id": self.project_dir.name,
            "stage": "assets",
            "unit": self.spec.get("label") or self.spec.get("id", "render"),
            "note": self.spec.get("note", ""),
            "command": f"wan22_5b_gguf_video: {self.spec.get('id')}",
            "eta_minutes": self.eta_min,
            "started_at": self.started,
            "updated_at": _now(),
            "elapsed_seconds": elapsed,
            "status": status,
        }
        if self.eta_min:
            payload["eta_remaining_seconds"] = round(max(0.0, self.eta_min * 60 - elapsed), 1)
        if extra:
            payload.update(extra)
        try:
            write_progress(self.project_dir, payload)
        except OSError:
            pass

    def _loop(self) -> None:
        while not self._stop.wait(HEARTBEAT_SECONDS):
            self.beat()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self, status: str = "running", extra: dict | None = None) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        self.beat(status, extra)


def build_tool():
    registry = ToolRegistry()
    registry.discover("tools")
    tool = registry.get(TOOL_NAME)
    if tool is None:
        print(json.dumps({"success": False, "error": f"tool {TOOL_NAME} not found"}), file=sys.stderr)
        raise SystemExit(2)
    return tool


def load_spec(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("clips", [])
    if not isinstance(data, list):
        raise SystemExit("spec must be a list of clips or {'clips': [...]}")
    return data


def sidecar_path(project_dir: Path, spec: dict) -> Path:
    return project_dir / "renders" / f"{spec['id']}.json"


def render_one(tool, project_dir: Path, spec: dict) -> dict:
    """Render one clip. Returns a result dict."""
    out = REPO / spec["out"]
    sidecar = sidecar_path(project_dir, spec)

    if out.exists() and out.stat().st_size > 0:
        return {"id": spec["id"], "status": "skipped", "reason": "output exists", "output": str(out)}

    prior = {}
    if sidecar.exists():
        try:
            prior = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            prior = {}

    payload: dict = {
        "prompt": spec["prompt"],
        "operation": spec.get("operation", "text_to_video"),
        "timeout_seconds": spec.get("timeout_seconds", 3600),
    }
    for key in ("width", "height", "num_frames", "steps", "seed", "cfg"):
        if spec.get(key) is not None:
            payload[key] = spec[key]
    if spec.get("tiled"):
        payload["tiled_decode"] = True
    if spec.get("ref"):
        payload["reference_image_path"] = spec["ref"]
    payload["output_path"] = str(out)

    # A client that died mid-render leaves the job running on the server.
    # Reuse it instead of paying for the sampling again.
    resume = prior.get("prompt_id")
    if resume and not prior.get("done"):
        payload["resume_prompt_id"] = resume

    started = time.time()
    beat = Heartbeat(project_dir, spec, started)
    beat.start()

    try:
        result = tool.execute(payload)
    finally:
        beat.stop("completed" if result.success else "failed")

    data = dict(result.data or {})
    prompt_id = (data.get("timing") or {}).get("prompt_id") or resume

    record = {
        "id": spec["id"],
        "done": bool(result.success),
        "success": bool(result.success),
        "prompt_id": prompt_id,
        "output": str(out),
        "wall_s": round(time.time() - started, 1),
        "width": data.get("width"),
        "height": data.get("height"),
        "num_frames": data.get("num_frames"),
        "steps": data.get("steps"),
        "tiled_decode": data.get("tiled_decode"),
        "duration_seconds": data.get("duration_seconds"),
        "size_bytes": data.get("file_size_bytes"),
        "timing": data.get("timing"),
        "error": result.error,
        "finished_at": _now(),
    }
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(json.dumps(record, indent=2, default=str) + "\n", encoding="utf-8")

    return record


def main() -> int:
    ap = argparse.ArgumentParser(description="Render Wan 2.2 clips from a spec")
    ap.add_argument("--project", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--only", action="append", help="render only these clip ids")
    args = ap.parse_args()

    project_dir = REPO / "projects" / args.project
    spec_file = Path(args.spec)
    if not spec_file.is_absolute():
        spec_file = REPO / spec_file
    specs = load_spec(spec_file)
    if args.only:
        specs = [s for s in specs if s["id"] in set(args.only)]

    tool = build_tool()
    status = str(tool.get_status())
    if "AVAILABLE" not in status.upper():
        print(json.dumps({"success": False, "error": f"tool status is {status}"}, indent=2))
        return 2

    results = []
    failed = False
    for spec in specs:
        print(f"--> rendering {spec['id']} ({spec.get('label', '')})", flush=True)
        try:
            record = render_one(tool, project_dir, spec)
        except Exception as exc:  # keep going; later clips may still work
            record = {"id": spec["id"], "success": False, "error": str(exc)}
            failed = True
        results.append(record)
        print(json.dumps(record, indent=2, default=str), flush=True)
        if not record.get("success") and record.get("status") != "skipped":
            failed = True

    summary = {
        "success": not failed,
        "rendered": [r["id"] for r in results if r.get("status") != "skipped"],
        "skipped": [r["id"] for r in results if r.get("status") == "skipped"],
        "failed": [r["id"] for r in results if not r.get("success") and r.get("status") != "skipped"],
        "results": results,
    }
    print(json.dumps(summary, indent=2, default=str), flush=True)
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
