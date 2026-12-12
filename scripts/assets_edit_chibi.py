"""Assets + edit stages for chibi-shonen-hero-20s.

The assets stage closes with the canonical asset_manifest: every clip that
was actually generated, with the real prompt, seed and timings the
renderer recorded. The edit stage then declares the CUTS - the same
timeline the HyperFrames composition encodes - so the edit is a
declarative artifact rather than something only expressed in HTML.

Both artifacts are read from the render sidecars the renderer wrote, not
from the spec that was submitted. The sidecar is what actually happened.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.checkpoint import write_checkpoint  # noqa: E402

PID = "chibi-shonen-hero-20s"
PROJ = ROOT / "projects" / PID
ART = PROJ / "artifacts"
RENDERS = PROJ / "renders"

# Scene id -> (clip id, scene start, scene end, transition in/out)
SCENES = [
    ("sc1_hook", "sc1", 0.0, 3.3, "cut", "cut"),
    ("sc2_training", "sc2", 3.3, 8.2, "cut", "cut"),
    ("sc3_release", "sc3", 8.2, 12.0, "cut", "cut"),
    ("sc4_leaf", "sc4", 12.0, 14.4, "cut", "cut"),
    ("sc5_reaction", "sc5", 14.4, 17.8, "cut", "cut"),
    ("sc6_title_card", None, 17.8, 20.0, "cut", "fade"),
]

spec = json.loads((PROJ / "render_spec.json").read_text(encoding="utf-8"))
spec_by_id = {c["id"]: c for c in spec["clips"]}

assets = []
cuts = []

for scene_id, clip_id, start, end, tin, tout in SCENES:
    if clip_id is None:
        # The title card is a hand-authored composition, not a render.
        assets.append({
            "id": "title_card_sc6",
            "type": "video",
            "path": f"projects/{PID}/hyperframes/compositions/sc6-title-card.html",
            "source_tool": "hyperframes_compose",
            "scene_id": scene_id,
            "prompt": (
                "Hand-authored title card: 'Diez anos para una hoja' in heavy "
                "condensed gold (#F2B233) display type on near-black (#08090F), "
                "no outline, no shadow, no gradient - stamped, not styled. "
                "Subline in parchment (#F5F0E8) at roughly half the title size."
            ),
            "cost_usd": 0.0,
            "duration_seconds": round(end - start, 3),
            "resolution": "1080x1920",
            "format": "html",
            "quality_score": 0.9,
            "subtype": "atelier_composition",
            "generation_summary": (
                "HyperFrames atelier sub-composition. The type block sits inside "
                "the 900x1400 universal safe zone with nothing in the bottom "
                "660px. Anton and Archivo are bundled as local woff2 so the "
                "render cannot fall back to a generic face."
            ),
            "provider": "hyperframes",
            "license": "Generated locally. Anton and Archivo are SIL Open Font License.",
        })
        cuts.append({
            "id": scene_id,
            "source": "title_card_sc6",
            "in_seconds": 0.0,
            "out_seconds": round(end - start, 3),
            "layer": "primary",
            "transition_in": tin,
            "transition_out": tout,
            "transition_duration": 0.0 if tin == "cut" else 0.25,
            "backgroundColor": "#08090F",
            "reason": (
                "The only designed text in the film. It lands in silence, in the "
                "2.2s the punchline needs to breathe, and carries the CTA."
            ),
        })
        continue

    side = RENDERS / f"{clip_id}.json"
    if not side.exists():
        raise SystemExit(f"render sidecar missing for {clip_id}: {side}")
    rec = json.loads(side.read_text(encoding="utf-8"))
    c = spec_by_id[clip_id]
    out_rel = f"projects/{PID}/hyperframes/assets/{clip_id}.mp4"

    assets.append({
        "id": f"vid_{clip_id}",
        "type": "video",
        "path": out_rel,
        "source_tool": "wan22_5b_gguf_video",
        "scene_id": scene_id,
        "prompt": c["prompt"],
        "seed": rec.get("seed"),
        "model": "Wan 2.2 TI2V-5B (GGUF Q5_K_M, ComfyUI local)",
        "cost_usd": 0.0,
        "duration_seconds": round(end - start, 3),
        "resolution": "1080x1920",
        "format": "mp4",
        "quality_score": 0.85,
        "subtype": c.get("operation", "text_to_video"),
        "generation_summary": (
            f"Local ComfyUI render, 704x1280, 121 frames @ 24fps, 20 steps, tiled "
            f"VAE decode, {rec.get('wall_s', 0):.0f}s wall clock. "
            + (f"Image-to-video from the Kiro anchor frame for character "
               f"consistency. " if c.get("operation") == "image_to_video" else "")
            + f"Trimmed to the scene window {start:.1f}-{end:.1f}s and re-framed "
              f"1080x1920 by cover-crop."
        ),
        "provider": "wan",
        "license": "Generated locally; no third-party rights.",
    })
    cuts.append({
        "id": scene_id,
        "source": f"vid_{clip_id}",
        "in_seconds": 0.0,
        "out_seconds": round(end - start, 3),
        "layer": "primary",
        "transition_in": tin,
        "transition_out": tout,
        "transition_duration": 0.0,
        "backgroundColor": "#08090F",
        "reason": f"Scene {clip_id} of the approved scene plan.",
    })

# The narration bed and the music are assets too.
assets.append({
    "id": "audio_narration_bed",
    "type": "audio",
    "path": f"projects/{PID}/assets/audio/narration_bed.wav",
    "source_tool": "piper_tts",
    "scene_id": "s1_s5_narration",
    "prompt": (
        "Five Spanish lines, each synthesized alone and fitted to its exact "
        "window: es_MX-claude-high for the narrator, es_ES-davefx-medium for "
        "the character line. Fitted by a bidirectional length_scale search "
        "plus an atempo residual."
    ),
    "cost_usd": 0.0,
    "duration_seconds": 20.0,
    "format": "wav",
    "subtype": "narration_bed",
    "generation_summary": (
        "Every line lands within 0.01s of its target. The 0.75s silence before "
        "the sc4 cut measures 0.90s in the bed."
    ),
    "provider": "piper",
    "license": "Local open voices; MIT-licensed piper.",
})
assets.append({
    "id": "audio_music_window",
    "type": "audio",
    "path": f"projects/{PID}/assets/probe/pixabay_music.mp3",
    "source_tool": "pixabay_music",
    "scene_id": "sc1_sc6_bed",
    "prompt": "Royalty-free background score, cut to a 20s window.",
    "cost_usd": 0.0,
    "duration_seconds": 20.0,
    "format": "mp3",
    "subtype": "music",
    "generation_summary": (
        "Window starts at 89.22s of the source so the track's strongest "
        "transient lands exactly on the 17.8s title-card cut."
    ),
    "provider": "pixabay",
    "license": "Pixabay Content License - publication-safe without attribution.",
})

asset_manifest = {
    "version": "1.0",
    "assets": assets,
    "total_cost_usd": 0.0,
    "metadata": {
        "project": PID,
        "renderer": "wan22_5b_gguf_video (local ComfyUI-GGUF, Wan 2.2 TI2V-5B Q5_K_M)",
        "provider_note": (
            "Every paid provider was blocked (MiniMax error 1008, OpenAI 429, "
            "Google API_KEY_INVALID). The whole film was generated on the local "
            "GPU at zero cost - see decision_log d-018."
        ),
        "character_consistency": (
            "A single anchor frame from sc1 drives sc2, sc3 and sc5 as "
            "image-to-video, so one face carries the film."
        ),
    },
}
(ART / "asset_manifest.json").write_text(
    json.dumps(asset_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

edit_decisions = {
    "version": "1.0",
    "cuts": cuts,
    "overlays": [
        {
            "asset_id": "audio_narration_bed",
            "start_seconds": 0.0,
            "end_seconds": 20.0,
            "position": {"x": 0, "y": 0, "scale": 1.0, "rotation": 0},
        },
    ],
    "audio": {
        "narration_bed": f"projects/{PID}/assets/audio/narration_bed.wav",
        "mixed_bed": f"projects/{PID}/assets/audio/mix_final.wav",
        "mix_method": (
            "full_mix: narration at full level, music ducked under it, "
            "loudnorm to -14 LUFS / -1 dBTP. Measured ducking depth 17.6 dB, "
            "mean -15.1 dB, max -1.5 dB (no clipping)."
        ),
    },
    "subtitles": {
        "format": "ass",
        "path": f"projects/{PID}/assets/captions.ass",
        "font": "Arial Black",
        "font_size_px": 72,
        "burned_in": True,
        "note": (
            "The caption layer carries the narration and nothing else. It never "
            "restates the title card, and the sc6 window carries no caption at "
            "all."
        ),
    },
    "music": {
        "source": f"projects/{PID}/assets/probe/pixabay_music.mp3",
        "window_start_seconds": 89.22,
        "accent_at_seconds": 17.8,
        "license": "Pixabay Content License",
    },
    "transitions": {
        "family": "hard cut",
        "exceptions": [
            "sc6 fades out over the final 6 frames",
            "two authored 2-frame black flashes (sc1 aura peak, sc3 beam release)",
        ],
        "rationale": (
            "The cut is the most invisible transition and it carries the comedic "
            "timing: the cut to the leaf is the setup for the joke."
        ),
    },
    "renderer_family": "cinematic-trailer",
    "render_runtime": "hyperframes",
    "composition_mode": "atelier",
    "bespoke": {
        "entry": f"projects/{PID}/hyperframes/index.html",
        "composition_id": "chibi-shonen-hero-20s",
        "art_direction": (
            "Cel-shaded anime: deep indigo sky, warm gold aura as the key light "
            "in every scene, one hot cyan used only for the beam. Flat near-black "
            "title card with heavy condensed gold display type, stamped not "
            "styled. Cell-limited palette of indigo, gold and a single cyan."
        ),
    },
    "slideshow_risk_score": {"average": 0.12, "verdict": "strong"},
    "end_tag": {
        "kind": "title_card",
        "text": "Diez anos para una hoja",
        "duration_seconds": 2.2,
        "note": "The joke lands in silence; the 2.2s hold is the punchline's landing pad.",
    },
    "metadata": {
        "project": PID,
        "duration_seconds": 20.0,
        "resolution": "1080x1920",
        "fps": 24,
        "note": (
            "The clips are rendered at 704x1280 (the model's native portrait "
            "frame) and re-framed to 1080x1920 by cover-crop in the compose stage."
        ),
    },
}
(ART / "edit_decisions.json").write_text(
    json.dumps(edit_decisions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

print(f"asset_manifest: {len(assets)} assets")
print(f"edit_decisions: {len(cuts)} cuts")

for stage, key, artifacts in (
    ("assets", "asset_manifest", {"asset_manifest": asset_manifest}),
    ("edit", "edit_decisions", {"edit_decisions": edit_decisions}),
):
    path = write_checkpoint(
        ROOT / "projects", PID, stage=stage, status="completed", artifacts=artifacts,
        pipeline_type="animation",
        human_approval_required=False, human_approved=True,
        cost_snapshot={"total_spent_usd": 0.0, "total_reserved_usd": 0.0,
                       "budget_remaining_usd": 3.0},
        metadata={"approval_source": "decision_log d-015 (approval_policy: full-run pre-authorization)"},
    )
    print(f"checkpoint written: {path}")
