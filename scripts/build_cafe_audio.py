"""Build the final audio bed for the cafe-endgame cut.

1. music_env.wav — the Pixabay 'Orchestral' track cut into three segments with
   the artistic envelope baked in (quiet intro -> hard stinger at the impact ->
   pulled back for the deadpan landing).
2. mix_final.wav — audio_mixer full_mix: 4 narration sections placed at their
   beat offsets, music underneath, sidechain ducking, loudnorm to -14 LUFS
   (TikTok target).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.tool_registry import registry  # noqa: E402

registry.discover()

AUDIO = ROOT / "projects" / "cafe-endgame" / "assets" / "audio"
MUSIC = ROOT / "projects" / "cafe-endgame" / "assets" / "music"
AUDIO.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- music env
src = MUSIC / "cand_b.mp3"
env_out = MUSIC / "music_env.wav"

# cand_b dynamics: 0-10s mean -27 dB, 40-50s mean -15.6 dB, 50-60s mean -14.1 dB.
# Segment A: the sparse intro under the calm hook (0.0 - 9.9s of the cut).
# Segment B: the climax region cut in hard as the impact stinger (9.9 - 12.9s).
# Segment C: same region, pulled back under the deadpan landing (12.9 - 19.0s).
filt = (
    "[0:a]atrim=0:9.9,asetpts=PTS-STARTPTS,volume=0.42,afade=t=in:st=0:d=1.2[a];"
    "[0:a]atrim=44:47,asetpts=PTS-STARTPTS,volume=1.0,afade=t=out:st=2.85:d=0.15[b];"
    "[0:a]atrim=47:53.1,asetpts=PTS-STARTPTS,volume=0.26,afade=t=out:st=4.1:d=2.0[c];"
    "[a][b][c]concat=n=3:v=0:a=1[out]"
)
cmd = [
    "ffmpeg", "-y", "-v", "error", "-i", str(src),
    "-filter_complex", filt, "-map", "[out]",
    "-ar", "48000", "-ac", "2", str(env_out),
]
res = subprocess.run(cmd, capture_output=True, text=True)
print("music_env:", "ok" if res.returncode == 0 else f"FAIL {res.stderr[:400]}")

# ------------------------------------------------------------- narration mix
# Piper durations: s1 3.736s, s2 ~1.9s, s3 2.171s, s5 2.357s.
# Placed so no two lines overlap, each lands inside its own beat, and the
# impact window (8.7s - 14.2s) is left wordless so the music swell carries it.
NARRATION = [
    ("vo_s1_hook.wav", 0.0),
    ("vo_s2_reveal.wav", 3.9),
    ("vo_s3_peak.wav", 6.5),
    ("vo_s5_landing.wav", 14.2),
]

tracks = []
for name, start in NARRATION:
    path = AUDIO / name
    if not path.exists():
        print(f"MISSING narration: {path}")
        continue
    tracks.append({
        "path": str(path),
        "role": "speech",
        "volume": 1.0,
        "start_seconds": start,
        "fade_in_seconds": 0.05,
        "fade_out_seconds": 0.1,
    })
tracks.append({
    "path": str(env_out),
    "role": "music",
    "volume": 1.0,
    "start_seconds": 0.0,
})

mix_out = AUDIO / "mix_final.wav"
result = registry._tools["audio_mixer"].execute({
    "operation": "full_mix",
    "tracks": tracks,
    "ducking": {
        "enabled": True,
        "music_volume_during_speech": 0.16,
        "attack_ms": 120,
        "release_ms": 420,
    },
    "normalize": True,
    "loudnorm_target": -14.0,
    "target_duration": 19.0,
    "output_path": str(mix_out),
})

print("full_mix:", json.dumps({
    "success": getattr(result, "success", False),
    "error": getattr(result, "error", None),
    "data": getattr(result, "data", None),
}, indent=2, default=str)[:1500])

if getattr(result, "success", False) and mix_out.exists():
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(mix_out)],
        capture_output=True, text=True,
    )
    print("mix duration:", probe.stdout.strip())
    loud = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(mix_out), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    for line in loud.stderr.splitlines():
        if "mean_volume" in line or "max_volume" in line:
            print(line.strip())
