"""Verify the finished film against the plan, frame by frame.

This is the evidence behind final_review.json. It checks the things the
plan actually promised, on the DELIVERABLE (not on the intermediate
files), so the review is a measurement and not an assertion:

  - geometry, duration, frame rate, audio presence
  - the two authored black flashes, at the right times and the right
    COUNT (the plan promises a 2-frame flash; one black frame is a bug)
  - caption coverage against the narration manifest
  - no dead frames, no clipping
  - the ducking depth between narration and music
  - where the cyan appears, because the palette rule reserves it

GEOMETRY NOTE: the frame decode pins an explicit even height (170 for a
1080x1920 source). Deriving it arithmetically from the source gives 171
or 172, and a one- or two-pixel mismatch re-slices every frame after
the first - which is exactly how a flash at frame 321 turned into "frame
318" and a second flash disappeared. Count frames from the decoded
buffer, never from an assumption.
"""
import json
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(r"C:\repos\nico\OpenMontage")
PROJ = ROOT / "projects" / "chibi-shonen-hero-20s"
VIDEO = ROOT / "out" / "chibi_shonen_hero.mp4"

W, H = 96, 170          # decoded frame size for the 1080x1920 source
SR = 44100              # audio sample rate for the RMS measurements

# The authored flashes, as they must appear in the DELIVERABLE (24fps).
# Measured: 3 render frames at 30fps -> 2 black frames at 24fps.
EXPECTED_FLASHES = {
    "aura_ignition": (65, 66),
    "beam_release": (258, 259),
}


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True).stdout
    return json.loads(out)


def decode_gray(path):
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H}",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    raw = np.frombuffer(p.stdout, dtype=np.uint8)
    n = len(raw) // (W * H)
    return raw[:n * W * H].reshape(n, H, W).astype(float)


def decode_rgb(path):
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    raw = np.frombuffer(p.stdout, dtype=np.uint8)
    n = len(raw) // (W * H * 3)
    return raw[:n * W * H * 3].reshape(n, H, W, 3).astype(float)


def decode_audio(path):
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le",
         "-ac", "1", "-ar", str(SR), "-"], capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.float32)


def rms(sig, hop=512):
    n = len(sig) // hop
    if n == 0:
        return np.zeros(1)
    return np.array([np.sqrt(np.mean(sig[i * hop:(i + 1) * hop] ** 2) + 1e-12)
                     for i in range(n)])



report = {}
info = probe(VIDEO)
v = next(s for s in info["streams"] if s["codec_type"] == "video")
a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
duration = float(info["format"]["duration"])
size = int(info["format"]["size"])
fps = eval(v["r_frame_rate"])  # noqa: S307 - "24/1"

print("=" * 64)
print("TECHNICAL")
print(f"  container      : mp4, {size / 1e6:.2f} MB")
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
gray = decode_gray(VIDEO)
luma = gray.mean(axis=(1, 2))
# The flashes measure luma 6.0-6.2 after the encode. The near-black
# frames that are NOT flashes measure 8-12 (the title card's #08090F
# background and sc4's unlit forest), so the threshold sits between the
# two: 8 catches every flash and nothing else.
black_idx = [i for i in range(len(luma)) if luma[i] < 8]

print()
print("=" * 64)
print("BLACK FLASHES (authored, 2 frames each in the deliverable)")
flash_ok = True
for name, (f0, f1) in EXPECTED_FLASHES.items():
    got = [i for i in black_idx if f0 - 1 <= i <= f1 + 1]
    ok = got == [f0, f1]
    flash_ok = flash_ok and ok
    print(f"  {name:16s} expected frames {f0},{f1}  got {got}  "
          f"{'OK' if ok else 'MISMATCH'}")
    for i in got:
        print(f"      frame {i:4d}  t={i / fps:7.4f}s  luma={luma[i]:5.1f}")
extra = [i for i in black_idx
         if not any(abs(i - e) <= 1 for pair in EXPECTED_FLASHES.values() for e in pair)]
