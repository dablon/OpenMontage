"""Release the board's armed approval and switch the run to automatic gates.

Triggered by the user's chat message, which is the wake-up for a decision that
was armed on the Backlot board (AGENT_GUIDE -> Gate Approval Channel, rule 1).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.checkpoint import write_checkpoint  # noqa: E402
from lib.gate_approval import (  # noqa: E402
    clear_gate_response,
    read_gate_response,
    write_approval_policy,
)

PD = Path("projects")
PID = "chibi-shonen-hero-20s"
A = PD / PID / "artifacts"

script = json.loads((A / "script.json").read_text(encoding="utf-8"))
decision_log = json.loads((A / "decision_log.json").read_text(encoding="utf-8"))

# 1. The board armed an approval for the script stage.
armed = read_gate_response(PD / PID)
if not armed or armed.get("stage") != "script" or armed.get("decision") != "approve":
    raise SystemExit(f"no usable armed decision: {armed}")

# 2. Apply it: re-write the script checkpoint as completed + human_approved.
path = write_checkpoint(
    PD, PID, "script", "completed",
    {"script": script, "decision_log": decision_log},
    pipeline_type="animation",
    human_approval_required=True,
    human_approved=True,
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
                      "because 1.15s of the 20s is deliberate comedic silence plus a 2.5s silent "
                      "title card. Speech-only pace is ~178 WPM, inside the band. The silence is "
                      "the comedy - it is not trimmed."),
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
        "approved_via": "backlot board APPROVE button (gate_response.json)",
        "approved_at": armed.get("created_at"),
    },
)
print("script checkpoint ->", path, "| status=completed, human_approved=True")

# 3. Consume the armed decision so it is not re-applied.
clear_gate_response(PD / PID)
print("armed decision consumed")

# 4. Switch the run to automatic gates - the user asked for the automatic
#    option and is running the session through board clicks.
write_approval_policy(PD / PID, PID, "automatic")
print("approval policy -> automatic")

# 5. Log the pre-authorization, as AGENT_GUIDE requires for automatic mode.
decision_log["decisions"].append({
    "decision_id": "d-015", "stage": "script", "category": "approval_policy",
    "subject": "Full-run pre-authorization for the remaining gates",
    "options_considered": [
        {"option_id": "preauthorized_automatic",
         "label": "Automatic - the agent approves its own gates and keeps going",
         "score": 0.9,
         "reason": ("The user asked for the automatic option when requesting the board approval "
                    "channel, and is driving the session through board clicks. Under the automatic "
                    "policy lib/checkpoint.py writes gated stages as completed with "
                    "human_approved=True and stamps metadata.auto_approved, so no gate stalls the "
                    "run again."),
         "rejected_because": ""},
        {"option_id": "per_gate_approval",
         "label": "Per-gate approval - stop at scene_plan, assets and publish",
         "score": 0.4,
         "reason": ("Keeps the human review of the assets filmstrip, which is the gate that catches "
                    "a bad asset before a full render."),
         "rejected_because": ("Explicitly declined by the user in favour of the automatic option. "
                              "Reversible at any time with one click on the board's AUTO-APPROVE "
                              "toggle, or 'python scripts/gate.py policy <id> --mode manual'.")},
    ],
    "selected": "preauthorized_automatic",
    "reason": ("The user asked for an automatic option when he requested the board approval channel. "
               "This is the 'explicit full-run pre-authorization' AGENT_GUIDE contemplates, and it is "
               "recorded here so the audit trail shows why the remaining gates did not stop the run. "
               "The assets gate is NOT skipped in substance: the sample-first protocol still "
               "generates the reference sheet and one hero shot and self-reviews them before the "
               "remaining shots are batched, and any provider failure still escalates instead of "
               "degrading silently."),
    "user_visible": True, "user_approved": True, "confidence": 0.95,
})
(A / "decision_log.json").write_text(
    json.dumps(decision_log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("decision_log.json -> %d decisions (d-015 approval_policy logged)" % len(decision_log["decisions"]))
