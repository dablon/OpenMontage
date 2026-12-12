"""Publish stage for chibi-shonen-hero-20s.

The film is exported, not uploaded: there is no TikTok account to post to
and no upload credentials in this environment. What this stage produces is
the delivery package - the file, the poster frame, and the publish
metadata that goes with it - so the piece is one command away from
uploading.
"""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.checkpoint import write_checkpoint  # noqa: E402

PID = "chibi-shonen-hero-20s"
PROJ = ROOT / "projects" / PID
ART = PROJ / "artifacts"
OUT = ROOT / "out" / "chibi_shonen_hero.mp4"

if not OUT.exists():
    raise SystemExit(f"deliverable missing: {OUT}")

probe = subprocess.run(
    ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(OUT)],
    capture_output=True, text=True)
info = json.loads(probe.stdout)
v = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
duration = float(info["format"]["duration"])
size = int(info["format"]["size"])

# Poster frame: the moment the hero holds the ignited stance, which is
# the most legible single frame in the film.
poster = PROJ / "renders" / "poster.png"
subprocess.run(
    ["ffmpeg", "-y", "-v", "error", "-ss", "1.60", "-i", str(OUT),
     "-frames:v", "1", str(poster)], capture_output=True, text=True)

publish_log = {
    "version": "1.0",
    "entries": [{
        "platform": "tiktok",
        "status": "exported",
        "visibility": "public",
        "export_path": "out/chibi_shonen_hero.mp4",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "metadata_used": {
            "title": "Diez años para una hoja",
            "description": (
                "Diez años de entrenamiento. Ki infinito. Un ataque que partía "
                "montañas en dos.\n\nPero su Rayo Kohaku apuntaba a una hoja. "
                "La hoja más grande del bosque.\n\nLa que él plantó. 🌿⚡"
            ),
            "hashtags": [
                "#anime", "#shonen", "#dragonball", "#animeedit", "#animemes",
                "#parodia", "#memes", "#tiktok", "#fyp",
            ],
        },
    }],
    "metadata": {
        "project": PID,
        "aspect_ratio": "9:16",
        "resolution": f"{v.get('width')}x{v.get('height')}",
        "duration_seconds": round(duration, 2),
        "poster_frame": str(poster.relative_to(ROOT)).replace("\\", "/"),
        "publish_note": (
            "Loop-friendly: the closing title card sits on flat near-black, "
            "so the last frame cuts straight back into the opening ridge."
        ),
        "rights_notes": (
            "Video generated locally with Wan 2.2 TI2V-5B (open weights). "
            "Narration: Piper (MIT, local voices es_MX-claude-high and "
            "es_ES-davefx-medium). Music: Pixabay Content License, "
            "publication-safe without attribution. Caption font: Arial Black "
            "(Windows system font). Title card font: Anton (SIL Open Font "
            "License). The character is an original design - Kiro - and not "
            "a depiction of any existing character."
        ),
        "exported_not_uploaded": (
            "No TikTok credentials exist in this environment, so the piece is "
            "exported rather than uploaded. The file is ready to post."
        ),
        "file_size_bytes": size,
    },
}

(ART / "publish_log.json").write_text(
    json.dumps(publish_log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

path = write_checkpoint(
    ROOT / "projects", PID, stage="publish", status="completed",
    artifacts={"publish_log": publish_log},
    pipeline_type="animation",
    human_approval_required=False, human_approved=True,
    cost_snapshot={"total_spent_usd": 0.0, "total_reserved_usd": 0.0,
                   "budget_remaining_usd": 3.0},
    metadata={"approval_source": "decision_log d-015 (approval_policy: full-run pre-authorization)"},
)
print(f"publish checkpoint -> {path}")
print(json.dumps(publish_log["metadata"], indent=2, ensure_ascii=False))
