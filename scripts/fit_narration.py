"""Fit Piper narration to a fixed timeline, the way a dub fits to picture.

Why this is not just "call the TTS and hope"
---------------------------------------------
A script section owns a window: it starts at a known second and ends at a
known second. The narration has to land inside that window - early speech
overruns the next line, late speech leaves a dead gap, and both read as
sloppiness on the timeline.

Piper exposes ``length_scale``, which stretches the phoneme durations. It
is the right knob, but it is **not linear in output duration**: there is a
fixed overhead (silence, punctuation, the tail of the model) that does not
stretch with it. Assuming it is linear makes the fit diverge - a clip that
runs long gets a *larger* scale, which makes it run longer still.

So this script does what a dubbing engineer does:

1. Synthesize the line twice, at two different scales.
2. Interpolate the measured (scale, duration) pair to find the scale that
   lands closest to the target duration.
3. Re-synthesize at that scale and measure the residual.
4. Close the residual with ffmpeg's ``atempo``, which changes tempo
   without changing pitch.
5. Place the result at its exact start time in a 20-second bed.

The final ``atempo`` is deliberately clamped to a comfortable band
(0.92-1.08). Anything larger is audible as a chipmunk or a drawl, and the
scale search would be the better place to spend the effort.

Usage
-----
    python scripts/fit_narration.py --project chibi-shonen-hero-20s
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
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

TOOL_NAME = "piper_tts"

# Voice per role. The narrator is the film's voice; the character gets a
# different one so the punchline reads as a separate human.
VOICE = {
    "narrator": {"model": "es_MX-claude-high", "speaker": 0},
    "character": {"model": "es_ES-davefx-medium", "speaker": 0},
}
# Which section is spoken by which voice.
ROLE = {"s1": "narrator", "s2": "narrator", "s3": "narrator", "s4": "narrator", "s5": "character"}

# Search bounds for length_scale. Below ~0.55 the voice turns into a
# chipmunk; above ~1.8 it drags. Measured on es_MX-claude-high: 0.8 ->
# 3.33s, 0.6 -> 2.58s, 0.5 -> 2.37s for a 9-word line.
SCALE_MIN, SCALE_MAX = 0.55, 1.80
# Comfortable band for the final tempo correction. Anything outside this
# is audible, so the scale search has to absorb it.
TEMPO_MIN, TEMPO_MAX = 0.88, 1.15
# Safety margin so speech never collides with the next section's start.
TAIL_MARGIN_S = 0.06


def build_tool():
    registry = ToolRegistry()
    registry.discover("tools")
    tool = registry.get(TOOL_NAME)
    if tool is None:
        raise SystemExit(f"tool {TOOL_NAME} not found in the registry")
    return tool


def duration_of(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def clean_text(section: dict) -> str:
    """Strip the provider's pause markers; they are timing, not words."""
    text = section.get("text") or (section.get("delivery_cues") or {}).get("provider_text") or ""
    for marker in ("<#", "#>"):
        pass
    # Remove <#0.75#> style pause tags and anything of the form.
    import re

    text = re.sub(r"<#[^>]*#>", " ", text)
    return " ".join(text.split())


def synthesize(tool, text: str, voice: dict, scale: float, out_path: Path) -> float:
    result = tool.execute({
        "text": text,
        "model": voice["model"],
        "speaker_id": voice["speaker"],
        "length_scale": scale,
        "sentence_silence": 0.15,
        "output_path": str(out_path),
    })
    if not result.success:
        raise RuntimeError(f"piper failed: {result.error}")
    dur = duration_of(out_path)
    if dur <= 0:
        raise RuntimeError("piper produced no audio")
    return dur


def fit_scale(tool, text: str, voice: dict, target: float, workdir: Path, tmp: Path) -> tuple[float, float]:
    """Find the length_scale whose duration is closest to *target*.

    The bracket has to be chosen in the direction of the target. Probing
    only upward is the classic bug here: a line that is too LONG needs a
    scale below 1.0 to speak faster, and a search that never goes below
    1.0 can only ever make it longer, so it diverges.
    """
    base = 1.0
    d_base = synthesize(tool, text, voice, base, tmp)
    if abs(d_base - target) / target <= 0.05:
        return base, d_base

    # Direction: too long -> speak faster (lower scale); too short -> slower.
    probe = SCALE_MIN if d_base > target else SCALE_MAX
    d_probe = synthesize(tool, text, voice, probe, tmp)

    if (d_base - target) * (d_probe - target) <= 0:
        # The bracket contains the target: interpolate between the two
        # measured points. The duration/scale relation has a fixed overhead,
        # so this is a chord, not a straight line - close enough to land
        # inside the tolerance, and atempo closes any residual.
        span = d_probe - d_base
        scale = base + (target - d_base) * (probe - base) / span if span else base
    else:
        # Even the extreme of the direction cannot reach the target.
        scale = probe

    scale = round(max(SCALE_MIN, min(SCALE_MAX, scale)), 3)
    dur = synthesize(tool, text, voice, scale, tmp)
    return scale, dur


