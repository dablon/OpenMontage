"""Gate approval CLI — the agent's side of the Backlot approval channel.

The Backlot board can now answer a gate: APPROVE / REQUEST CHANGES write a
request into the project directory, and the agent reads it here. The agent
still owns the checkpoint, so a board approval never advances a stage on its
own — it arms the decision, and the agent acts on it.

Usage
-----
    python scripts/gate.py status  <project-id>
    python scripts/gate.py consume <project-id> [--stage <stage>]
    python scripts/gate.py policy  <project-id> --mode automatic|manual

``status`` prints the pending gate, the run's policy and any armed decision.
``consume`` prints the armed decision for a stage and clears it — the agent
calls this after it has written the completed checkpoint.
``policy`` reads or sets the run's gate policy. Setting ``automatic`` is the
explicit full-run pre-authorization the AGENT_GUIDE requires to be recorded in
the decision log under ``category: "approval_policy"``.

Exit codes
----------
0  success
2  no armed decision for the requested stage
3  invalid usage
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.checkpoint import PROJECTS_DIR  # noqa: E402
from lib.gate_approval import (  # noqa: E402
    MODES,
    clear_gate_response,
    gate_state,
    read_gate_response,
    write_approval_policy,
)


def _project_dir(project_id: str) -> Path:
    if any(c in project_id for c in "/\\:") or project_id in (".", ".."):
        raise SystemExit(f"invalid project id: {project_id!r}")
    path = PROJECTS_DIR / project_id
    if not path.is_dir():
        raise SystemExit(f"unknown project: {project_id}")
    return path


def _pending_gate_stage(project_dir: Path) -> str | None:
    """The stage currently parked at awaiting_human, if any."""
    try:
        from lib.checkpoint import read_checkpoint, get_pipeline_stages
    except Exception:
        return None
    pipeline_type = None
    marker = project_dir / "project.json"
    try:
        pipeline_type = json.loads(marker.read_text(encoding="utf-8")).get("pipeline_type")
    except Exception:
        pass
    for stage in get_pipeline_stages(pipeline_type):
        cp = read_checkpoint(PROJECTS_DIR, project_dir.name, stage)
        if cp and cp.get("status") == "awaiting_human":
            return stage
    return None


def cmd_status(args: argparse.Namespace) -> int:
    project_dir = _project_dir(args.project_id)
    gate = gate_state(project_dir)
    pending_stage = _pending_gate_stage(project_dir)
    response = read_gate_response(project_dir)
    out = {
        "project_id": args.project_id,
        "policy": gate["policy"],
        "awaiting_human_stage": pending_stage,
        "armed_decision": response,
        "decision_is_current": bool(
            response and pending_stage and response.get("stage") == pending_stage
        ),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_consume(args: argparse.Namespace) -> int:
    project_dir = _project_dir(args.project_id)
    response = read_gate_response(project_dir)
    if not response:
        print(json.dumps({"armed_decision": None}, indent=2, ensure_ascii=False))
        return 2
    stage = args.stage or _pending_gate_stage(project_dir)
    if stage and response.get("stage") != stage:
        print(
            json.dumps(
                {
                    "armed_decision": response,
                    "error": f"decision targets stage {response.get('stage')!r}, not {stage!r}",
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 2
    clear_gate_response(project_dir)
    print(json.dumps({"armed_decision": response, "consumed": True}, indent=2, ensure_ascii=False))
    return 0


def cmd_policy(args: argparse.Namespace) -> int:
    project_dir = _project_dir(args.project_id)
    if args.mode:
        if args.mode not in MODES:
            raise SystemExit(f"mode must be one of {list(MODES)}")
        write_approval_policy(project_dir, args.project_id, args.mode)
    print(json.dumps(gate_state(project_dir), indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Backlot gate approval CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="show the pending gate and policy")
    p_status.add_argument("project_id")
    p_status.set_defaults(func=cmd_status)

    p_consume = sub.add_parser("consume", help="read and clear the armed decision")
    p_consume.add_argument("project_id")
    p_consume.add_argument("--stage", default=None)
    p_consume.set_defaults(func=cmd_consume)

    p_policy = sub.add_parser("policy", help="read or set the gate policy")
    p_policy.add_argument("project_id")
    p_policy.add_argument("--mode", choices=list(MODES), default=None)
    p_policy.set_defaults(func=cmd_policy)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
