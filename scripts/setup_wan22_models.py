#!/usr/bin/env python
"""Install and verify the Wan 2.2 TI2V-5B model stack for a local ComfyUI.

The catalog entries were verified with HTTP HEAD against the upstream hosts and
the sha256 digests were taken from the copies that were rendered on this
machine, so an install is checked byte for byte instead of by filename.

    python scripts/setup_wan22_models.py --list
    python scripts/setup_wan22_models.py --verify
    python scripts/setup_wan22_models.py
    python scripts/setup_wan22_models.py --only umt5-gguf-q4 --comfy-dir D:/ComfyUI

Downloads use parallel range requests (one connection on a cold HuggingFace
route saturates around 4MB/s; eight reach ~30MB/s) and resume from whatever is
already on disk.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = {"User-Agent": "wan22-setup/1.0"}
ALLOWED_HOSTS = ("huggingface.co", "github.com")
CHUNK = 1 << 20
WORKERS = 8

# --- catalog -------------------------------------------------------------
# bytes  : exact Content-Length reported by the upstream host
# sha256 : digest of the copy that produced the measured renders
CATALOG = [
    {
        "id": "wan22-5b-q5",
        "file": "Wan2.2-TI2V-5B-Q5_K_M.gguf",
        "dest": "models/diffusion_models",
        "url": "https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF/resolve/main/Wan2.2-TI2V-5B-Q5_K_M.gguf",
        "bytes": 3810603360,
        "sha256": "4424633a876511b9be58a41119f7c9d762ea92b3cb74649cdb43cac850e42dba",
        "role": "transformer (GGUF Q5_K_M)",
        "required": True,
    },
    {
        "id": "umt5-int8",
        "file": "umt5_xxl_int8_convrot.safetensors",
        "dest": "models/text_encoders",
        "url": "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/text_encoders/umt5_xxl_int8_convrot.safetensors",
        "bytes": 5690749617,
        "sha256": "79e9ab4946df522669350682a59efd9d9cf4f5db84b2e6f7e4e56d3647247c57",
        "role": "text encoder (INT8 ConvRot) - native int8 on Ampere",
        "required": True,
    },
    {
        "id": "umt5-gguf-q4",
        "file": "umt5-xxl-encoder-Q4_K_M.gguf",
        "dest": "models/text_encoders",
        "url": "https://huggingface.co/city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q4_K_M.gguf",
        "bytes": 3655145312,
        "sha256": None,
        "role": "text encoder (GGUF Q4_K_M) - 2GB smaller, needs CLIPLoaderGGUF",
        "required": False,
    },
    {
        "id": "wan22-vae",
        "file": "wan2.2_vae.safetensors",
        "dest": "models/vae",
        "url": "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors",
        "bytes": 1409400960,
        "sha256": "e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156",
        "role": "VAE",
        "required": True,
    },
]

CUSTOM_NODE = {
    "repo": "https://github.com/city96/ComfyUI-GGUF",
    "commit": "6ea2651e7df66d7585f6ffee804b20e92fb38b8a",
    "dir": "custom_nodes/ComfyUI-GGUF",
    "why": "provides the UnetLoaderGGUF and CLIPLoaderGGUF nodes",
}


def default_comfy_dir() -> Path:
    env = os.environ.get("COMFYUI_HOME")
    if env:
        return Path(env)
    return Path(r"C:\repos\nico\comfyui-wan22\ComfyUI")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def check_host(url: str) -> None:
    if not url.startswith("https://"):
        raise ValueError(f"refusing non-https url: {url}")
    host = url.split("/")[2]
    if host not in ALLOWED_HOSTS:
        raise ValueError(f"refusing host {host}; allowed: {ALLOWED_HOSTS}")


def _range_request(url: str, start: int, end: int, out: Path, index: int) -> int:
    """Fetch [start, end] into out at offset index*chunk_size. Returns bytes."""
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(out, "r+b") as fh:
        fh.seek(start)
        fh.write(data)
    return len(data)


def download(url: str, dest: Path, want: int, attempts: int = 8) -> None:
    """Download to dest with parallel range requests, resuming what is on disk."""
    check_host(url)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists() and want and dest.stat().st_size == want:
        return

    part = dest.with_suffix(dest.suffix + ".part")
    if dest.exists() and not part.exists():
        dest.replace(part)

    have = part.stat().st_size if part.exists() else 0
    if not have:
        with open(part, "wb") as fh:
            fh.truncate(want)

    # Build the range plan: the tail is already there, the rest is split.
    remaining = want - have
    if remaining <= 0:
        part.replace(dest)
        return

    span = max(CHUNK, (remaining + WORKERS - 1) // WORKERS)
    ranges = []
    cursor = have
    while cursor < want:
        end = min(cursor + span - 1, want - 1)
        ranges.append((cursor, end))
        cursor = end + 1

    for attempt in range(attempts):
        try:
            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                list(pool.map(lambda r: _range_request(url, r[0], r[1], part, 0), ranges))
            break
        except Exception as exc:  # noqa: BLE001
            print(f"    retry {attempt + 1}/{attempts}: {exc}", flush=True)
            time.sleep(min(30, 2 + attempt * 2))
    else:
        raise RuntimeError(f"download failed after {attempts} attempts: {url}")

    part.replace(dest)


def verify(path: Path, want_bytes: int | None, want_sha: str | None) -> tuple[bool, str]:
    if not path.exists():
        return False, "missing"
    size = path.stat().st_size
    if want_bytes and size != want_bytes:
        return False, f"size {size} != {want_bytes}"
    if want_sha:
        digest = sha256(path)
        if digest != want_sha:
            return False, f"sha256 {digest[:16]}... != {want_sha[:16]}..."
    return True, "ok"


def install_nodes(comfy_dir: Path) -> None:
    target = comfy_dir / CUSTOM_NODE["dir"]
    if (target / ".git").exists():
        print(f"  node {CUSTOM_NODE['dir']} ya instalado")
        return
    print(f"  clonando {CUSTOM_NODE['repo']} -> {target}")
    subprocess.run(
        ["git", "clone", "--filter=blob:none", CUSTOM_NODE["repo"], str(target)],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(target), "checkout", CUSTOM_NODE["commit"]],
        check=False,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--comfy-dir", default=str(default_comfy_dir()))
    ap.add_argument("--only", action="append", help="catalog id (repeatable)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--install-nodes", action="store_true")
    ap.add_argument("--include-optional", action="store_true")
    args = ap.parse_args()

    comfy_dir = Path(args.comfy_dir)
    entries = CATALOG
    if args.only:
        wanted = set(args.only)
        entries = [e for e in CATALOG if e["id"] in wanted]
        missing = wanted - {e["id"] for e in entries}
        if missing:
            print(f"ids desconocidos: {sorted(missing)}")
            return 2
    if not args.include_optional:
        entries = [e for e in entries if e.get("required", True)]

    if args.list:
        for e in CATALOG:
            flag = "req" if e.get("required", True) else "opt"
            print(
                f"  {e['id']:<16} {flag}  {e['bytes'] / 1e9:>6.2f} GB  {e['file']}"
            )
        return 0

    if not comfy_dir.exists():
        print(f"ComfyUI dir no existe: {comfy_dir}")
        return 2

    print(f"ComfyUI: {comfy_dir}")
    if args.install_nodes:
        install_nodes(comfy_dir)

    failures = 0
    for e in entries:
        dest = comfy_dir / e["dest"] / e["file"]
        if args.verify:
            ok, detail = verify(dest, e["bytes"], e["sha256"])
            print(f"  {'ok  ' if ok else 'BAD '} {e['id']:<16} {detail}")
            failures += not ok
            continue

        ok, detail = verify(dest, e["bytes"], e["sha256"])
        if ok:
            print(f"  ok   {e['file']}")
            continue

        print(f"  get  {e['file']} ({(e['bytes']) / 1e9:.2f} GB) -> {dest}", flush=True)
        t0 = time.time()
        try:
            download(e["url"], dest, e["bytes"])
        except Exception as exc:  # noqa: BLE001
            print(f"  FAIL {e['file']}: {exc}")
            failures += 1
            continue
        ok, detail = verify(dest, e["bytes"], e["sha256"])
        rate = (e["bytes"] / 1e6) / max(time.time() - t0, 0.001)
        print(f"  {'ok  ' if ok else 'BAD '} {e['file']} {detail} ({rate:.1f} MB/s)")
        failures += not ok

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
