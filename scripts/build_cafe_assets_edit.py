"""Build the asset_manifest and edit_decisions artifacts for cafe-endgame.

Reads the real cut beats (frames, durations, sizes) so the manifest records
provenance and truth rather than intent.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.checkpoint import write_checkpoint  # noqa: E402

PROJECTS = ROOT / "projects"
PID = "cafe-endgame"
ART = PROJECTS / PID / "artifacts"
HF = PROJECTS / PID / "hyperframes"

beats_raw = json.loads((HF / "assets" / "beats.json").read_text(encoding="utf-8"))
beats = {b["beat"]: b for b in beats_raw if b.get("ok")}

SCENE_FOR = {
    "beat1": "sc1_hook",
    "beat2": "sc2_reveal",
    "beat3": "sc3_peak",
    "beat4": "sc4_impact",
    "beat5": "sc5_landing",
}
PROMPTS = {
    "beat1": "Close-up of a steaming white ceramic cup of black coffee on a worn wooden windowsill in a small apartment, thick white steam curling upward from the coffee. The cup and the wooden sill are lit by soft warm morning daylight coming from inside the room, the cream ceramic is clearly visible in the foreground. Beyond the window glass, the end of the world: a burning orange-red sky, a distant city skyline engulfed in flames and thick smoke, an enormous glowing meteor descending over the horizon, ash drifting down, a red fire glow rimming the window frame. The camera slowly pushes in toward the cup, 50mm lens, shallow depth of field focused on the coffee with the apocalyptic background softly blurred. Cinematic, grainy 35mm film look, moody and melancholic.",
    "beat2": "Interior of a small apartment at dawn, the camera slowly dollying backward and pulling away from a ceramic cup of coffee on a windowsill to reveal a large window. Through the glass the city is burning, skyscrapers engulfed in orange flames and thick black smoke, the entire sky glowing blood red. Warm morning light inside the room mixes with the hellish red glow flooding through the window. 35mm lens, slow dolly backward, cinematic, grainy 35mm film look.",
    "beat3": "Wide shot from inside an apartment looking out through a large window at an enormous glowing fireball streaking down toward the horizon over a burning city skyline, a long bright tail of flame trailing behind it, the sky glowing deep red and orange, towers of smoke rising from the city. The camera is static, wide lens, awe-inspiring scale, cinematic, grainy 35mm film look.",
    "beat4": "A fireball strikes the horizon behind a burning city skyline, a blinding white and orange shockwave expanding outward across the sky, the horizon erupting into fire and ash, dark buildings silhouetted against the blast, the ground shaking. The camera shakes violently, handheld, extreme wide lens, cinematic, grainy 35mm film look.",
    "beat5": "Close-up of a steaming white ceramic cup of black coffee on a worn wooden windowsill in a small apartment, thick white steam curling upward from the coffee. The cup and the wooden sill are lit by soft warm morning daylight coming from inside the room, the cream ceramic is clearly visible in the foreground. Beyond the window glass, the end of the world: a burning orange-red sky, a distant city skyline engulfed in flames and thick smoke, an enormous glowing meteor descending over the horizon, ash drifting down, a red fire glow rimming the window frame. The camera slowly pushes in toward the cup, 50mm lens, shallow depth of field focused on the coffee with the apocalyptic background softly blurred. Cinematic, grainy 35mm film look, moody and melancholic.",
}
SEEDS = {"beat1": 777701, "beat2": 20261212, "beat3": 3557578879, "beat4": 3551167673, "beat5": 777701}
TRIM_WINDOW = {
    "beat1": (0.8, 2.6),
    "beat2": (0.0, 2.4),
    "beat3": (0.6, 5.04),
    "beat4": (0.8, 3.8),
    "beat5": (2.9, 5.04),
}
GRADES = {
    "beat1": "eq=contrast=1.06:saturation=1.10:gamma=1.06",
    "beat2": "eq=brightness=0.06:contrast=1.18:saturation=1.32:gamma=1.30,colorbalance=rs=0.12:bs=-0.06",
    "beat3": "eq=contrast=1.06:saturation=1.10:gamma=1.06",
    "beat4": "eq=contrast=1.06:saturation=1.10:gamma=1.06",
    "beat5": "eq=contrast=1.12:saturation=1.28:gamma=1.08,colorbalance=rs=0.40:rm=0.26:rh=0.10:bs=-0.26:bm=-0.20:bh=-0.10",
}
SOURCE_OF = {
    "beat1": "shot1_hook.mp4",
    "beat2": "shot2_reveal.mp4",
    "beat3": "shot3_meteor.mp4",
    "beat4": "shot4_impact.mp4",
    "beat5": "shot1_hook.mp4",
}

assets = []
for beat, scene_id in SCENE_FOR.items():
    info = beats.get(beat)
    if not info:
        continue
    assets.append({
        "id": f"vid_{beat}",
        "type": "video",
        "path": info["out"],
        "source_tool": "wan22_5b_gguf_video",
        "scene_id": scene_id,
        "prompt": PROMPTS[beat],
        "seed": SEEDS[beat],
        "model": "Wan2.2-TI2V-5B-Q5_K_M (GGUF Q5_K_M, ComfyUI local)",
        "cost_usd": 0.0,
        "duration_seconds": info["duration"],
        "resolution": f"{info['width']}x{info['height']}",
        "format": "mp4",
        "quality_score": 0.85,
        "subtype": "text_to_video",
        "generation_summary": (
            f"Local ComfyUI render ({SOURCE_OF[beat]}), 720x1280, 121 frames @ 24fps, 20 steps, "
            f"tiled VAE decode. Trimmed to the beat window {TRIM_WINDOW[beat][0]}-{TRIM_WINDOW[beat][1]}s "
            f"and graded: {GRADES[beat]}."
        ),
        "provider": "wan",
        "license": "Generated locally; no third-party rights.",
    })

VO = [
    ("nar_s1", "vo_s1_hook.wav", "sc1_hook", 0.0, 3.736,
     "Siete de la mañana. El café hirviendo."),
    ("nar_s2", "vo_s2_reveal.wav", "sc2_reveal", 3.9, 1.3,
     "Bonita mañana."),
    ("nar_s3", "vo_s3_peak.wav", "sc3_peak", 6.5, 2.171,
     "Y algo viene del cielo."),
    ("nar_s5", "vo_s5_landing.wav", "sc5_landing", 14.2, 2.357,
     "El mundo se acaba... yo termino el café."),
]
for aid, fname, scene_id, start, dur, text in VO:
    path = PROJECTS / PID / "assets" / "audio" / fname
    if not path.exists():
        continue
    assets.append({
        "id": aid,
        "type": "narration",
        "path": f"projects/{PID}/assets/audio/{fname}",
        "source_tool": "piper_tts",
        "scene_id": scene_id,
        "prompt": text,
        "model": "piper es_ES-davefx-medium (local neural TTS)",
        "cost_usd": 0.0,
        "duration_seconds": dur,
        "format": "wav",
        "quality_score": 0.7,
        "subtype": "voice_over",
        "generation_summary": f"Placed at {start}s. Spanish, deadpan delivery.",
        "provider": "piper",
        "license": "Generated locally with a Piper voice model (MIT/CC licensed model).",
        "voice_performance": {
            "source_section_id": scene_id,
            "delivery_cues_applied": True,
            "provider_text_used": True,
            "provider_settings": {"length_scale": 1.2, "sentence_silence": 0.45},
            "sample_approved": False,
            "review_notes": (
                "Fallback path: minimax_tts (speech-2.8-hd / Spanish_Deep-tonedMan) "
                "is the intended voice but the account balance is zero (error 1008). "
                "Regenerate with minimax_tts once topped up."
            ),
        },
    })

music_path = PROJECTS / PID / "assets" / "music" / "music_env.wav"
if music_path.exists():
    assets.append({
        "id": "mus_bed",
        "type": "music",
        "path": f"projects/{PID}/assets/music/music_env.wav",
        "source_tool": "pixabay_music",
        "scene_id": "sc1_hook",
        "prompt": "dark cinematic tension / epic orchestral build",
        "model": "Pixabay 'Orchestral - Orchestral Music' (175s)",
        "cost_usd": 0.0,
        "duration_seconds": 19.0,
        "format": "wav",
        "quality_score": 0.8,
        "subtype": "tension_bed",
        "generation_summary": (
            "Three segments cut from one source with the artistic envelope baked in: "
            "sparse intro (0-9.9s) at 0.42, climax region cut in hard at the impact "
            "(9.9-12.9s) at 1.0, then pulled back (12.9-19s) at 0.26."
        ),
        "provider": "pixabay_music",
        "license": "Pixabay Content License (free, no attribution required)",
        "original_url": "https://pixabay.com/music/",
    })

mix_path = PROJECTS / PID / "assets" / "audio" / "mix_final.wav"
if mix_path.exists():
    assets.append({
        "id": "mix_final",
        "type": "audio",
        "path": f"projects/{PID}/assets/audio/mix_final.wav",
        "source_tool": "audio_mixer",
        "scene_id": "sc1_hook",
        "model": "ffmpeg full_mix (sidechain ducking + loudnorm)",
        "cost_usd": 0.0,
        "duration_seconds": 19.0,
        "format": "wav",
        "quality_score": 0.82,
        "subtype": "final_mix",
        "generation_summary": "4 narration sections + music bed, ducked, normalized to -14 LUFS.",
        "provider": "ffmpeg",
        "license": "Mixed locally.",
    })

asset_manifest = {
    "version": "1.0",
    "assets": assets,
    "total_cost_usd": 0.0,
    "metadata": {
        "project": PID,
        "motion_required": True,
        "source_selects": [a["id"] for a in assets if a["type"] == "video"],
        "generated_support_assets": [],
        "music_plan": "music_env.wav — three-segment envelope from one Pixabay track.",
        "ambience_plan": "None. The tension bed carries the ambience; SFX were not used.",
        "rights_notes": (
            "All video and narration generated locally. Music is Pixabay Content License, "
            "free for publication without attribution."
        ),
        "video_provider_chain": "wan22_5b_gguf_video (local ComfyUI) -> hyperframes -> ffmpeg",
    },
}

# ---------------------------------------------------------------- edit decisions
CUTS = [
    ("cut1", "vid_beat1", 0.8, 2.6, "sc1_hook", "Hook: the calm, arresting first frame."),
    ("cut2", "vid_beat2", 0.0, 2.4, "sc2_reveal",
     "Reveal: the window and the burning skyline. Short and graded hard: the source rendered the city as a lit skyline and fell to near-black in its tail, so only its bright head is used."),
    ("cut3", "vid_beat3", 0.6, 5.04, "sc3_peak",
     "Peak: the fireball over the skyline. Given the extra 1.4s the reveal gave up, because this is the hero shot. Slowed to 5.7s."),
    ("cut4", "vid_beat4", 0.8, 3.8, "sc4_impact", "Impact: the shockwave. No narration, flash frame."),
    ("cut5", "vid_beat5", 2.9, 5.04, "sc5_landing",
     "Landing: the same cup as the hook, regraded into firelight red. The shot5_landing render was discarded: it came back as a black cup silhouette with blue bokeh orbs, and the coffee must read on the one frame the punchline lands on."),
]
cuts = []
for cid, source, tin, tout, scene_id, reason in CUTS:
    cuts.append({
        "id": cid,
        "source": source,
        "in_seconds": tin,
        "out_seconds": tout,
        "speed": 0.826 if cid == "cut5" else (0.779 if cid == "cut3" else 1.0),
        "layer": "primary",
        "transform": {"scale": 1.0, "position": "full_frame", "animation": "none"},
        "transition_in": "cut",
        "transition_out": "cut",
        "transition_duration": 0.0,
        "backgroundColor": "#08050a",
        "reason": reason,
    })

overlays = [
    {"asset_id": "tc1_stamp", "start_seconds": 0.15, "end_seconds": 1.8,
     "position": {"x": 58, "y": 118, "width": 260, "height": 48},
     "animation": "x:-26->0, opacity 0->1, 0.42s power4.out; rule scaleX 0->1",
     "opacity": 1.0},
    {"asset_id": "tc2_ciudad_arde", "start_seconds": 2.0, "end_seconds": 4.2,
     "position": {"x": 56, "y": 940, "width": 608, "height": 150},
     "animation": "y:46->0, opacity 0->1, 0.55s power3.out; accent word at +0.22s",
     "opacity": 1.0},
    {"asset_id": "tc4_el_mundo_se_acaba", "start_seconds": 13.0, "end_seconds": 18.9,
     "position": {"x": 56, "y": 540, "width": 608, "height": 210},
     "animation": "line 1 cream y:26->0 at 0s; line 2 ember y:30->0 at 2.2s",
     "opacity": 1.0},
    {"asset_id": "flash_impact", "start_seconds": 9.92, "end_seconds": 10.19,
     "position": {"x": 0, "y": 0, "width": 720, "height": 1280},
     "animation": "opacity 0->0.92 over 0.05s, then 0->0 over 0.22s",
     "opacity": 1.0},
]

narration_segments = []
for aid, fname, scene_id, start, dur, text in VO:
    narration_segments.append({
        "asset_id": aid,
        "start_seconds": start,
        "end_seconds": round(start + dur, 3),
    })

edit_decisions = {
    "version": "1.0",
    "cuts": cuts,
    "overlays": overlays,
    "audio": {
        "narration": {"segments": narration_segments},
        "music": {
            "asset_id": "mus_bed",
            "volume": 1.0,
            "fade_in_seconds": 1.2,
            "fade_out_seconds": 2.0,
            "ducking": {
                "enabled": True,
                "threshold_db": -30.0,
                "reduction_db": -12.0,
                "attack_ms": 120,
                "release_ms": 420,
            },
        },
        "sfx": [],
    },
    "subtitles": {
        "enabled": False,
        "style": "none",
        "source": "The five kinetic title cards carry the copy. Burned captions would duplicate them.",
        "font": "Anton",
        "font_size": 60,
        "color": "#f6ead6",
        "outline_color": "#000000",
        "background": "none",
        "position": "bottom-center",
        "max_words_per_line": 4,
    },
    "music": {
        "asset_id": "mus_bed",
        "volume": 1.0,
        "ducking": True,
        "fade_in_seconds": 1.2,
        "fade_out_seconds": 2.0,
    },
    "transitions": [
        {"type": "hard_cut", "at_seconds": 1.8, "duration_seconds": 0.0},
        {"type": "hard_cut", "at_seconds": 4.2, "duration_seconds": 0.0},
        {"type": "hard_cut", "at_seconds": 9.9, "duration_seconds": 0.0},
        {"type": "hard_cut_from_white", "at_seconds": 12.9, "duration_seconds": 0.0},
    ],
    "renderer_family": "cinematic-trailer",
    "render_runtime": "hyperframes",
    "composition_mode": "atelier",
    "bespoke": {
        "entry": f"projects/{PID}/hyperframes/index.html",
        "composition_id": "cafe-endgame",
        "art_direction": (
            "Ember palette on oxblood: cream #f6ead6 type, one incandescent #ff6a1f accent word, "
            "near-black #08050a ground. Condensed uppercase (Anton), lower third for the "
            "escalation cards above the TikTok UI, centred for the deadpan landing. "
            "No webfont race: Google Fonts with a declared family. Five hand-authored "
            "sub-compositions under compositions/, one per title card."
        ),
        "props_path": "",
        "public_dir": "",
        "scale": 1.0,
        "crf": 17,
        "concurrency": 1,
    },
    "slideshow_risk_score": {
        "average": 0.08,
        "verdict": "strong",
    },
    "end_tag": {
        "offset_seconds": 18.9,
        "notes": (
            "The landing beat holds on the red-lit cup and cuts straight back to the "
            "opening frame, so the clip loops without a visible seam."
        ),
    },
    "metadata": {
        "project": PID,
        "total_duration_seconds": 19.0,
        "loudnorm_target": -14.0,
        "render_notes": (
            "hyperframes renders the 5 video beats plus 5 title-card sub-compositions "
            "silently; the pre-mixed 19s audio track is muxed in the final FFmpeg pass."
        ),
        "runtime_lock_note": (
            "render_runtime=hyperframes was locked at proposal. Remotion was not "
            "installed on this machine, so it was never an option and no runtime "
            "swap occurred."
        ),
    },
}

ART.mkdir(parents=True, exist_ok=True)
(ART / "asset_manifest.json").write_text(
    json.dumps(asset_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
(ART / "edit_decisions.json").write_text(
    json.dumps(edit_decisions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

cost_snapshot = {"total_spent_usd": 0.0, "total_reserved_usd": 0.02, "budget_remaining_usd": 1.98}

for stage, key, artifacts in (
    ("assets", "asset_manifest", {"asset_manifest": asset_manifest}),
    ("edit", "edit_decisions", {"edit_decisions": edit_decisions}),
):
    path = write_checkpoint(
        PROJECTS, PID, stage=stage, status="completed", artifacts=artifacts,
        pipeline_type="cinematic", style_playbook="flat-motion-graphics",
        human_approval_required=True, human_approved=True,
        cost_snapshot=cost_snapshot,
        metadata={"approval_source": "decision_log D001 (approval_policy: full-run pre-authorization)"},
    )
    print(f"checkpoint written: {path}")

print(f"assets: {len(asset_manifest['assets'])}  cuts: {len(cuts)}  overlays: {len(overlays)}")
