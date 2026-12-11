"""Validate the cafe-endgame artifacts against their schemas and print every error."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jsonschema import Draft202012Validator  # noqa: E402

ART = ROOT / "projects" / "cafe-endgame" / "artifacts"
PAIRS = [
    ("research_brief", "research_brief"),
    ("proposal_packet", "proposal_packet"),
    ("decision_log", "decision_log"),
    ("script", "script"),
    ("scene_plan", "scene_plan"),
]

total = 0
for filename, artifact_name in PAIRS:
    schema = json.loads((ROOT / "schemas" / "artifacts" / f"{filename}.schema.json").read_text(encoding="utf-8"))
    data = json.loads((ART / f"{filename}.json").read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    print(f"=== {artifact_name}: {len(errors)} error(s)")
    for err in errors:
        path = ".".join(str(p) for p in err.path) or "(root)"
        total += 1
        print(f"  - {path}: {err.message[:300]}")
print(f"\nTOTAL ERRORS: {total}")
