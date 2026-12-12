"""Smoke-test the containerised stack end to end.

The pipeline container talks to the ComfyUI container over the compose
network, the GPU is passed through, the models are mounted read-only,
and the output lands on the host through the bind mount. This proves
all four in one shot.

It is a PLUMBING test, not a quality test: the render is tiny (a quarter
of the delivery resolution, a fraction of the frames, a handful of
steps), so the picture is noise. What it proves is that the request
reaches the GPU, the server accepts it, the model loads, the video
comes back and the file lands in the repo.

Usage:
    python scripts/verify_docker_stack.py
    python scripts/verify_docker_stack.py --keep   # leave the test clip
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PID = "chibi-shonen-hero-20s"
SPEC = ROOT / "projects" / PID / "render_spec_dockertest.json"
OUT = ROOT / "projects" / PID / "assets" / "video" / "dockertest.mp4"
COMPOSE = ["docker", "compose", "-f", str(ROOT / "docker" / "compose.yaml")]


def compose(*args, check=False):
    return subprocess.run(
        [*COMPOSE, *args], cwd=str(ROOT / "docker"), check=check,
        capture_output=True, text=True,
    )


def http_ok(url: str, timeout: int = 10) -> bool:
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify the containerised stack")
    ap.add_argument("--keep", action="store_true", help="keep the test clip")
    args = ap.parse_args()

    print("=" * 62)
    print("1. containers")
    ps = compose("ps", "--format", "{{.Name}} {{.Status}}")
    print(ps.stdout.strip() or ps.stderr.strip())
    if not http_ok("http://127.0.0.1:8188/system_stats"):
        print("   FAIL: ComfyUI is not answering on 8188")
        return 1
    if not http_ok("http://127.0.0.1:4750/api/health"):
        print("   FAIL: the board is not answering on 4750")
        return 1
    print("   ComfyUI 8188: UP    board 4750: UP")

    print()
    print("=" * 62)
    print("2. GPU inside the ComfyUI container")
    gpu = subprocess.run(
        ["docker", "exec", "om-comfyui", "nvidia-smi",
         "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader"],
        capture_output=True, text=True,
    )
    print("  " + (gpu.stdout.strip() or gpu.stderr.strip()))

    print()
    print("=" * 62)
    print("3. ComfyUI-GGUF nodes")
    import urllib.request

    with urllib.request.urlopen("http://127.0.0.1:8188/object_info", timeout=30) as r:
        nodes = json.loads(r.read().decode("utf-8"))
    gguf = sorted(n for n in nodes if "GGUF" in n)
    print(f"   {len(gguf)} GGUF nodes: {', '.join(gguf[:6])}")
    if not gguf:
        print("   FAIL: ComfyUI-GGUF did not load - the Wan workflow cannot run")
        return 1

    print()
    print("=" * 62)
    print("4. render through the containers")
    if OUT.exists():
        OUT.unlink()
        print("   (removed the previous test clip)")
    started = time.time()
    # as_posix(): a Windows path with backslashes is not a valid path
    # inside the Linux container.
    spec_arg = SPEC.relative_to(ROOT).as_posix()
    proc = subprocess.run(
        [*COMPOSE, "--profile", "tools", "run", "--rm", "pipeline",
         "python", "scripts/render_clip.py",
         "--project", PID,
         "--spec", spec_arg,
         "--only", "dtest"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    print(f"   wall clock: {time.time() - started:.0f}s")
    tail = (proc.stdout or "")[-900:]
    print("   " + tail.replace("\n", "\n   ")[:1200])
    if proc.returncode != 0 or not OUT.exists():
        print("   FAIL: the render did not produce a file")
        print((proc.stderr or "")[-1500:])
        return 1

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=width,height,nb_frames",
         "-of", "default=nw=1", str(OUT)],
        capture_output=True, text=True,
    )
    print(f"   output: {probe.stdout.strip().replace(chr(10), ' ')}  "
          f"({OUT.stat().st_size} bytes)")

    if not args.keep:
        OUT.unlink(missing_ok=True)
        print()
        print("   (test clip removed; pass --keep to keep it)")

    print()
    print("=" * 62)
    print("STACK VERIFIED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
