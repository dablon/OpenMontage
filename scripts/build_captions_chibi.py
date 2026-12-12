"""Burn the narration captions into the finished video.

The captions are the accessibility layer: they carry the narration, and
they are deliberately NOT the title card. The scene plan says the burned
captions "must never restate" the designed text, so sc6 carries no
caption at all.

Timing comes from the narration manifest, which holds the exact placed
start and the exact fitted duration of every line - the same numbers the
audio bed was built from, so the caption is never a frame off the voice.

Position: 72px type, sitting above the platform UI. The bottom 660px of
a 1080x1920 frame is where TikTok's caption and action buttons live, so
the caption block is anchored with a bottom margin that keeps it clear
of that zone, and the top 240px is left alone.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\repos\nico\OpenMontage")
PROJ = ROOT / "projects" / "chibi-shonen-hero-20s"
AUDIO = PROJ / "assets" / "audio"
OUT = PROJ / "assets" / "captions.ass"

WIDTH, HEIGHT = 1080, 1920
FONT_SIZE = 72
OUTLINE = 5          # a heavy black outline keeps the caption legible
                     # over both the gold aura and the black flash
# Top-anchored, just under the 240px the plan keeps clear at the top.
#
# The bottom is the obvious home for a TikTok caption and it is wrong for
# THIS film: the hero is centred and large in frame, so a caption at the
# bottom lands squarely across his chin and eyes - and the face is the
# whole payload in sc5. The sky above the hero is empty in every shot, so
# the caption goes there.
ALIGNMENT = 8        # ASS alignment 8 = top-centre
MARGIN_V = 270       # for a top-aligned style this is the distance from the top
MARGIN_H = 90
MARGIN_TOP = 240    # the top 240px stays clear

manifest = json.loads((AUDIO / "narration_manifest.json").read_text(encoding="utf-8"))
script = json.loads((PROJ / "artifacts" / "script.json").read_text(encoding="utf-8"))

sections = {s["id"]: s for s in script["sections"]}


def ass_time(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def wrap(text, max_chars=30):
    """Break a line at word boundaries. ASS wraps on its own, but a hard
    break keeps the two short lines of a caption from drifting."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_chars:
            cur = f"{cur} {w}".strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Narration,Arial Black,{FONT_SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,0,0,1,{OUTLINE},2,{ALIGNMENT},{MARGIN_H},{MARGIN_H},{MARGIN_V},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

events = []
for entry in manifest["sections"]:
    sid = entry["section"]
    if sid == "s6":
        continue
    start = entry["placed_at_s"]
    end = start + entry["final_duration_s"]
    text = entry["text"]
    lines = wrap(text, 30)
    body = r"\N".join(lines)
    events.append(
        f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Narration,,"
        f"{MARGIN_H},{MARGIN_H},{MARGIN_V},,{body}"
    )

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(header + "\n".join(events) + "\n", encoding="utf-8")

print(f"wrote {OUT} ({len(events)} cues)")
for e in events:
    print("  " + e[:120])

# The caption font must exist locally: the deliverable must not depend on
# a network fetch for a font that has to be legible. Arial Black ships
# with Windows and is the closest match to the TikTok caption idiom.
print("\nfont availability:")
for face, path in (
    ("Arial Black", r"C:\Windows\Fonts\ariblk.ttf"),
    ("Impact", r"C:\Windows\Fonts\impact.ttf"),
    ("Segoe UI Black", r"C:\Windows\Fonts\seguibl.ttf"),
):
    exists = Path(path).exists()
    print(f"  {face:16}: {'FOUND' if exists else 'missing'}  {path}")
    if not exists and face == "Arial Black":
        raise SystemExit("caption font missing - the deliverable would fall back")
