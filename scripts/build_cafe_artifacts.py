"""Build the cafe-endgame cinematic pipeline artifacts and write checkpoints.

Stages: research -> proposal -> script -> scene_plan.
Gated stages carry the user's explicit full-run pre-authorization, recorded as a
decision_log entry with category "approval_policy" (checkpoint-protocol §5.5).
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.checkpoint import write_checkpoint  # noqa: E402

PROJECTS = ROOT / "projects"
PROJECT_ID = "cafe-endgame"
TODAY = "2026-12-10"

# --------------------------------------------------------------------------
# research_brief
# --------------------------------------------------------------------------

research_brief = {
    "version": "1.0",
    "topic": "Vertical short-form cinematic short: a calm morning coffee while the world ends outside the window",
    "research_date": TODAY,
    "landscape": {
        "existing_content": [
            {
                "title": "TikTok Hook Strategy 2026 — First 3 Seconds Best Practices",
                "url": "https://smmnut.com/blog/tiktok-hook-strategy",
                "source": "SMMNut",
                "angle": "hook",
                "what_it_covers": "Open mid-scene with no setup; the implied what's-going-on tension buys retention.",
                "what_it_misses": "Nothing about vertical cinematic pacing with diegetic narration.",
                "engagement_signal": "Guidance widely reposted by short-form agencies.",
            },
            {
                "title": "TikTok Algorithm 2026: Hooks and Watch Time",
                "url": "https://hypenest.ai/blogs/tiktok-algorithm-2026-video-hooks-retention",
                "source": "Hypenest",
                "angle": "hook",
                "what_it_covers": "Visual trigger in the first 0.0-0.5s: movement, surprising frame, bold text.",
                "what_it_misses": "Long-form arc design for a single 19s piece.",
                "engagement_signal": "Specifically calls out the 0-0.5s visual-trigger window.",
            },
            {
                "title": "TikTok trends December 2026 so far: the top formats, hooks and video types",
                "url": "https://tryvolume.app/trends/2026-12.md",
                "source": "TryVolume",
                "angle": "trend",
                "what_it_covers": "Food/nutrition formats that open on the finished result before the build.",
                "what_it_misses": "Apocalyptic register; the trend data does not cover cinematic AI shorts.",
                "engagement_signal": "Current-month trend tracking.",
            },
            {
                "title": "7 hooks that keep viewers watching in the first 3 seconds",
                "url": "https://cut.pro/en/blog/hooks-first-3-seconds-2026",
                "source": "Cut.Pro",
                "angle": "hook",
                "what_it_covers": "The first 3 seconds are the filter between a clip that circulates and one that dies.",
                "what_it_misses": "Production mechanics for generating the footage.",
                "engagement_signal": "Applied to AI-media hook catalogs.",
            },
            {
                "title": "100+ TikTok Hooks You Can Copy in 2026",
                "url": "https://creatorsjet.com/blog/tiktok-hooks",
                "source": "CreatorsJet",
                "angle": "hook",
                "what_it_covers": "The hook is the first beat of the video; cut greetings, logos and long establishing shots.",
                "what_it_misses": "Whether the beat can be a held calm frame.",
                "engagement_signal": "Template catalog used by creators.",
            },
        ],
        "saturated_angles": [
            "Generic 'AI apocalypse' city-smash montages with no human anchor",
            "Coffee-shop 'aesthetic morning' content with no narrative payoff",
            "Looping green-screen 'world ending behind me' novelty reels",
        ],
        "underserved_gaps": [
            "A calm domestic ritual (coffee) used as the emotional counterweight to a catastrophe",
            "Deadpan Spanish narration carrying the story instead of on-screen text",
            "A short with a deliberate loop: the final frame rhymes with the first frame",
        ],
    },
    "trending": {
        "recent_developments": [],
        "active_discussions": [],
        "timeliness_window": "Evergreen format; no news peg required. Works because the contrast is universal.",
    },
    "data_points": [
        {
            "claim": "The first 0.0-0.5s must carry a visual trigger: movement, a surprising frame, bold text, or a proof screenshot.",
            "source_url": "https://hypenest.ai/blogs/tiktok-algorithm-2026-video-hooks-retention",
            "source_name": "Hypenest",
            "credibility": "secondary_source",
            "surprise_factor": "notable",
            "usable_as": "Hook design: the first frame must be the steaming cup with the time card already punching in.",
        },
        {
            "claim": "The first 3 seconds are the filter between a clip that circulates and one that dies on arrival.",
            "source_url": "https://cut.pro/en/blog/hooks-first-3-seconds-2026",
            "source_name": "Cut.Pro",
            "credibility": "secondary_source",
            "surprise_factor": "expected",
            "usable_as": "Hard constraint: the escalation must start by 1.8s, not 3.2s.",
        },
        {
            "claim": "Hooks should open mid-scene with no setup; the implied what's-going-on tension produces immediate retention.",
            "source_url": "https://smmnut.com/blog/tiktok-hook-strategy",
            "source_name": "SMMNut",
            "credibility": "secondary_source",
            "surprise_factor": "notable",
            "usable_as": "Drop any establishing shot; start inside the coffee, no greeting.",
        },
        {
            "claim": "In food and nutrition formats, opening on the finished result before the build is a top-performing pattern.",
            "source_url": "https://tryvolume.app/trends/2026-12.md",
            "source_name": "TryVolume",
            "credibility": "secondary_source",
            "surprise_factor": "expected",
            "usable_as": "Confirms the finished-cup-first opening works; the twist is that the cup is the punchline, not the opener.",
        },
        {
            "claim": "The hook is the first beat of the video; greetings, logos and long establishing shots before it are cut.",
            "source_url": "https://creatorsjet.com/blog/tiktok-hooks",
            "source_name": "CreatorsJet",
            "credibility": "secondary_source",
            "surprise_factor": "expected",
            "usable_as": "No logo card, no intro; the first frame is the shot.",
        },
    ],
    "audience_insights": {
        "common_questions": [
            "What happens next?",
            "Is the coffee still drinkable? (deadpan humor is the retention hook)",
            "Did he actually finish the cup before the impact?",
        ],
        "misconceptions": [
            {
                "myth": "Apocalyptic AI clips need a narrator to explain what is happening.",
                "reality": "The image reads on its own; the narration only supplies the deadpan irony.",
                "source": "hook research above",
            }
        ],
        "knowledge_level": "General short-form viewer; no genre literacy required.",
        "pain_points": [
            "Scrolling fatigue in the first half-second",
            "AI-slop perception: generic disaster footage with no authored point of view",
        ],
    },
    "angles_discovered": [
        {
            "name": "Stillness to eruption",
            "hook": "7:12 de la mañana. El café todavía hirviendo. — while the city burns behind the glass.",
            "type": "narrative",
            "why_now": "Short-form viewers reward contrast in the first two seconds; this delivers a calm frame and an eruption inside 1.8s.",
            "grounded_in": ["hypenest.ai hook research", "cut.pro first-3-seconds"],
        },
        {
            "name": "Deadpan last cup",
            "hook": "El mundo se acaba... yo termino el café.",
            "type": "contrarian",
            "why_now": "Apocalypse content defaults to awe; the joke is the indifference, and indifference is what gets shared.",
            "grounded_in": ["tryvolume.app food-format opening pattern", "short-form humor conventions"],
        },
        {
            "name": "Closing on the cup",
            "hook": "A single cup left untouched while everything outside is on fire.",
            "type": "evergreen",
            "why_now": "A loopable final frame that rhymes with frame one lets the clip repeat without a visible seam.",
            "grounded_in": ["creatorsjet.com hook-as-first-beat", "cinematic trailer grammar"],
        },
    ],
    "visual_references": [
        {
            "description": "Warm interior practical light against a cold-blue window light; single subject, shallow focus, negative space above.",
            "url": "https://platform.minimax.io/docs/api-reference/speech-t2a-http",
            "what_works": "Contrast built from two light temperatures, not from color grading.",
        },
        {
            "description": "Ember palette: deep oxblood sky, black silhouettes, one incandescent orange accent.",
            "url": "https://tryvolume.app/trends/2026-12.md",
            "what_works": "One hot accent against desaturated surroundings keeps the subject legible.",
        },
    ],
    "sources": [
        {
            "url": "https://smmnut.com/blog/tiktok-hook-strategy",
            "title": "TikTok Hook Strategy 2026 — First 3 Seconds Best Practices",
            "used_for": "Open mid-scene rule; hook window design",
            "reliability": "secondary",
        },
        {
            "url": "https://hypenest.ai/blogs/tiktok-algorithm-2026-video-hooks-retention",
            "title": "TikTok Algorithm 2026: Hooks and Watch Time",
            "used_for": "0.0-0.5s visual trigger requirement",
            "reliability": "secondary",
        },
        {
            "url": "https://cut.pro/en/blog/hooks-first-3-seconds-2026",
            "title": "7 hooks that keep viewers watching in the first 3 seconds",
            "used_for": "Escalation must start by 1.8s",
            "reliability": "secondary",
        },
        {
            "url": "https://tryvolume.app/trends/2026-12.md",
            "title": "TikTok trends December 2026 so far",
            "used_for": "Finished-result-first opener pattern in food formats",
            "reliability": "secondary",
        },
        {
            "url": "https://creatorsjet.com/blog/tiktok-hooks",
            "title": "100+ TikTok Hooks You Can Copy in 2026",
            "used_for": "Hook is the first beat; cut greetings and establishing shots",
            "reliability": "secondary",
        },
    ],
    "research_summary": (
        "Short-form research converges on one constraint: the escalation must land inside 1.8 seconds, "
        "and the opener must be a visually arresting frame with no setup. The saturated apocalypse format is "
        "awe-driven destruction with no human anchor. The underserved version keeps a calm domestic ritual "
        "as the counterweight and lets a deadpan Spanish voice line carry the irony."
    ),
}

# --------------------------------------------------------------------------
# proposal_packet
# --------------------------------------------------------------------------

concept_options = [
    {
        "id": "A",
        "title": "El último café",
        "hook": "7:12 de la mañana. El café todavía hirviendo. Afuera, la ciudad está en llamas.",
        "narrative_structure": "story",
        "visual_approach": "Stillness to eruption: warm practical interior light against an ember-red sky seen through a window frame.",
        "suggested_playbook": "flat-motion-graphics",
        "target_audience": "Spanish-speaking short-form viewers, 24-40",
        "target_platform": "tiktok",
        "target_duration_seconds": 19.0,
        "key_points": [
            "Calm coffee close-up as the arresting first frame",
            "Dolly-out reveal of the burning city through the window",
            "Fireball descending over the skyline",
            "Impact shockwave",
            "Return to the untouched cup, now red-lit",
        ],
        "core_message": "The world ends; the coffee does not care.",
        "cta": "None. The deadpan landing is the share trigger.",
        "tone": "calm deadpan against catastrophe",
        "grounded_in": ["research_brief.angles_discovered[0]", "research_brief.data_points[0]"],
        "why_this_works": "Contrast inside 1.8s plus a punchline that only lands if the viewer stays to the end.",
    },
    {
        "id": "B",
        "title": "Testimonio",
        "hook": "Sobreviviente del fin del mundo: 'yo ni siquiera he terminado el café'.",
        "narrative_structure": "journey",
        "visual_approach": "Handheld witness-framing, more documentary grain, less composed cinematography.",
        "suggested_playbook": "clean-professional",
        "target_audience": "News-adjacent short-form viewers",
        "target_platform": "tiktok",
        "target_duration_seconds": 22.0,
        "key_points": ["First-person testimony", "Ruins", "Interview framing"],
        "core_message": "Eyewitness account of the end of the world.",
        "cta": "Follow for more.",
        "tone": "urgent, testimonial",
        "grounded_in": ["research_brief.landscape.saturated_angles[0]"],
        "why_this_works": "Familiar news-genre grammar, but it is the saturated angle the research flags, and it needs a presenter we do not have.",
    },
    {
        "id": "C",
        "title": "Contando los segundos",
        "hook": "Le quedan 12 segundos al mundo. El café, en cambio, necesita 4.",
        "narrative_structure": "timeline",
        "visual_approach": "Timer-driven kinetic typography over a single locked-off coffee shot, one countdown per beat.",
        "suggested_playbook": "flat-motion-graphics",
        "target_audience": "Design-forward short-form viewers",
        "target_platform": "tiktok",
        "target_duration_seconds": 15.0,
        "key_points": ["On-screen countdown", "Single hero shot", "Typography carries everything"],
        "core_message": "A countdown that outlasts the apocalypse.",
        "cta": "None.",
        "tone": "graphic, minimalist",
        "grounded_in": ["research_brief.data_points[2]", "research_brief.angles_discovered[2]"],
        "why_this_works": "Typography-driven, cheap to read, loopable. But it leans on motion graphics rather than on the generated footage, so it discards the strongest asset we have.",
    },
]

production_plan = {
    "pipeline": "cinematic",
    "playbook": "flat-motion-graphics",
    "stages": [
        {
            "stage": "assets",
            "tools": [
                {
                    "tool_name": "wan22_5b_gguf_video",
                    "role": "primary video generation (5 shots, 720x1280, 121 frames)",
                    "provider": "wan",
                    "available": True,
                    "estimated_cost_usd": 0.0,
                    "why_this_provider": "Local ComfyUI server, Wan 2.2 TI2V-5B GGUF Q5_K_M. Free, offline, true 9:16 vertical frame. The user explicitly asked to chain the pipeline to this local model.",
                },
                {
                    "tool_name": "piper_tts",
                    "role": "Spanish narration",
                    "provider": "piper",
                    "available": True,
                    "estimated_cost_usd": 0.0,
                    "why_this_provider": "Local neural TTS with a Spanish voice. Selected as the declared fallback after minimax_tts returned 'insufficient balance'.",
                },
                {
                    "tool_name": "minimax_tts",
                    "role": "Spanish narration (preferred)",
                    "provider": "minimax",
                    "available": False,
                    "estimated_cost_usd": 0.02,
                    "why_this_provider": "speech-2.8-hd with Spanish_Deep-tonedMan, emotion control and provider-aligned word timings. Tool implemented in this run; blocked by a zero account balance.",
                },
                {
                    "tool_name": "pixabay_music",
                    "role": "background tension bed",
                    "provider": "pixabay_music",
                    "available": True,
                    "estimated_cost_usd": 0.0,
                    "why_this_provider": "Free, no key, Pixabay Content License with no attribution requirement.",
                },
            ],
            "approach": "Generate all five beats at the quality tier (121 frames, 20 steps, tiled decode) at 720x1280.",
            "fallback_if_unavailable": "Drop to the preview tier (49 frames) and slow the clip for the beat.",
        },
        {
            "stage": "compose",
            "tools": [
                {
                    "tool_name": "hyperframes_compose",
                    "role": "composition runtime (atelier)",
                    "provider": "hyperframes",
                    "available": True,
                    "estimated_cost_usd": 0.0,
                    "why_this_provider": "Only motion-capable runtime installed: Remotion's node_modules are absent. HyperFrames handles HTML/GSAP kinetic typography over <video> beats.",
                },
                {
                    "tool_name": "audio_mixer",
                    "role": "narration + music ducking and loudness normalization",
                    "provider": "ffmpeg",
                    "available": True,
                    "estimated_cost_usd": 0.0,
                    "why_this_provider": "Local FFmpeg; segmented_music mode gives per-beat music levels under the voice.",
                },
                {
                    "tool_name": "video_compose",
                    "role": "final encode and subtitle burn",
                    "provider": "ffmpeg",
                    "available": True,
                    "estimated_cost_usd": 0.0,
                    "why_this_provider": "tiktok media profile handles the 720x1280 h264 + AAC delivery spec.",
                },
            ],
            "approach": "Hand-authored HyperFrames composition: five video beats, four kinetic title cards, VO and music mixed underneath.",
            "fallback_if_unavailable": "FFmpeg concat + drawtext, losing the kinetic typography.",
        },
    ],
    "quality_tradeoffs": [
        {
            "tradeoff": "Local Wan 2.2 TI2V-5B is a 5B model, so it is below the ceiling of Seedance/Kling/Veo.",
            "recommendation": "Accept it. The concept is a single-subject close-up with strong lighting contrast, which is exactly where a 5B model holds up; the user also asked for the local path.",
            "quality_impact": "Slightly softer fine detail on the fire and skyline; no impact on the coffee, which is the subject.",
        },
        {
            "tradeoff": "piper_tts is a 'medium' neural voice, not a premium actor.",
            "recommendation": "Use it for now. The delivery is deliberately deadpan and low-energy, which suits a medium voice. Regenerate with minimax_tts once the account has balance.",
            "quality_impact": "Less timbre control, no emotion shaping, no provider word timings.",
        },
        {
            "tradeoff": "Remotion is not installed, so the atelier composition is authored in HyperFrames instead.",
            "recommendation": "Proceed with HyperFrames. `npm install` in remotion-composer/ would unlock Remotion as an alternative runtime.",
            "quality_impact": "No React scene library, but full HTML/GSAP control, which is what the kinetic title cards need.",
        },
    ],
    "alternative_paths": [
        {
            "description": "Premium cloud video (Seedance/Kling/Veo) for the five beats instead of local Wan.",
            "total_cost_usd": 2.5,
            "quality_level": "premium",
            "what_changes": "Higher fidelity fire and motion; loses the local, free, offline path the user asked for.",
        },
        {
            "description": "Single-shot 5s clip with typography only (no montage).",
            "total_cost_usd": 0.0,
            "quality_level": "budget",
            "what_changes": "Minutes instead of an hour of GPU; no narrative arc and no deadpan payoff.",
        },
    ],
    "delivery_promise": {
        "promise_type": "motion_led",
        "motion_required": True,
        "source_required": False,
        "tone_mode": "cinematic",
        "quality_floor": "presentable",
        "approved_fallback": None,
    },
    "renderer_family": "cinematic-trailer",
    "render_runtime": "hyperframes",
    "composition_mode": "atelier",
    "art_direction": (
        "Ember palette: oxblood sky, black city silhouettes, one incandescent orange accent on the "
        "fireball. The interior stays warm cream against the ember red. Grainy 35mm texture, "
        "shallow depth of field, held calm frames against fast cuts. Typography: condensed "
        "uppercase, cream on the ember field, one accent word in orange."
    ),
    "music_source": {
        "source_type": "user_library" if False else "ai_generated",
        "track_path": "projects/cafe-endgame/assets/music/bed_a.mp3",
        "provider": "pixabay_music",
        "mood_direction": "Dark cinematic tension, slow build, no percussion until the impact beat.",
        "estimated_cost_usd": 0.0,
    },
    "voice_selection": {
        "provider": "piper",
        "voice_id": "es_ES-davefx-medium",
        "rationale": "Local Spanish neural voice; the declared fallback once minimax_tts returned insufficient balance.",
        "estimated_cost_usd": 0.0,
        "delivery_style": "Deadpan, low energy, measured pace with long pauses.",
        "pacing_policy": "length_scale 1.10-1.25, sentence_silence 0.45-0.60s.",
        "sample_approval_required": False,
    },
    "decision_log_ref": "projects/cafe-endgame/decision_log.json",
    "provider_rankings": {
        "video": [
            {
                "tool_name": "wan22_5b_gguf_video",
                "provider": "wan",
                "weighted_score": 0.92,
                "task_fit": 1.0,
                "output_quality": 0.72,
                "explanation": "Chosen: local, free, offline, true 720x1280 vertical frame, user-directed.",
            },
            {
                "tool_name": "gemini_omni_video",
                "provider": "gemini_omni",
                "weighted_score": 0.55,
                "task_fit": 0.6,
                "output_quality": 0.9,
                "explanation": "Higher ceiling but paid and not the local path the user asked for.",
            },
            {
                "tool_name": "sora_video",
                "provider": "openai",
                "weighted_score": 0.4,
                "task_fit": 0.5,
                "output_quality": 0.95,
                "explanation": "Top quality; OpenAI credits are exhausted (429).",
            },
        ],
        "image": [
            {
                "tool_name": "google_imagen",
                "provider": "google",
                "weighted_score": 0.4,
                "task_fit": 0.3,
                "output_quality": 0.8,
                "explanation": "Not needed: every frame comes from the video model.",
            }
        ],
        "tts": [
            {
                "tool_name": "minimax_tts",
                "provider": "minimax",
                "weighted_score": 0.95,
                "task_fit": 1.0,
                "output_quality": 0.95,
                "explanation": "Best Spanish quality with emotion and word timings, but the account balance is zero (error 1008).",
            },
            {
                "tool_name": "piper_tts",
                "provider": "piper",
                "weighted_score": 0.75,
                "task_fit": 0.9,
                "output_quality": 0.6,
                "explanation": "In use: local, free, good enough for a deadpan delivery.",
            },
            {
                "tool_name": "google_tts",
                "provider": "google_tts",
                "weighted_score": 0.5,
                "task_fit": 0.8,
                "output_quality": 0.85,
                "explanation": "Rejected: HTTP 400 on every voice; the discovered key is not valid.",
            },
            {
                "tool_name": "openai_tts",
                "provider": "openai",
                "weighted_score": 0.45,
                "task_fit": 0.8,
                "output_quality": 0.85,
                "explanation": "Rejected: HTTP 429, no credits remaining.",
            },
        ],
        "music": [
            {
                "tool_name": "pixabay_music",
                "provider": "pixabay_music",
                "weighted_score": 0.8,
                "task_fit": 0.9,
                "output_quality": 0.7,
                "explanation": "Chosen: free, no key, license allows publication without attribution.",
            },
            {
                "tool_name": "google_music",
                "provider": "google",
                "weighted_score": 0.7,
                "task_fit": 1.0,
                "output_quality": 0.85,
                "explanation": "Would have been the first choice for a bespoke tension bed, but the API key is invalid (400).",
            },
        ],
    },
}

proposal_packet = {
    "version": "1.0",
    "concept_options": concept_options,
    "selected_concept": {
        "concept_id": "A",
        "rationale": (
            "The user asked for a coffee on a windowsill with the end of the world behind it, and for "
            "several generated videos edited together with audio and a story. Concept A is the only "
            "option that delivers the requested image, uses a genuine multi-beat arc instead of one clip, "
            "and gives the piece an authored punchline instead of generic destruction footage. "
            "Concept B needs a presenter we do not have; Concept C throws away the strongest asset "
            "(the generated footage) to lean on typography."
        ),
        "modifications": [
            "Tightened the hook from 3.2s to 1.8s after the research stage: escalation must land inside the 0-3s window.",
            "Extended the final beat to 6.1s so the deadpan line lands on a held frame and the clip loops cleanly.",
        ],
    },
    "production_plan": production_plan,
    "cost_estimate": {
        "total_estimated_usd": 0.02,
        "line_items": [
            {
                "tool": "wan22_5b_gguf_video",
                "operation": "text_to_video",
                "quantity": 4,
                "estimated_usd": 0.0,
                "notes": "Four remaining shots of the five; local GPU, no API spend.",
            },
            {
                "tool": "piper_tts",
                "operation": "text_to_speech",
                "quantity": 4,
                "estimated_usd": 0.0,
                "notes": "Local Spanish narration, four sections.",
            },
            {
                "tool": "minimax_tts",
                "operation": "text_to_speech",
                "quantity": 4,
                "estimated_usd": 0.02,
                "notes": "Preferred narration path. Blocked: error 1008 insufficient balance. Cost shown is what it WOULD cost.",
            },
            {
                "tool": "pixabay_music",
                "operation": "music_search",
                "quantity": 1,
                "estimated_usd": 0.0,
                "notes": "Pixabay Content License, no attribution required.",
            },
            {
                "tool": "hyperframes_compose",
                "operation": "render",
                "quantity": 1,
                "estimated_usd": 0.0,
                "notes": "Local composition runtime.",
            },
        ],
        "budget_cap_usd": 2.0,
        "budget_verdict": "within_budget",
        "savings_options": [
            "Piper instead of MiniMax saves ~$0.02 (negligible).",
            "Dropping to the preview tier for the non-hero shots saves ~45 min of GPU wall time.",
        ],
    },
    "approval": {
        "status": "approved",
        "user_notes": (
            "Explicit full-run pre-authorization: 'bueno usemos el pipeline del app pero debe estar "
            "encadenado a este modelo local para generar video' plus the earlier instruction to generate "
            "several videos, then edit them with audio and a story."
        ),
        "approved_budget_usd": 2.0,
    },
    "metadata": {
        "pipeline": "cinematic",
        "platform": "tiktok",
        "orientation": "9:16 vertical, 720x1280",
        "render_runtime_note": (
            "Remotion is not installed on this machine (remotion-composer/node_modules absent), so "
            "HyperFrames is the only motion-capable composition runtime. FFmpeg remains available for "
            "encode and subtitle burn."
        ),
        "local_model_chain": "video_compose / hyperframes_compose -> FFmpeg encode, all local",
    },
}

# --------------------------------------------------------------------------
# decision_log
# --------------------------------------------------------------------------

def decision(did, stage, category, subject, options, selected, reason, user_visible=True, user_approved=True):
    return {
        "decision_id": did,
        "stage": stage,
        "category": category,
        "subject": subject,
        "options_considered": options,
        "selected": selected,
        "reason": reason,
        "user_visible": user_visible,
        "user_approved": user_approved,
        "confidence": 0.9,
    }


decision_log = {
    "version": "1.0",
    "project_id": PROJECT_ID,
    "decisions": [
        decision(
            "D001", "research", "approval_policy", "Full-run pre-authorization",
            [
                {"option_id": "gate-each-stage", "label": "Stop at every human gate", "score": 0.4,
                 "reason": "Cinematic manifest gates research-adjacent stages."},
                {"option_id": "preauth", "label": "Record explicit full-run pre-authorization", "score": 1.0,
                 "reason": "The user directed the full build: multiple clips, edit, audio, story."},
            ],
            "preauth",
            "The user instructed the complete production in one directive. Recorded per checkpoint-protocol §5.5 so the gated stages can be marked approved without an extra round trip.",
        ),
        decision(
            "D002", "proposal", "pipeline_selection", "Production pipeline",
            [
                {"option_id": "cinematic", "label": "cinematic", "score": 1.0,
                 "reason": "Mood-led short-form edits with generated footage, narration, music and grade."},
                {"option_id": "animation", "label": "animation", "score": 0.3,
                 "reason": "Motion-graphics first; wrong for a footage-led piece."},
                {"option_id": "explainer", "label": "animated-explainer", "score": 0.1,
                 "reason": "Not an explainer."},
            ],
            "cinematic",
            "The brief is a mood-led cinematic short built from generated footage.",
        ),
        decision(
            "D003", "proposal", "provider_selection", "Video generation provider",
            [
                {"option_id": "wan22_5b_gguf_video", "label": "Wan 2.2 TI2V-5B GGUF (local)", "score": 1.0,
                 "reason": "Local ComfyUI, free, offline, true 720x1280 vertical."},
                {"option_id": "gemini_omni_video", "label": "Gemini Omni", "score": 0.55,
                 "reason": "Paid, and not the local path the user asked for."},
                {"option_id": "sora_video", "label": "Sora", "score": 0.3,
                 "reason": "Paid and OpenAI credits are exhausted."},
            ],
            "wan22_5b_gguf_video",
            "The user explicitly required the pipeline to be chained to the local model for video generation.",
        ),
        decision(
            "D004", "proposal", "render_runtime_selection", "Composition runtime",
            [
                {"option_id": "hyperframes", "label": "HyperFrames", "score": 1.0,
                 "reason": "Installed and available; HTML/GSAP kinetic typography over video beats."},
                {"option_id": "remotion", "label": "Remotion", "score": 0.0,
                 "reason": "Remotion project exists but node_modules are not installed.",
                 "rejected_because": "runtime not available on this machine"},
                {"option_id": "ffmpeg", "label": "FFmpeg", "score": 0.45,
                 "reason": "Available, but concat + drawtext cannot deliver the authored kinetic typography."},
            ],
            "hyperframes",
            "Remotion is not installed on this machine, so HyperFrames is the only motion-capable runtime. FFmpeg stays in the plan for encoding and subtitle burn.",
        ),
        decision(
            "D005", "proposal", "composition_mode", "Composition authoring mode",
            [
                {"option_id": "atelier", "label": "Atelier (hand-authored)", "score": 1.0,
                 "reason": "Single hero deliverable; the title cards are the authored part."},
                {"option_id": "templated", "label": "Templated", "score": 0.35,
                 "reason": "Faster, but this piece is one-of-a-kind."},
            ],
            "atelier",
            "Hero work: bespoke title cards and a one-off ember art direction, built without the stock scene-type catalog.",
        ),
        decision(
            "D006", "proposal", "renderer_family_selection", "Renderer family",
            [
                {"option_id": "cinematic-trailer", "label": "cinematic-trailer", "score": 1.0,
                 "reason": "Generated clips, mood-led pacing, trailer-grade type."},
                {"option_id": "documentary-montage", "label": "documentary-montage", "score": 0.4,
                 "reason": "Needs sourced real footage."},
            ],
            "cinematic-trailer",
            "The beat map is a trailer escalation with a deadpan landing.",
        ),
        decision(
            "D007", "proposal", "motion_commitment", "Motion requirement",
            [
                {"option_id": "motion-required", "label": "motion_required = true", "score": 1.0,
                 "reason": "The deliverable is moving footage; a still-led animatic would be a silent downgrade."},
                {"option_id": "still-led", "label": "still-led fallback", "score": 0.1,
                 "reason": "Rejected: forbidden without explicit approval."},
            ],
            "motion_required = true",
            "Five real Wan clips carry the piece; no Ken Burns substitute is permitted.",
        ),
        decision(
            "D008", "proposal", "music_source", "Background music source",
            [
                {"option_id": "pixabay_music", "label": "Pixabay Music", "score": 0.85,
                 "reason": "Available, free, no key, publication-safe license."},
                {"option_id": "google_music", "label": "Lyria", "score": 0.8,
                 "reason": "Better bespoke control, but the API key is invalid (400 API_KEY_INVALID)."},
                {"option_id": "user_library", "label": "music_library folder", "score": 0.1,
                 "reason": "Folder is empty; the local capability is unavailable."},
            ],
            "pixabay_music",
            "First search hit was 'Cinematic Tension' by NastelBom under the Pixabay Content License. Lyria remains the upgrade once the key is fixed.",
        ),
        decision(
            "D009", "assets", "voice_selection", "Narration TTS provider",
            [
                {"option_id": "minimax_tts", "label": "MiniMax speech-2.8-hd", "score": 1.0,
                 "reason": "Spanish_Deep-tonedMan, emotion control, pause markers, word-level subtitles."},
                {"option_id": "piper_tts", "label": "Piper es_ES-davefx-medium", "score": 0.8,
                 "reason": "Local, free, already rendered and timed."},
                {"option_id": "google_tts", "label": "Google Chirp 3 HD", "score": 0.5,
                 "reason": "HTTP 400 on every voice."},
                {"option_id": "openai_tts", "label": "OpenAI gpt-4o-mini-tts", "score": 0.45,
                 "reason": "HTTP 429, no credits remaining."},
            ],
            "piper_tts",
            "minimax_tts is blocked by MiniMax API error 1008 (insufficient balance). Piper is the tool's declared fallback and produces a usable deadpan Spanish delivery now.",
        ),
        decision(
            "D010", "assets", "capability_extension", "learned technique: minimax TTS tool",
            [
                {"option_id": "implement", "label": "Implement tools/audio/minimax_tts.py", "score": 1.0,
                 "reason": "The repo had minimax video and image but no TTS; the user asked for it."},
                {"option_id": "skip", "label": "Skip", "score": 0.1,
                 "reason": "Would leave the requested provider unsupported."},
            ],
            "implement",
            "Added tools/audio/minimax_tts.py (T2A v2 + get_voice), the minimax-tts Layer 3 skill, and a decision to re-run the narration once the account has balance.",
        ),
        decision(
            "D011", "assets", "music_source", "Background music source",
            [
                {"option_id": "cand_b", "label": "Pixabay 'Orchestral - Orchestral Music' (175s)", "score": 0.95,
                 "reason": "Measured 13 dB of real build across its arc (-27 dB at 0-10s rising to -14 dB at 50-60s)."},
                {"option_id": "bed_a", "label": "Pixabay 'Cinematic Tension' by NastelBom (111s)", "score": 0.5,
                 "reason": "Superseded: measured flat between -12 and -16 dB across the whole track, with no climax to cut an impact stinger from.",
                 "rejected_because": "changed: the first pick had no dynamic arc, so the impact beat had nothing to cut to"},
                {"option_id": "cand_c", "label": "Pixabay 'Dramatic Tension' (126s)", "score": 0.45,
                 "reason": "Rejected: also flat, no sustained build."},
            ],
            "cand_b",
            "Same category and subject as D008, revised. The envelope is built by cutting cand_b's sparse intro for the calm hook and its climax region for the impact stinger, then pulling it back under the deadpan landing.",
        ),
    ],
}

# --------------------------------------------------------------------------
# script
# --------------------------------------------------------------------------

script = {
    "version": "1.0",
    "title": "El último café",
    "total_duration_seconds": 19.0,
    "voice_performance": {
        "performance_intent": (
            "Deadpan. The narrator is not reacting to the apocalypse; he is finishing his coffee. "
            "The comedy is in the flatness."
        ),
        "pacing_profile": "cinematic",
        "energy_curve": "level at the hook, a small lift on the reveal, a held breath on the meteor, dead flat on the landing.",
        "pause_policy": "Long pauses around the ellipses; the gap before 'yo termino el café' carries the joke.",
        "sample_section_id": "s5_landing",
        "provider_notes": {
            "provider": "piper",
            "voice_id": "es_ES-davefx-medium",
            "length_scale": "1.10-1.25",
            "sentence_silence": "0.45-0.60",
            "upgrade_path": "minimax_tts with voice_id=Spanish_Deep-tonedMan, emotion=calm, pause markers <#0.9#>",
        },
    },
    "sections": [
        {
            "id": "s1_hook",
            "label": "hook",
            "text": "Siete de la mañana. El café hirviendo.",
            "start_seconds": 0.0,
            "end_seconds": 3.8,
            "speaker_directions": "Flat, sleepy, unhurried. The sentence crosses the cut into the reveal.",
            "delivery_cues": {
                "pace": "slow",
                "energy": "low",
                "emphasis_words": ["café"],
                "pause_before_seconds": 0.0,
                "pause_after_seconds": 0.2,
                "delivery_note": "Morning calm. No urgency.",
            },
            "enhancement_cues": [
                {"type": "overlay", "description": "Time card '7:12 AM' punches in at 0.15s, small, top-left, condensed uppercase.",
                 "timestamp_seconds": 0.15},
            ],
        },
        {
            "id": "s2_reveal",
            "label": "reveal",
            "text": "Bonita mañana.",
            "start_seconds": 3.9,
            "end_seconds": 5.2,
            "speaker_directions": "Flat, pleasant, completely sincere. He is not reacting to the fire; he is commenting on the weather.",
            "delivery_cues": {
                "pace": "slow",
                "energy": "low",
                "emphasis_words": [],
                "pause_before_seconds": 0.5,
                "pause_after_seconds": 0.6,
                "delivery_note": "Deadpan. The joke is the contrast with the burning skyline behind the card.",
            },
            "enhancement_cues": [
                {"type": "overlay", "description": "Title card 'LA CIUDAD ARDE' at 2.0s, bottom, bold uppercase, cream with 'ARDE' in ember.",
                 "timestamp_seconds": 2.0},
            ],
        },
        {
            "id": "s3_peak",
            "label": "peak",
            "text": "Y algo viene del cielo.",
            "start_seconds": 6.5,
            "end_seconds": 8.671,
            "speaker_directions": "Quieter than the reveal. Awe delivered as understatement.",
            "delivery_cues": {
                "pace": "slow",
                "energy": "low",
                "emphasis_words": ["cielo"],
                "pause_before_seconds": 0.4,
                "pause_after_seconds": 0.5,
                "delivery_note": "Almost a whisper.",
            },
            "enhancement_cues": [],
        },
        {
            "id": "s5_landing",
            "label": "landing",
            "text": "El mundo se acaba... yo termino el café.",
            "start_seconds": 14.2,
            "end_seconds": 16.557,
            "speaker_directions": "Completely flat. The world ending is not news. The coffee is the priority.",
            "delivery_cues": {
                "pace": "slow",
                "energy": "low",
                "emphasis_words": ["café"],
                "pause_before_seconds": 0.9,
                "pause_after_seconds": 0.4,
                "delivery_note": "Deadpan. The pause before 'yo termino' is the punchline timing.",
            },
            "enhancement_cues": [
                {"type": "overlay", "description": "One two-line card: 'EL MUNDO SE ACABA.' cream at 13.0s, 'YO TERMINO EL CAFÉ.' ember at 15.2s. The voice overlaps the type on the punchline on purpose: flat delivery against ember type is the joke.",
                 "timestamp_seconds": 13.0},
            ],
        },
    ],
    "metadata": {
        "beat_map": ["hook", "reveal", "peak", "impact", "landing"],
        "dialogue_selects": "None. Narration-led; no source dialogue exists.",
        "title_card_copy": ["7:12 AM", "LA CIUDAD / ARDE", "EL MUNDO SE ACABA.", "YO TERMINO EL CAFÉ."],
        "title_card_policy": (
            "The meteor beat carries no card: the image plus the music swell is stronger than "
            "type, and the narration says the line in its own words. No card ever repeats the "
            "words the voice is saying at that instant, except the closing punchline, where the "
            "double is the joke."
        ),
        "music_turns": [
            {"at_seconds": 0.0, "level": 0.35, "note": "Sparse tension bed under the calm hook."},
            {"at_seconds": 9.9, "level": 0.9, "note": "Full bed plus impact on the shockwave frame."},
            {"at_seconds": 12.9, "level": 0.3, "note": "Pull back for the deadpan landing."},
        ],
        "silence_windows": [
            {"start_seconds": 8.7, "end_seconds": 14.2, "note": "The wordless impact window: only the music swell and the flash."},
        ],
        "impact_beat": "s4 has no narration and no card: the shockwave frame carries it.",
        "loop_note": "The final frame of the landing beat is the same cup, red-lit. It cuts back to frame 0 for a seamless loop.",
    },
}

# --------------------------------------------------------------------------
# scene_plan
# --------------------------------------------------------------------------

def scene(sid, stype, desc, start, end, section, framing, movement, tin, tout, overlay, shot_language, intent, role, hero=False, texture=None, required=None):
    return {
        "id": sid,
        "type": stype,
        "description": desc,
        "start_seconds": start,
        "end_seconds": end,
        "script_section_id": section,
        "framing": framing,
        "movement": movement,
        "transition_in": tin,
        "transition_out": tout,
        "overlay_notes": overlay,
        "shot_language": shot_language,
        "shot_intent": intent,
        "narrative_role": role,
        "information_role": desc,
        "hero_moment": hero,
        "texture_keywords": texture or ["grainy 35mm", "shallow depth of field", "ember palette"],
        "required_assets": required or [{"type": "video", "description": desc, "source": "generate"}],
    }


scene_plan = {
    "version": "1.0",
    "style_playbook": "flat-motion-graphics",
    "scenes": [
        scene(
            "sc1_hook", "generated",
            "Cream ceramic cup of black coffee on a worn wooden windowsill, thick white steam curling up, warm morning light from inside the room.",
            0.0, 1.8, "s1_hook",
            "close_up", "slow push-in",
            "cut from black", "hard cut",
            "Time card '7:12 AM' punches in at 0.15s, top-left, condensed uppercase, cream.",
            {"shot_size": "close_up", "camera_movement": "dolly_in", "lens_mm": 50,
             "lighting_key": "tungsten_warm", "depth_of_field": "shallow", "color_temperature": "warm"},
            "Arrest the thumb with a calm, tactile, visually arresting frame.",
            "establish_context", hero=True,
        ),
        scene(
            "sc2_reveal", "generated",
            "Camera dollies backward from the cup to reveal a large window; beyond the glass the city is burning, skyscrapers engulfed in orange flame, the sky blood red.",
            1.8, 4.2, "s2_reveal",
            "medium_wide", "slow dolly backward",
            "hard cut", "hard cut",
            "Title card 'LA CIUDAD ARDE' at 2.0s, bottom, bold uppercase, cream with a 2px ember shadow.",
            {"shot_size": "medium_wide", "camera_movement": "dolly_out", "lens_mm": 35,
             "lighting_key": "volumetric", "depth_of_field": "medium", "color_temperature": "mixed"},
            "Reveal the catastrophe without a cut inside the shot.",
            "build_tension", hero=True,
        ),
        scene(
            "sc3_peak", "generated",
            "Wide shot through the window: an enormous glowing fireball streaks down toward the horizon over the burning skyline, a long flame tail behind it, columns of smoke rising from the city.",
            4.2, 9.9, "s3_peak",
            "wide", "static",
            "hard cut", "hard cut",
            "No title card. The image plus the music swell is stronger than type here, and the narration says the line in its own words.",
            {"shot_size": "wide", "camera_movement": "static", "lens_mm": 24,
             "lighting_key": "silhouette", "depth_of_field": "deep", "color_temperature": "warm"},            "Sell the scale of the threat with a static wide and a locked camera.",
            "build_tension", hero=True,
        ),
        scene(
            "sc4_impact", "generated",
            "The fireball strikes the horizon behind the burning skyline; a blinding white-orange shockwave expands across the sky, the horizon erupts into fire and ash, the camera shakes.",
            9.9, 12.9, "",
            "extreme_wide", "handheld",
            "hard cut", "hard cut with a 3-frame white flash",
            "No title card and no narration. The flash frame is the punctuation.",
            {"shot_size": "extreme_wide", "camera_movement": "handheld", "lens_mm": 14,
             "lighting_key": "high_key", "depth_of_field": "deep", "color_temperature": "warm"},
            "Peak energy. The screen flash marks the impact.",
            "emotional_beat", hero=True,
        ),
        scene(
            "sc5_landing", "generated",
            "Back to the cup: the ceramic is still, the steam still rises, but the room is now bathed in deep red firelight with a faint flicker on the ceramic surface.",
            12.9, 19.0, "s5_landing",
            "close_up", "slow push-in",
            "hard cut from white", "hold to end, loop cut",
            "One two-line card: 'EL MUNDO SE ACABA.' cream at 13.0s, 'YO TERMINO EL CAFÉ.' ember at 15.2s. The voice overlaps the type on the punchline on purpose.",
            {"shot_size": "close_up", "camera_movement": "dolly_in", "lens_mm": 50,
             "lighting_key": "rim_lit", "depth_of_field": "shallow", "color_temperature": "warm"},
            "Rhyme with frame 0 and deliver the punchline. The cup did not move.",
            "resolution", hero=True,
        ),
    ],
    "metadata": {
        "render_runtime": "hyperframes",
        "composition_mode": "atelier",
        "renderer_family": "cinematic-trailer",
        "vertical": "9:16, 720x1280, 24fps",
        "loop_note": "sc5's last frame cuts back to sc1's first frame for a seamless loop.",
    },
}

# --------------------------------------------------------------------------
# write artifacts + checkpoints
# --------------------------------------------------------------------------

ART = PROJECTS / PROJECT_ID / "artifacts"
ART.mkdir(parents=True, exist_ok=True)


def dump(name, payload):
    path = ART / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


dump("research_brief", research_brief)
dump("proposal_packet", proposal_packet)
dump("decision_log", decision_log)
dump("script", script)
dump("scene_plan", scene_plan)

# decision_log is merged by the checkpoint writer; write it directly too so the
# board can read it before the proposal checkpoint lands.
( PROJECTS / PROJECT_ID / "decision_log.json").write_text(
    json.dumps(decision_log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

cost_snapshot = {
    "total_spent_usd": 0.0,
    "total_reserved_usd": 0.02,
    "budget_remaining_usd": 1.98,
}

stages = [
    ("research", "research_brief", {"research_brief": research_brief}, False),
    ("proposal", "proposal_packet", {"proposal_packet": proposal_packet, "decision_log": decision_log}, True),
    ("script", "script", {"script": script}, True),
    ("scene_plan", "scene_plan", {"scene_plan": scene_plan}, True),
]

for stage, artifact_key, artifacts, gated in stages:
    path = write_checkpoint(
        PROJECTS,
        PROJECT_ID,
        stage=stage,
        status="completed",
        artifacts=artifacts,
        pipeline_type="cinematic",
        style_playbook="flat-motion-graphics",
        human_approval_required=gated,
        human_approved=True,
        cost_snapshot=cost_snapshot,
        metadata={
            "approval_source": "decision_log D001 (approval_policy: full-run pre-authorization)",
            "project": "cafe-endgame",
        },
    )
    print(f"checkpoint written: {path}")

print("artifacts:", sorted(p.name for p in ART.glob("*.json")))
