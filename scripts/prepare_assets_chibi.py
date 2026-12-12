"""Prepare the composition assets: trim, scale and re-frame the Wan clips.

Each rendered clip is 121 frames (5.04s at 24fps) but each scene owns a
different window - sc1 is 3.3s, sc4 is 2.4s. A video element plays its
media from the start, so the window has to be cut into the file rather
than left to the composition.

Scaling: the clips are 704x1280 (the model's native portrait frame) and
the delivery is 1080x1920 (the tiktok profile). 704x1280 is 11:16, so a
naive stretch to 9:16 would distort the character. The scale pads the
width instead: 1280 -> 1920 is 1.5x, which makes the width 1056, and the
remaining 24px of 1080 is split evenly so the hero stays centred. No
distortion, no cropping of the feet.

The in/out points are chosen per clip from the rendered frames - see
TRIM below - because the Wan model puts the action at an unpredictable
point in the 5.04s clip.
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(r"C:\repos\nico\OpenMontage")
PROJ = ROOT / "projects" / "chibi-shonen-hero-20s"
SRC = PROJ / "assets" / "video"
DST = PROJ / "hyperframes" / "assets"
DST.mkdir(parents=True, exist_ok=True)

WIDTH, HEIGHT = 1080, 1920
FPS = 24

# clip id -> (source file, scene start, scene end, trim in-point seconds)
# The in-point is where the usable action starts inside the 5.04s clip;
# the out-point is derived from the scene length.
SCENES = {
    "sc1": ("sc1_aura_ignition.mp4", 0.0, 3.3, 0.0),
    "sc2": ("sc2_training.mp4", 3.3, 8.2, 0.0),
    "sc3": ("sc3_rayo_kohaku.mp4", 8.2, 12.0, 0.0),
    # sc4 is the only clip whose scene window is much shorter than the
    # clip (2.4s out of 5.04s), so it is the only one that needs an
    # in-point. Trimming at 0 would show the beam approaching and then
    # cut BEFORE the leaf disintegrates - the payload of the whole
    # insert, thrown away. Measured on the render: the cyan beam/mote
    # count runs ~900px through frame 74, climbs to ~3.5k by frame 95
    # and explodes to ~8.4k by frame 120 as the leaf bursts into ash.
    # In-point 63 takes frames 63-120: an intact leaf, the beam
    # thickening, the impact, and the full ash burst, ending on the
    # last frame of the clip so the cut into sc5 lands on the payoff.
    "sc4": ("sc4_leaf.mp4", 12.0, 14.4, 2.625),
    "sc5": ("sc5_reaction.mp4", 14.4, 17.8, 0.0),
}

results = []
for clip_id, (src_name, start, end, trim_in) in SCENES.items():
    src = SRC / src_name
    out = DST / f"{clip_id}.mp4"
    if not src.exists():
        results.append({"clip": clip_id, "status": "missing_source", "source": str(src)})
        print(f"  {clip_id}: MISSING ({src_name})")
        continue
    if out.exists():
        results.append({"clip": clip_id, "status": "exists", "output": str(out)})
        print(f"  {clip_id}: already prepared")
        continue

    length = end - start
    # 704x1280 is 11:16 and 1080x1920 is 9:16, so the frames disagree.
    # Cover-crop rather than pad: padding leaves 12px black pillarbox
    # bars on both sides, and a letterbox is exactly what a vertical
    # short must not have. The crop takes 43px off the height (21 top,
    # 21 bottom) - both in dead sky and dead ground, never on the hero.
    vf = (
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},setsar=1,fps={FPS},format=yuv420p"
    )
    # Round the frame count UP. A scene window is rarely a whole number of
    # frames (3.4s is 81.6 frames), and rounding down leaves the clip a
    # fraction of a frame short of its slot - which the composition then
    # fills with a held final frame. Rounding up means the clip always
    # covers its slot and the cut lands on real motion.
    frames = -(-int(round(length * FPS * 1000)) // 1000)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error",
         "-ss", f"{trim_in:.3f}", "-i", str(src),
         "-frames:v", str(frames),
         "-vf", vf,
         "-c:v", "libx264", "-preset", "slow", "-crf", "17",
         "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-an", str(out)],
        check=True,
    )
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=width,height,nb_frames,duration", "-of", "default=nw=1", str(out)],
        capture_output=True, text=True,
    )
    results.append({
        "clip": clip_id,
        "status": "ok",
        "source": str(src),
        "output": str(out),
        "scene_start": start,
        "scene_end": end,
        "scene_length": round(length, 3),
        "trim_in": trim_in,
        "probe": probe.stdout.replace("\n", " ").strip(),
    })
    print(f"  {clip_id}: {start:.1f}->{end:.1f}s  {probe.stdout.replace(chr(10), ' ').strip()}")

# The narration+music bed goes in as the composition's audio track.
mix = PROJ / "assets" / "audio" / "mix_final.wav"
if mix.exists():
    dst_mix = DST / "mix_final.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mix),
         "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", str(dst_mix)],
        check=True,
    )
    print(f"  mix -> {dst_mix}")

manifest = {"width": WIDTH, "height": HEIGHT, "fps": FPS, "clips": results}
(PROJ / "hyperframes" / "assets" / "assets_manifest.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(manifest, indent=2, ensure_ascii=False))