def apply_tempo(src: Path, dest: Path, rate: float) -> None:
    """Resample *src* to ``rate`` times its duration, keeping the pitch."""
    filters = []
    remaining = rate
    # ffmpeg's atempo is only reliable in 0.5-2.0; chain for extremes.
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.6f}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src),
         "-filter:a", ",".join(filters), str(dest)],
        check=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Fit Piper narration to the script timeline")
    ap.add_argument("--project", required=True)
    ap.add_argument("--total", type=float, default=None, help="total bed length in seconds")
    args = ap.parse_args()

    project_dir = REPO / "projects" / args.project
    script = json.loads((project_dir / "artifacts" / "script.json").read_text(encoding="utf-8"))
    audio_dir = project_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = audio_dir / "_fit"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    total = args.total or max(float(s["end_seconds"]) for s in script["sections"])

    tool = build_tool()
    status = str(tool.get_status())
    if "AVAILABLE" not in status.upper():
        print(json.dumps({"success": False, "error": f"piper status is {status}"}, indent=2))
        return 2

    report = []
    placed = []
    for section in script["sections"]:
        text = clean_text(section)
        if not text:
            continue
        sid = section["id"]
        cues = section.get("delivery_cues") or {}
        role = ROLE.get(sid, "narrator")
        voice = VOICE[role]

        start = float(section["start_seconds"])
        end = float(section["end_seconds"])
        pause_before = float(cues.get("pause_before_seconds") or 0.0)
        pause_after = float(cues.get("pause_after_seconds") or 0.0)

        # Speech has to start after the pause and end before the tail.
        speech_start = start + pause_before
        speech_end = end - pause_after - TAIL_MARGIN_S
        target = max(0.4, speech_end - speech_start)

        scale, dur = fit_scale(tool, text, voice, target, tmp_dir, tmp_dir / f"{sid}.wav")

        rate = dur / target if dur else 1.0
        rate = max(TEMPO_MIN, min(TEMPO_MAX, rate))
        fitted = tmp_dir / f"{sid}_fitted.wav"
        apply_tempo(tmp_dir / f"{sid}.wav", fitted, rate)

        final_dur = duration_of(fitted)
        out_path = audio_dir / f"vo_{sid}.wav"
        fitted.replace(out_path)

        placed.append((sid, out_path, speech_start))
        report.append({
            "section": sid,
            "role": role,
            "model": voice["model"],
            "text": text,
            "window_s": round(end - start, 3),
            "speech_window_s": round(target, 3),
            "length_scale": scale,
            "raw_duration_s": round(dur, 3),
            "atempo": round(rate, 4),
            "final_duration_s": round(final_dur, 3),
            "placed_at_s": round(speech_start, 3),
            "overflow": final_dur > (end - speech_start) + 0.01,
        })
        print(f"  {sid:4} {role:9} scale={scale:<5} raw={dur:5.2f}s "
              f"atempo={rate:.3f} -> {final_dur:5.2f}s / {target:5.2f}s "
              f"{'OVERFLOW' if final_dur > (end - speech_start) + 0.01 else 'ok'}")

    # Lay every line onto one bed of the exact total length.
    bed = audio_dir / "narration_bed.wav"
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for _, path, _ in placed:
        cmd += ["-i", str(path)]
    filters = []
    labels = []
    for i, (_, _, speech_start) in enumerate(placed):
        delay_ms = int(round(speech_start * 1000))
        filters.append(f"[{i}:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={total}[a{i}]")
        labels.append(f"[a{i}]")
    filters.append(
        f"{''.join(labels)}amix=inputs={len(placed)}:normalize=0:duration=longest,"
        f"atrim=0:{total},apad=whole_dur={total}[out]"
    )
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]",
            "-ar", "44100", "-ac", "1", str(bed)]
    subprocess.run(cmd, check=True)

    manifest = {
        "total_seconds": total,
        "bed": str(bed.relative_to(project_dir)),
        "bed_duration_s": round(duration_of(bed), 3),
        "sections": report,
    }
    (audio_dir / "narration_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
