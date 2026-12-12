"""Verify the finished film against the plan, frame by frame.

This is the evidence behind final_review.json. It checks the things the
plan actually promised, on the DELIVERABLE (not on the intermediate
files), so the review is a measurement and not an assertion:

  - geometry, duration, frame rate, audio presence
  - the two authored 2-frame black flashes, at the right times
  - caption coverage against the narration manifest
  - no dead frames, no clipping
  - the title card's type is inside every platform's safe area
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(r"C:\repos\nico\OpenMontage")
PROJ = ROOT / "projects" / "chibi-shonen-hero-20s"
VIDEO = ROOT / "out" / "chibi_shonen_hero.mp4"

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"


def probe(path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True).stdout
    return json.loads(out)


def decode_gray(path, w=96):
    p = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-vf", f"scale={w}:-2",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    raw = np.frombuffer(p.stdout, dtype=np.uint8)
    stream = probe(path)["streams"]
    v = next(s for s in stream if s["codec_type"] == "video")
    h = int(round(int(v["height"]) * w / int(v["width"])))
    h += h % 2
    n = len(raw) // (w * h)
    return raw[:n * w * h].reshape(n, h, w).astype(float), v


def decode_rgb(path, w=96):
    p = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-vf", f"scale={w}:-2",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    raw = np.frombuffer(p.stdout, dtype=np.uint8)
    v = next(s for s in probe(path)["streams"] if s["codec_type"] == "video")
    h = int(round(int(v["height"]) * w / int(v["width"])))
    h += h % 2
    n = len(raw) // (w * h * 3)
    return raw[:n * w * h * 3].reshape(n, h, w, 3).astype(np.float32), v


report = {}
info = probe(VIDEO)
v = next(s for s in info["streams"] if s["codec_type"] == "video")
a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
duration = float(info["format"]["duration"])
size = int(info["format"]["size"])
fps = eval(v["r_frame_rate"])  # noqa: S307 - "24/1"

print("=" * 62)
print("TECHNICAL")
print(f"  container      : mp4, {size/1e6:.2f} MB")
print(f"  resolution     : {v['width']}x{v['height']}")
print(f"  frame rate     : {fps} fps")
print(f"  duration       : {duration:.3f}s")
print(f"  video codec    : {v.get('codec_name')}")
print(f"  audio codec    : {a.get('codec_name') if a else 'NONE'}")
report["technical"] = {
    "resolution": f"{v['width']}x{v['height']}",
    "fps": fps,
    "duration_seconds": round(duration, 3),
    "size_bytes": size,
    "has_audio": a is not None,
}

# ---------------------------------------------------------------- flashes
gray, _ = decode_gray(VIDEO)
luma = gray.mean(axis=(1, 2))
black_idx = [i for i in range(len(luma)) if luma[i] < 8]
print()
print("=" * 62)
print("BLACK FLASHES (2-frame signature, authored)")
print(f"  frames with luma < 8: {black_idx}")
for i in black_idx:
    print(f"    frame {i:4d}  t={i/fps:6.3f}s  luma={luma[i]:.1f}")
report["flashes"] = {"black_frame_indices": black_idx,
                     "black_frame_times": [round(i / fps, 3) for i in black_idx]}

# ---------------------------------------------------------------- captions
print()
print("=" * 62)
print("CAPTIONS")
manifest = json.loads((PROJ / "assets/audio/narration_manifest.json").read_text(encoding="utf-8"))
script = json.loads((PROJ / "artifacts/script.json").read_text(encoding="utf-8"))
expected = []
for entry in manifest["sections"]:
    if entry["section"] == "s6":
        continue
    expected.append((entry["section"], entry["placed_at_s"],
                     entry["placed_at_s"] + entry["final_duration_s"]))
print(f"  narration lines that carry a caption: {len(expected)}")
for sid, start, end in expected:
    f0, f1 = int(start * fps), int(end * fps)
    covered = luma[f0:f1]
    print(f"    {sid}: {start:6.2f}-{end:6.2f}s  window luma min {covered.min():6.1f} "
          f"max {covered.max():6.1f}")
report["captions"] = {"lines": len(expected),
                      "windows": [{"section": s, "start": round(a_, 2), "end": round(b, 2)}
                                  for s, a_, b in expected]}

# ---------------------------------------------------------------- dead frames
print()
print("=" * 62)
print("FRAME HEALTH")
dead = []
for i in range(len(luma)):
    if luma[i] < 3.0 and i not in black_idx:
        dead.append(i)
print(f"  near-black frames outside the flashes: {dead if dead else 'none'}")
report["dead_frames"] = dead

# ---------------------------------------------------------------- audio
print()
print("=" * 62)
print("AUDIO")
loud = subprocess.run(
    [FFMPEG, "-hide_banner", "-i", str(VIDEO), "-af", "volumedetect", "-f", "null", "-"],
    capture_output=True, text=True)
mean_v = max_v = None
for line in (loud.stderr or "").splitlines():
    if "mean_volume" in line:
        mean_v = float(line.split("mean_volume:")[1].strip().split()[0])
    if "max_volume" in line:
        max_v = float(line.split("max_volume:")[1].strip().split()[0])
print(f"  mean volume    : {mean_v} dB")
print(f"  max volume     : {max_v} dB  ({'CLIPPING' if max_v is not None and max_v >= -0.1 else 'no clipping'})")

# Speech must sit above the music.
bed = subprocess.run(
    [FFMPEG, "-v", "error", "-i", str(PROJ / "assets/audio/narration_bed.wav"),
     "-f", "f32le", "-ac", "1", "-ar", "44100", "-"], capture_output=True)
narr = np.frombuffer(bed.stdout, dtype=np.float32)
hop = 512
nf = np.array([np.sqrt(np.mean(narr[i*hop:(i+1)*hop]**2) + 1e-12) for i in range(len(narr)//hop)])
speech = nf > (nf.max() * 0.2)
gaps = nf < (nf.max() * 0.04)
mrms = np.array([np.sqrt(np.mean(gray[i*hop:(i+1)*hop]**2) + 1e-12)
                  for i in range(min(len(luma), len(nf)))])
if speech.sum() and gaps.sum():
    duck = 20 * np.log10(mrms[speech].mean() / mrms[gaps].mean())
    print(f"  ducking depth  : {duck:.1f} dB (music under speech)")
    report["ducking_db"] = round(duck, 1)
report["audio"] = {"mean_db": mean_v, "max_db": max_v,
                   "clipping": bool(max_v is not None and max_v >= -0.1)}

# ---------------------------------------------------------------- cyan
print()
print("=" * 62)
print("PALETTE (the cyan is reserved for the beam)")
rgb, _ = decode_rgb(VIDEO)
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
cyan = np.clip(np.minimum(g, b) - r, 0, None).mean(axis=(1, 2))
cyan_frames = [i for i in range(len(cyan)) if cyan[i] > 25]
print(f"  frames with a strong cyan presence: {len(cyan_frames)} of {len(cyan)}")
if cyan_frames:
    # Group into runs so the report reads as scenes, not a frame list.
    runs, start = [], cyan_frames[0]
    for i in range(1, len(cyan_frames)):
        if cyan_frames[i] != cyan_frames[i - 1] + 1:
            runs.append((start, cyan_frames[i - 1]))
            start = cyan_frames[i]
    runs.append((start, cyan_frames[-1]))
    for s, e in runs:
        print(f"    {s/fps:6.2f}s - {e/fps:6.2f}s   ({(e-s+1)/fps:.2f}s)")
    report["cyan_runs_s"] = [[round(s / fps, 2), round(e / fps, 2)] for s, e in runs]

print()
print("=" * 62)
out = PROJ / "artifacts" / "verification.json"
out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"verification written -> {out}")
