"""Write the script-stage checkpoint at the human gate."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.checkpoint import write_checkpoint  # noqa: E402

PD = Path("projects")
PID = "chibi-shonen-hero-20s"
A = PD / PID / "artifacts"

script = json.loads((A / "script.json").read_text(encoding="utf-8"))

path = write_checkpoint(
    PD, PID, "script", "awaiting_human",
    {"script": script},
    pipeline_type="animation",
    human_approval_required=True,
    human_approved=False,
    review={
        "findings": [
            {"severity": "suggestion",
             "note": ("Research is integrated as timing discipline rather than as spoken content "
                      "(decision_log d-014). A spoken statistic would break the bathos and would "
                      "contradict this piece's own rule that the punchline lands on an image rather "
                      "than on text. Every section carries its supporting finding in source_ref so "
                      "the reviewer can verify the claim without a word of it being spoken."),
             "status": "accepted-by-contract"},
            {"severity": "suggestion",
             "note": ("Effective delivery lands at ~165 WPM against a 180-200 short-form target, "
                      "because 1.15s of the 20s is deliberate comedic silence (the s3 before-blast "
                      "tail and the s4 dead tail) plus a 2.5s silent title card. Speech-only pace is "
                      "~178 WPM, inside the band. The silence is the comedy - it is not trimmed."),
             "status": "accepted"},
            {"severity": "suggestion",
             "note": ("The narrator and the character are two separate voices on two separate tracks. "
                      "The MiniMax provider must render s1-s4 as ONE narrator track for voice "
                      "continuity - splitting per section would change the timbre between beats."),
             "status": "recorded-in-provider-notes"},
            {"severity": "nitpick",
             "note": ("'Rayo Kohaku' is an invented attack name and needs a pronunciation guide in the "
                      "TTS prompt; it is recorded on s5 but should be moved to s3, where the name is "
                      "actually spoken."),
             "status": "accepted"},
        ],
        "critical": 0, "suggestions": 3, "nitpicks": 1, "rounds": 1,
        "manifest_review_focus_checked": True,
    },
    cost_snapshot={"total_spent_usd": 0, "total_reserved_usd": 2.494, "budget_remaining_usd": 0.506},
    metadata={
        "total_words": 49,
        "word_budget": 50,
        "word_count_delta_pct": -2.0,
        "sections": len(script["sections"]),
        "audio_architecture": "narrator_plus_characters",
        "narration_cost_estimate_usd": 0.06,
        "voice_sample_required": True,
        "voice_sample_section": "s5",
        "next_gate": "assets (sample-first: reference sheet + one 6s hero shot)",
    },
)
print("script checkpoint ->", path)
