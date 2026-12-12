"""Start and supervise a local ComfyUI server for Wan 2.2 renders.

Why a supervisor
----------------
ComfyUI is a long-lived server. A local video render talks to it over
HTTP and can take 20+ minutes per clip, so the server has to outlive
whatever shell happened to start it.

When ComfyUI was started from an agent-owned background shell it died with
that shell the first time the agent harness restarted - exit code
``0x40010004`` (``DBG_TERMINATE_PROCESS``) - taking an in-flight render
down with it. The server had not crashed; it had been killed by accident.

This supervisor starts the server *detached* (see ``scripts/detach.py``),
records the PID in a file, and can report on it later. ``--wait-ready``
blocks until the server answers, which is what a render needs.

Usage
-----
    python scripts/comfyui_service.py start --wait-ready
    python scripts/comfyui_service.py status
    python scripts/comfyui_service.py stop
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from scripts.detach import is_alive, spawn_detached, stop  # noqa: E402

DEFAULT_COMFY_ROOT = Path(r"C:\repos\nico\comfyui-wan22\ComfyUI")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8188


def _state_dir() -> Path:
    base = os.environ.get("OPENMONTAGE_RUNTIME_DIR")
    if base:
        return Path(base)
    return REPO / ".runtime"


def _pid_file() -> Path:
    return _state_dir() / "comfyui.json"


def _log_file() -> Path:
    return _state_dir() / "comfyui.log"


def _python_for(root: Path) -> Path:
    """The interpreter that has torch + CUDA + ComfyUI's dependencies."""
    venv = root / ".venv" / "Scripts" / "python.exe"
    if venv.exists():
        return venv
    return Path(sys.executable)


def server_url(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> str:
    return f"http://{host}:{port}"


def is_ready(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, timeout: float = 5.0) -> bool:
    """True when the server answers /system_stats."""
    import requests

    try:
        resp = requests.get(f"{server_url(host, port)}/system_stats", timeout=timeout)
        return resp.status_code == 200
    except Exception:
        return False


def read_state() -> dict:
    path = _pid_file()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def write_state(state: dict) -> None:
    path = _pid_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def start(args: argparse.Namespace) -> int:
    root = Path(args.comfy_root)
    if not (root / "main.py").exists():
        print(json.dumps({
            "ok": False,
            "error": f"no main.py under {root}",
        }, indent=2))
        return 2

    if is_ready(args.host, args.port):
        state = read_state()
        state.update({"ok": True, "already_running": True, "url": server_url(args.host, args.port)})
        write_state(state)
        print(json.dumps(state, indent=2))
        return 0

    state = read_state()
    old_pid = state.get("pid")
    if old_pid and is_alive(int(old_pid)):
        state.update({"ok": False, "error": f"pid {old_pid} alive but not answering"})
        write_state(state)
        print(json.dumps(state, indent=2))
        return 2

    python = _python_for(root)
    command = [
        str(python),
        "main.py",
        "--listen", args.host,
        "--port", str(args.port),
        "--disable-auto-launch",
    ]

    info = spawn_detached(command, _log_file(), cwd=str(root))
    state = {
        **info,
        "ok": True,
        "url": server_url(args.host, args.port),
        "root": str(root),
        "python": str(python),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    write_state(state)

    if args.wait_ready:
        deadline = time.time() + args.wait_timeout
        while time.time() < deadline:
            if is_ready(args.host, args.port):
                state["ready"] = True
                state["ready_after_s"] = round(args.wait_timeout - (deadline - time.time()), 1)
                write_state(state)
                print(json.dumps(state, indent=2))
                return 0
            if not is_alive(int(info["pid"])):
                state["ok"] = False
                state["error"] = "server process exited during startup"
                state["ready"] = False
                write_state(state)
                print(json.dumps(state, indent=2))
                return 2
            time.sleep(2)
        state["ok"] = False
        state["error"] = f"server not ready within {args.wait_timeout}s"
        state["ready"] = False
        write_state(state)
        print(json.dumps(state, indent=2))
        return 2

    print(json.dumps(state, indent=2))
    return 0


def status(args: argparse.Namespace) -> int:
    state = read_state()
    pid = state.get("pid")
    ready = is_ready(args.host, args.port)
    out = {
        "pid": pid,
        "alive": bool(pid) and is_alive(int(pid)),
        "ready": ready,
        "url": server_url(args.host, args.port),
        "log": str(_log_file()),
    }
    if not ready:
        out["log_tail"] = _tail(_log_file(), 25)
    print(json.dumps(out, indent=2))
    return 0 if ready else 1


def stop_server(args: argparse.Namespace) -> int:
    state = read_state()
    pid = state.get("pid")
    if not pid:
        print(json.dumps({"ok": True, "stopped": True, "note": "no pid recorded"}))
        return 0
    ok = stop(int(pid), force=True)
    state["ok"] = ok
    state["stopped"] = ok
    write_state(state)
    print(json.dumps({"pid": pid, "stopped": ok}, indent=2))
    return 0 if ok else 1


def _tail(path: Path, lines: int) -> list[str]:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    return content[-lines:]


def main() -> int:
    ap = argparse.ArgumentParser(description="Manage the local ComfyUI server")
    ap.add_argument("action", choices=["start", "status", "stop"])
    ap.add_argument("--comfy-root", default=str(DEFAULT_COMFY_ROOT))
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--wait-ready", action="store_true")
    ap.add_argument("--wait-timeout", type=float, default=180.0)
    args = ap.parse_args()

    if args.action == "start":
        return start(args)
    if args.action == "status":
        return status(args)
    return stop_server(args)


if __name__ == "__main__":
    raise SystemExit(main())
