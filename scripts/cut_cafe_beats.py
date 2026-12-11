"""Cut the five rendered shots into the exact beat lengths the edit needs.

Each source is 121 frames (5.04s). The edit wants 1.8 / 3.8 / 4.3 / 3.0 / 6.1s.
beat5 needs 6.1s from a 5.04s source, so it is time-stretched (setpts) rather
than frozen — a slow push-in reads better than a held frame.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "projects" / "cafe-endgame" / "assets" / "video"
OUT = ROOT / "projects" / "cafe-endgame" / "hyperframes" / "assets"
OUT.mkdir(parents=True, exist_ok=True)

# (beat, source, src_start, out_duration, stretch, grade)
# beat2 was graded hard: the model rendered the city as a LIT skyline, not a
# burning one, and the tail of the clip fell to YAVG 21 (near black) with a
# blue artifact blob. It is therefore used for only its bright head (0-2.4s)
# and pushed toward ember with an eq + colorbalance grade.
#
# beat5 does NOT use shot5_landing: that render came back as a black cup
# silhouette with blue bokeh orbs floating on it, and the landing is the one
# frame where the coffee MUST read. It uses a later, tighter section of the
# hero shot1 render instead, pushed into firelight red. Same cup, later, lit
# by the fire: the rhyme with the opening frame is the point, and the loop
# closes on itself.
BEATS = [
    ("beat1", "shot1_hook.mp4", 0.8, 1.8, False, "eq=contrast=1.06:saturation=1.10:gamma=1.06"),
    ("beat2", "shot2_reveal.mp4", 0.0, 2.4, False,
     "eq=brightness=0.06:contrast=1.18:saturation=1.32:gamma=1.30,colorbalance=rs=0.12:bs=-0.06"),
    ("beat3", "shot3_meteor.mp4", 0.6, 5.7, True, "eq=contrast=1.06:saturation=1.10:gamma=1.06"),
    ("beat4", "shot4_impact.mp4", 0.8, 3.0, False, "eq=contrast=1.06:saturation=1.10:gamma=1.06"),
    ("beat5", "shot1_hook.mp4", 2.9, 6.1, True,
     "eq=contrast=1.12:saturation=1.28:gamma=1.08,colorbalance=rs=0.40:rm=0.26:rh=0.10:bs=-0.26:bm=-0.20:bh=-0.10"),
]

results = []
for beat, source, start, dur, stretch, grade in BEATS:
    src = SRC / source
    if not src.exists():
        print(f"SKIP {beat}: missing {source}")
        results.append({"beat": beat, "ok": False, "error": f"missing {source}"})
        continue

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(src)],
        capture_output=True, text=True,
    )
    src_dur = float(probe.stdout.strip() or 0)
    avail = max(0.0, src_dur - start)

    vf = "setpts=PTS-STARTPTS"
    if stretch and avail > 0:
        # setpts scales frame timestamps, so the duration becomes avail/factor.
        # To stretch 4.44s of source into 6.1s the multiplier must be
        # dur/avail, and the timestamps must be re-zeroed first or the input
        # seek offset shifts the whole clip instead of scaling it.
        factor = dur / avail
        vf = f"setpts=(PTS-STARTPTS)*{factor:.6f}"
    vf = f"{vf},{grade}"

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{start:.3f}", "-i", str(src),
        "-t", f"{dur:.3f}",
        "-vf", vf,
        "-an",
        "-r", "24",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-pix_fmt", "yuv420p",
        str(OUT / f"{beat}.mp4"),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    ok = res.returncode == 0
    out_path = OUT / f"{beat}.mp4"

    if ok and out_path.exists():
        p2 = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,nb_frames,r_frame_rate",
             "-show_entries", "format=duration", "-of", "json", str(out_path)],
            capture_output=True, text=True,
        )
        info = json.loads(p2.stdout or "{}")
        v = (info.get("streams") or [{}])[0]
        results.append({
            "beat": beat, "source": source, "src_start": start,
            "requested_duration": dur, "ok": True,
            "out": str(out_path.relative_to(ROOT)).replace("\\", "/"),
            "width": v.get("width"), "height": v.get("height"),
            "frames": v.get("nb_frames"),
            "duration": round(float((info.get("format") or {}).get("duration", 0)), 3),
            "bytes": out_path.stat().st_size,
        })
        print(f"OK  {beat}: {v.get('width')}x{v.get('height')} "
              f"{v.get('nb_frames')}f "
              f"{round(float((info.get('format') or {}).get('duration', 0)), 3)}s")
    else:
        print(f"FAIL {beat}: {res.stderr[:400]}")
        results.append({"beat": beat, "ok": False, "error": res.stderr[:400]})

(OUT / "beats.json").write_text(
    json.dumps(results, indent=2), encoding="utf-8"
)
print(json.dumps(results, indent=2))
