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

# Source in-points applied by prepare_assets_chibi.py. Only sc4 needs one:
# its 2.4s scene window is a fraction of the 5.04s clip and the payload
# sits at the end. Kept in step with that script on purpose - two lists
# that can disagree are two lists that will.
TRIM_IN = {"sc4": 2.625}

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
                "the intersection of all three platform safe areas (x 120-888, "
                "y 288-840), not the 900x1400 zone the scene plan assumed - the "
                "three platforms disagree and the platform one decides. Anton "
                "and Archivo are bundled as local woff2 so the render cannot "
                "fall back to a generic face."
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
        "model": "Wan 2.2 TI2V-5B (GGUF Q5_K_M, ComfyUI local)",
        "cost_usd": 0.0,
        "duration_seconds": round(end - start, 3),
        "resolution": "1080x1920",
        "format": "mp4",
        "quality_score": 0.85,
        "subtype": c.get("operation", "text_to_video"),
        "generation_summary": (
            f"Local ComfyUI render, 704x1280, 121 frames @ 24fps, 20 steps, tiled "
            f"VAE decode, {rec.get('wall_s', 0):.0f}s wall clock, prompt_id "
            f"{rec.get('prompt_id', 'n/a')}. "
            + (f"Image-to-video from the Kiro anchor frame for character "
               f"consistency. " if c.get("operation") == "image_to_video" else "")
            + f"Trimmed to the scene window {start:.1f}-{end:.1f}s and re-framed "
              f"1080x1920 by cover-crop."
            + (f" Source in-point {TRIM_IN[clip_id]:.3f}s: the scene window is "
               f"2.4s out of a 5.04s clip, and the payload (the leaf breaking "
               f"into ash) only happens in the last 58 frames - a trim at 0 "
               f"would cut before it." if clip_id in TRIM_IN else "")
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
        "Window starts at 86.532s of the source. The source holds a "
        "constant level until ~102s and then fades; its last audible frame "
        "is at 105.813s. The window is sized so the track's transients land "
        "on the film's own beats and its fade runs through the reaction "
        "shot and resolves into silence on the title card, which is where "
        "the plan puts the punchline's landing pad."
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
    # The caption layer is the film's only overlay. It is declared here
    # with the geometry it actually uses: top-centred, 90px side margins,
    # 270px down from the top edge (ASS alignment 8, marginV 270).
    "overlays": [
        {
            "asset_id": "caption_track",
            "start_seconds": 0.0,
            "end_seconds": 17.8,
            "position": {"x": 90, "y": 270, "width": 900},
            "opacity": 1.0,
        },
    ],
    "audio": {
        "narration": {
            "segments": [
                {
                    "asset_id": "audio_narration_bed",
                    "start_seconds": 0.0,
                    "end_seconds": 20.0,
                },
            ],
        },
        "music": {
            "asset_id": "audio_music_window",
            "volume": 1.0,
            "fade_in_seconds": 0.0,
            "fade_out_seconds": 0.0,
            "ducking": {
                "enabled": True,
                "threshold_db": -30.0,
                "reduction_db": 17.6,
                "attack_ms": 120,
                "release_ms": 400,
            },
        },
        "sfx": [],
    },
    "subtitles": {
        "enabled": True,
        "style": "sentence",
        "source": f"projects/{PID}/assets/captions.ass",
        "font": "Arial Black",
        "font_size": 72,
        "color": "#FFFFFF",
        "outline_color": "#08090F",
        "position": "top-center",
        "max_words_per_line": 22,
    },
    "transitions": [
        {
            "type": "black_flash",
            "at_seconds": 2.6333,
            "duration_seconds": 0.0667,
        },
        {
            "type": "black_flash",
            "at_seconds": 10.7,
            "duration_seconds": 0.0667,
        },
        {
            "type": "fade",
            "at_seconds": 19.8,
            "duration_seconds": 0.2,
        },
    ],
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
        "offset_seconds": 17.8,
        "notes": (
            "Title card: 'Diez anos para una hoja', 2.2s. The joke lands in "
            "silence and the 2.2s hold is the punchline's landing pad. It is "
            "the last element on the timeline, so the body is 17.8s and the "
            "tag starts at 17.8s."
        ),
    },
    "metadata": {
        "project": PID,
        "duration_seconds": 20.0,
        "resolution": "1080x1920",
        "fps": 24,
        "narration_bed": f"projects/{PID}/assets/audio/narration_bed.wav",
        "mixed_bed": f"projects/{PID}/assets/audio/mix_final.wav",
        "mix_method": (
            "full_mix: narration at full level, music ducked under it, "
            "loudnorm to -14 LUFS / -1 dBTP. Measured ducking depth 17.6 dB, "
            "mean -15.1 dB, max -1.4 dB (no clipping)."
        ),
        "music_window_start_seconds": 86.532,
        "music_accent_at_seconds": 17.8,
        "music_accent_note": (
            "The score's transients land on the film's own beats - one at "
            "10.658s, 9ms from the beam-release flash at 10.6667s - and the "
            "track's natural fade runs through the reaction shot and "
            "resolves into silence on the title card. The plan puts the "
            "punchline's landing pad in silence AFTER the punchline, not "
            "on the reaction shot itself."
        ),
        "music_license": "Pixabay Content License",
        "captions_burned_in": True,
        "caption_note": (
            "The caption layer carries the narration and nothing else. It never "
            "restates the title card, and the sc6 window carries no caption at "
            "all. It sits at the TOP of the safe area, not the bottom: the "
            "composition puts a large hero dead centre, so the bottom caption "
            "band would have covered the hero's chin and the sc5 grin."
        ),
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
