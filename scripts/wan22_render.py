#!/usr/bin/env python
"""Render a clip with Wan 2.2 TI2V-5B through the local ComfyUI.

This is the command line surface that both Claude Code and OpenCode drive.
The agents do not speak to ComfyUI directly: they run this script, read the
JSON result and decide what to do next.

    python scripts/wan22_render.py --prompt "a neon-lit rainy street" \
        --orientation portrait --tier quality --out out/clip.mp4

    python scripts/wan22_render.py --prompt "slow push-in on a coffee cup" \
        --orientation portrait --tier preview --out out/draft.mp4

    python scripts/wan22_render.py --prompt "the character turns to camera" \
        --operation image_to_video --ref assets/first_frame.png \
        --orientation portrait --tier quality --out out/clip.mp4

Exit code 0 means the file was rendered, 2 means the render failed and the
JSON on stdout carries the reason.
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
os.chdir(REPO)

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - the venv always has it
    load_dotenv = None

if load_dotenv:
    load_dotenv(REPO / ".env")

from tools.tool_registry import ToolRegistry  # noqa: E402

TOOL_NAME = "wan22_5b_gguf_video"


def build_tool():
    registry = ToolRegistry()
    registry.discover("tools")
    tool = registry.get(TOOL_NAME)
    if tool is None:
        print(
            json.dumps(
                {
                    "success": False,
                    "error": f"tool {TOOL_NAME} not found in the registry",
                }
            )
        )
        raise SystemExit(2)
    return tool


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--operation", default="text_to_video",
                    choices=["text_to_video", "image_to_video"])
    ap.add_argument("--ref", help="first-frame image for image_to_video")
    ap.add_argument("--orientation", choices=["landscape", "portrait", "square"])
    ap.add_argument("--tier", choices=["preview", "draft", "quality"],
                    help="cost preset; ignored when --frames/--steps are given")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--frames", type=int, dest="num_frames")
    ap.add_argument("--steps", type=int)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--cfg", type=float)
    ap.add_argument("--tiled", action="store_true",
                    help="tiled VAE decode, lower peak VRAM")
    ap.add_argument("--out", help="output mp4 path")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--info", action="store_true",
                    help="print the tool contract and exit")
    args = ap.parse_args()

    tool = build_tool()

    if args.info:
        print(json.dumps(tool.get_info(), indent=2, default=str))
        return 0

    status = str(tool.get_status())
    if "AVAILABLE" not in status.upper():
        print(json.dumps({
            "success": False,
            "error": f"tool status is {status}",
            "hint": "is ComfyUI running on COMFYUI_VIDEO_SERVER_URL?",
        }, indent=2))
        return 2

    payload = {
        "prompt": args.prompt,
        "operation": args.operation,
        "timeout_seconds": args.timeout,
    }
    for key in ("orientation", "quality_tier", "width", "height", "num_frames", "steps"):
        src = {"quality_tier": "tier"}.get(key, key)
        val = getattr(args, src, None)
        if val is not None:
            payload[key] = val
    if args.seed is not None:
        payload["seed"] = args.seed
    if args.cfg is not None:
        payload["cfg"] = args.cfg
    if args.tiled:
        payload["tiled_decode"] = True
    if args.ref:
        payload["reference_image_path"] = args.ref
    if args.out:
        payload["output_path"] = args.out

    t0 = time.time()
    result = tool.execute(payload)
    elapsed = round(time.time() - t0, 1)

    data = dict(result.data or {})
    data.pop("prompt", None)
    out_path = data.get("output")
    if out_path:
        out_path = str(Path(out_path).resolve())
    out = {
        "success": result.success,
        "wall_s": elapsed,
        "output": out_path,
        "width": data.get("width"),
        "height": data.get("height"),
        "num_frames": data.get("num_frames"),
        "steps": data.get("steps"),
        "quality_tier": data.get("quality_tier"),
        "tiled_decode": data.get("tiled_decode"),
        "duration_seconds": data.get("duration_seconds"),
        "codec": data.get("video_codec"),
        "size_bytes": data.get("file_size_bytes"),
        "timing": data.get("timing"),
        "seed": result.seed,
        "error": result.error,
    }
    print(json.dumps(out, indent=2, default=str))
    return 0 if result.success else 2


if __name__ == "__main__":
    raise SystemExit(main())
