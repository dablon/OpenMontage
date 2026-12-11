"""End-to-end test for the Backlot gate-approval channel.

Covers the four things that could silently break:
  1. the module imports and the CLI works;
  2. a gated stage written under "automatic" policy is auto-approved;
  3. the same stage under "manual" policy still raises GATE VIOLATION;
  4. a board decision round-trips through gate_response.json.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.checkpoint import PROJECTS_DIR, CheckpointValidationError, init_project, write_checkpoint
from lib.gate_approval import (
    clear_gate_response,
    gate_state,
    read_gate_response,
    write_approval_policy,
    write_gate_response,
)

FAILURES = []


def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    if not condition:
        FAILURES.append(f"{label}: {detail}")
    print(f"  [{status}] {label}" + (f"  ({detail})" if detail and not condition else ""))


def main():
    tmp = Path(tempfile.mkdtemp(prefix="gate-test-"))
    # Redirect PROJECTS_DIR by monkeypatching the module attribute used by checkpoint.
    import lib.checkpoint as cp
    cp.PROJECTS_DIR = tmp
    import scripts.gate as gate_cli  # noqa: F401  (import check)

    # Reuse the real, already schema-valid artifacts from the live project so
    # the checkpoint machinery runs its real artifact validation.
    live = Path(__file__).resolve().parents[1] / "projects" / "chibi-shonen-hero-20s" / "artifacts"
    research_brief = json.loads((live / "research_brief.json").read_text(encoding="utf-8"))
    proposal_packet = json.loads((live / "proposal_packet.json").read_text(encoding="utf-8"))

    print("1. module + CLI import")
    check("lib.gate_approval imports", True)
    check("scripts/gate imports", True)

    print("\n2. manual policy keeps the gate hard")
    pid = "gate-test-manual"
    init_project(pid, title="Gate Test", pipeline_type="animation", pipeline_dir=tmp)
    # research is not gated in the animation manifest - complete it first so
    # the prerequisite check does not fire before the gate check.
    write_checkpoint(tmp, pid, "research", "completed",
                     {"research_brief": research_brief}, pipeline_type="animation")
    try:
        write_checkpoint(tmp, pid, "proposal", "completed",
                         {"proposal_packet": proposal_packet}, pipeline_type="animation")
        check("manual: completed without approval raises GATE VIOLATION", False, "no raise")
    except CheckpointValidationError as exc:
        check("manual: completed without approval raises GATE VIOLATION",
              "GATE VIOLATION" in str(exc), str(exc)[:140])

    print("\n3. automatic policy auto-approves")
    write_approval_policy(tmp / pid, pid, "automatic")
    check("policy reads back as automatic",
          gate_state(tmp / pid)["policy"] == "automatic")
    path = write_checkpoint(tmp, pid, "proposal", "awaiting_human",
                            {"proposal_packet": proposal_packet},
                            pipeline_type="animation")
    data = json.loads(path.read_text(encoding="utf-8"))
    check("auto: awaiting_human became completed", data["status"] == "completed",
          f"got {data['status']}")
    check("auto: human_approved is true", data["human_approved"] is True)
    check("auto: metadata.auto_approved stamped",
          (data.get("metadata") or {}).get("auto_approved") is True)

    print("\n4. board decision round-trip")
    payload = write_gate_response(tmp / pid, pid, "proposal", "approve", "looks good")
    check("response written", payload["decision"] == "approve")
    read_back = read_gate_response(tmp / pid)
    check("response readable", read_back and read_back["note"] == "looks good")
    check("gate_state exposes the pending decision",
          gate_state(tmp / pid)["pending_decision"] == "approve")
    check("clear removes the response", clear_gate_response(tmp / pid) is True)
    check("response gone after clear", read_gate_response(tmp / pid) is None)

    print("\n5. invalid decisions are rejected")
    try:
        write_gate_response(tmp / pid, pid, "proposal", "maybe")
        check("unknown decision raises", False, "no raise")
    except ValueError:
        check("unknown decision raises", True)

    shutil.rmtree(tmp, ignore_errors=True)
    print("\n" + ("ALL CHECKS PASSED" if not FAILURES else "FAILURES:\n  " + "\n  ".join(FAILURES)))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
