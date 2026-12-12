"""Run the OpenMontage stack in containers instead of on the host.

WHAT THIS IS FOR

The host used to carry:
  - a 24GB ComfyUI checkout with its own virtualenv and torch build
  - the Backlot board, as a host python process
  - a node toolchain plus a browser daemon per render
  - and a console window for every one of those

``docker compose`` moves all of it into containers. The GPU is passed
through, the models are mounted read-only, and the host keeps the repo
and nothing else.

THE SWITCH

The host services and the containers want the SAME PORTS (8188 for
ComfyUI, 4750 for the board), so exactly one of them can be up at a
time. This script makes that switch explicit instead of leaving it to a
"address already in use" error at 2am:

    python scripts/docker_stack.py stop-host   # free the ports
    python scripts/docker_stack.py up          # start the containers
    python scripts/docker_stack.py status
    python scripts/docker_stack.py start-host  # back to the old way
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSE_DIR = ROOT / "docker"
COMPOSE_FILE = COMPOSE_DIR / "compose.yaml"
RUNTIME = ROOT / ".runtime"


def compose(*args, check=True, capture=True):
    """Run a docker compose command in the docker/ directory."""
    cmd = ["docker", "compose", "-f", str(COMPOSE_FILE), *args]
    return subprocess.run(
        cmd, cwd=str(COMPOSE_DIR), check=check,
        capture_output=capture, text=True,
    )


def host_service(name: str):
    """Report on a host service managed by this repo.

    The pid file is not trusted: the board's pid file records the
    ``backlot open`` helper, not the server that actually holds the
    port. So the process table is searched for the real thing.
    """
    # Every marker has to be present - the command line has other
    # arguments in between, so a joined needle does not match.
    markers = {
        "comfyui": ("main.py", "--port", "8188"),
        "board": ("backlot", "serve"),
    }
    if name not in markers:
        return None

    needles = markers[name]
    found = []
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' } | "
        "ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }"
    )
    encoded = __import__("base64").b64encode(script.encode("utf-16-le")).decode("ascii")
    out = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, text=True, creationflags=0x08000000,
    ).stdout
    for line in out.splitlines():
        if "|" not in line:
            continue
        pid_s, _, cmd = line.partition("|")
        low = cmd.lower()
        if all(n.lower() in low for n in needles):
            try:
                found.append(int(pid_s.strip()))
            except ValueError:
                continue

    info = {"service": name, "running": bool(found), "pids": found}
    if name == "comfyui":
        info["pid"] = found[0] if found else None
    else:
        info["pid"] = found[0] if found else None
    return info


def stop_host(name: str) -> bool:
    """Stop a host service so the containers can take its port."""
    info = host_service(name) or {}
    pids = info.get("pids") or ([info["pid"]] if info.get("pid") else [])
    if not pids:
        print(f"  no host {name} process found")
        return False
    for pid in pids:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, text=True)
    print(f"  stopped {len(pids)} host {name} process(es)")
    return True


def start_host(name: str) -> bool:
    if name == "comfyui":
        script = ROOT / "scripts" / "comfyui_service.py"
        if not script.exists():
            return False
        subprocess.run([sys.executable, str(script), "start", "--wait-ready"],
                       cwd=str(ROOT), capture_output=True, text=True)
        return True
    if name == "board":
        from scripts.detach import spawn_detached  # noqa: PLC0415

        RUNTIME.mkdir(parents=True, exist_ok=True)
        spawn_detached([sys.executable, "-m", "backlot", "serve", "--port", "4750"],
                       RUNTIME / "backlot.log", cwd=str(ROOT))
        return True
    return False


def wait_for(url: str, timeout: int = 180) -> bool:
    """Poll an HTTP endpoint until it answers."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status < 500:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(3)
    return False


def cmd_up(args):
    if args.stop_host:
        for svc in ("comfyui", "board"):
            print(f"stopping host {svc} to free its port")
            stop_host(svc)
    print("starting containers")
    result = compose("up", "-d", *args.services)
    print(result.stdout or result.stderr)
    if "comfyui" in args.services:
        print("waiting for ComfyUI to be healthy...")
        ok = wait_for("http://127.0.0.1:8188/system_stats", timeout=300)
        print("  ComfyUI:", "UP" if ok else "NOT RESPONDING")
    if "board" in args.services:
        ok = wait_for("http://127.0.0.1:4750/api/health", timeout=120)
        print("  board  :", "UP" if ok else "NOT RESPONDING")
    return 0


def cmd_down(args):
    result = compose("down", *([] if args.volumes else []))
    print(result.stdout or result.stderr)
    return 0


def cmd_status(args):
    print("=== containers ===")
    result = compose("ps", check=False)
    print(result.stdout or result.stderr)
    print()
    print("=== host services ===")
    for svc in ("comfyui", "board"):
        info = host_service(svc)
        state = "running" if info.get("running") else "stopped"
        extra = f" (pid {info['pid']})" if info.get("pid") else ""
        print(f"  {svc:10s} {state}{extra}")
    print()
    print("=== endpoints ===")
    for name, url in (("comfyui", "http://127.0.0.1:8188/system_stats"),
                      ("board", "http://127.0.0.1:4750/api/health")):
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                print(f"  {name:10s} HTTP {r.status}  {url}")
        except Exception as exc:  # noqa: BLE001
            print(f"  {name:10s} DOWN  {url}  ({type(exc).__name__})")
    return 0


def cmd_logs(args):
    result = compose("logs", "-f", *args.services)
    print(result.stdout or result.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the OpenMontage stack in containers")
    sub = ap.add_subparsers(dest="cmd", required=True)

    up = sub.add_parser("up", help="start the containers")
    up.add_argument("services", nargs="*", default=["comfyui", "board"])
    up.add_argument("--stop-host", action="store_true",
                    help="stop the host services first so the ports are free")
    up.set_defaults(func=cmd_up)

    down = sub.add_parser("down", help="stop the containers")
    down.add_argument("--volumes", action="store_true",
                      help="also delete the named volumes")
    down.set_defaults(func=cmd_down)

    st = sub.add_parser("status", help="what is running where")
    st.set_defaults(func=cmd_status)

    lg = sub.add_parser("logs", help="follow the container logs")
    lg.add_argument("services", nargs="*", default=["comfyui", "board"])
    lg.set_defaults(func=cmd_logs)

    sh = sub.add_parser("stop-host", help="stop the host services")
    sh.add_argument("services", nargs="*", default=["comfyui", "board"])
    sh.set_defaults(func=lambda a: (print("\n".join(
        f"  {s}: {'stopped' if stop_host(s) else 'not stopped'}" for s in a.services)), 0)[1])

    stt = sub.add_parser("start-host", help="start the host services again")
    stt.add_argument("services", nargs="*", default=["comfyui", "board"])
    stt.set_defaults(func=lambda a: (print("\n".join(
        f"  {s}: {'started' if start_host(s) else 'not started'}" for s in a.services)), 0)[1])

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