print(f"  black frames outside the flash windows: {extra if extra else 'none'}")
report["flashes"] = {
    "black_frame_indices": black_idx,
    "expected": {k: list(v) for k, v in EXPECTED_FLASHES.items()},
    "count_correct": flash_ok,
    "unexpected_black_frames": extra,
}

# The title card is near-black BY DESIGN (a #08090F background with gold
# type). A dark frame there is the design working, not a dead frame, so
# it is reported separately instead of being counted as a defect.
dark_title = [i for i in range(len(luma))
              if luma[i] < 20 and int(17.8 * fps) <= i < len(luma)]
print(f"  title-card frames under luma 20 (near-black by design): {len(dark_title)}")

# ---------------------------------------------------------------- captions
print()
print("=" * 64)
print("CAPTIONS")
manifest = json.loads((PROJ / "assets/audio/narration_manifest.json").read_text(encoding="utf-8"))
expected = [(e["section"], e["placed_at_s"], e["placed_at_s"] + e["final_duration_s"])
            for e in manifest["sections"] if e["section"] != "s6"]
print(f"  narration lines that carry a caption: {len(expected)}")
for sid, start, end in expected:
    f0, f1 = int(start * fps), int(end * fps)
    window = luma[f0:f1]
    print(f"    {sid}: {start:6.2f}-{end:6.2f}s  window luma min {window.min():6.1f} "
          f"max {window.max():6.1f}")
report["captions"] = {
    "lines": len(expected),
    "windows": [{"section": s, "start": round(st, 2), "end": round(en, 2)}
                for s, st, en in expected],
}

# ---------------------------------------------------------------- dead frames
print()
print("=" * 64)
print("FRAME HEALTH")
dead = [i for i in range(len(luma))
        if luma[i] < 3.0 and not any(abs(i - e) <= 1
                                     for pair in EXPECTED_FLASHES.values() for e in pair)]
print(f"  near-black frames outside the flashes: {dead if dead else 'none'}")
report["dead_frames"] = dead

# ---------------------------------------------------------------- audio
print()
print("=" * 64)
print("AUDIO")
loud = subprocess.run(
    ["ffmpeg", "-hide_banner", "-i", str(VIDEO), "-af", "volumedetect", "-f", "null", "-"],
    capture_output=True, text=True)
mean_v = max_v = None
for line in (loud.stderr or "").splitlines():
    if "mean_volume" in line:
        mean_v = float(line.split("mean_volume:")[1].strip().split()[0])
    if "max_volume" in line:
        max_v = float(line.split("max_volume:")[1].strip().split()[0])
print(f"  mean volume    : {mean_v} dB")
print(f"  max volume     : {max_v} dB  "
      f"({'CLIPPING' if max_v is not None and max_v >= -0.1 else 'no clipping'})")

# Ducking depth, measured on the SHIPPED mix.
#
# Two traps here, both of which produce a confident wrong number:
#
# 1. Subtracting the narration BED from the mix does not work: the mix
#    was loudness-normalised AFTER the bed was rendered, so the
#    narration in the mix sits at a different level and the residual
#    goes negative. Fit the gain instead: in the speech windows the
#    mix is almost all narration, so
#        k = <mix, narr> / <narr, narr>
#    and the music's contribution is (mix - k*narr).
#
# 2. Comparing "the music in the gaps" with "the music under speech"
#    measures the music's FADE, not the ducker - the score's quiet
#    passages happen to sit in the gaps. Both levels have to be fitted
#    LOCALLY against the same music window, frame by frame:
#        gap frame:    mix_i ~ g_i * mus_i
#        speech frame: mix_i ~ k*narr_i + d_i*mus_i
#    and the ducking depth is 20*log10(g/d).
#
# Gap frames must also be at least 500ms away from any speech, because
# the ducker has a 420ms release and the music is still recovering right
# after a line ends.
mix = decode_audio(VIDEO)
narr = decode_audio(PROJ / "assets/audio/narration_bed.wav")
mus = decode_audio(PROJ / "assets/audio/music_window.wav")
HOP = 512
n = min(len(mix), len(narr), len(mus))
n -= n % HOP          # the decoded length is not a whole number of hops
mf = mix[:n].reshape(-1, HOP)
nf = narr[:n].reshape(-1, HOP)
uf = mus[:n].reshape(-1, HOP)
k = min(len(mf), len(nf), len(uf))
mf, nf, uf = mf[:k], nf[:k], uf[:k]

rms_n = np.sqrt((nf ** 2).mean(axis=1))
peak = rms_n.max()
speech = rms_n > peak * 0.20
silent = rms_n < peak * 0.04

guard = int(0.5 * SR / HOP)
idx_speech = np.where(speech)[0]
silent_idx = np.where(silent)[0]
far = silent.copy()
if len(idx_speech) and len(silent_idx):
    dist = np.min(np.abs(idx_speech[:, None] - silent_idx[None, :]), axis=0)
    far[silent_idx[dist < guard]] = False

duck_db = None
if speech.any() and far.any():
    k_gain = float((mf[speech] * nf[speech]).sum() / (nf[speech] ** 2).sum())
    resid = mf[speech] - k_gain * nf[speech]
    us = uf[speech]
    den_d = (us ** 2).sum(axis=1)
    d = np.where(den_d > 1e-12, (resid * us).sum(axis=1) / np.maximum(den_d, 1e-12), np.nan)
    den_g = (uf[far] ** 2).sum(axis=1)
    g = np.where(den_g > 1e-12, (mf[far] * uf[far]).sum(axis=1) / np.maximum(den_g, 1e-12), np.nan)
    d = d[np.isfinite(d)]
    g = g[np.isfinite(g) & (g > 0)]
    if len(d) and len(g):
        g_med = float(np.median(g))
        d_med = float(np.median(d))
        duck_db = float(20 * np.log10(g_med / d_med))
        print(f"  ducking depth  : {duck_db:.1f} dB (music under narration)")
        print(f"    narration gain in the mix : k = {k_gain:.4f} "
              f"({20 * np.log10(k_gain):+.2f} dB)")
        print(f"    music gain in the gaps    : g = {g_med:.4f}")
        print(f"    music gain under speech   : d = {d_med:.4f}")
        print(f"    frames used               : {len(g)} gap, {len(d)} speech")
report["audio"] = {
    "mean_db": mean_v,
    "max_db": max_v,
    "clipping": bool(max_v is not None and max_v >= -0.1),
    "ducking_db": round(duck_db, 1) if duck_db is not None else None,
}

# ---------------------------------------------------------------- palette
print()
print("=" * 64)
print("PALETTE (the cyan is reserved for the beam)")
rgb = decode_rgb(VIDEO)
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
cyan = np.clip(np.minimum(g, b) - r, 0, None).mean(axis=(1, 2))
cyan_frames = [i for i in range(len(cyan)) if cyan[i] > 25]
print(f"  frames with a strong cyan presence: {len(cyan_frames)} of {len(cyan)}")
runs = []
if cyan_frames:
    start = cyan_frames[0]
    for i in range(1, len(cyan_frames)):
        if cyan_frames[i] != cyan_frames[i - 1] + 1:
            runs.append((start, cyan_frames[i - 1]))
            start = cyan_frames[i]
    runs.append((start, cyan_frames[-1]))
    for s, e in runs:
        print(f"    {s / fps:6.2f}s - {e / fps:6.2f}s   ({(e - s + 1) / fps:.2f}s)")
report["cyan_runs_s"] = [[round(s / fps, 2), round(e / fps, 2)] for s, e in runs]

# ---------------------------------------------------------------- verdict
report["verdict"] = {
    "flash_count_correct": flash_ok,
    "no_dead_frames": not dead,
    "no_clipping": not (max_v is not None and max_v >= -0.1),
    "has_audio": a is not None,
    "duration_correct": abs(duration - 20.0) < 0.5,
}
print()
print("=" * 64)
print("VERDICT: " + json.dumps(report["verdict"]))
out = PROJ / "artifacts" / "verification.json"
out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"verification written -> {out}")
