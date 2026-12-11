"""Gate approval transport — the channel between the Backlot board and the agent.

Why this exists
---------------
Gates are a *human* decision. Until now the only channel for that decision was
a chat message, which meant the board — the surface the human is actually
looking at — could show a gate but could not answer it. The board's own copy
said "reply in chat to approve or request changes", which is honest but is a
round trip through another surface for something the board should be able to
carry.

This module defines that channel:

* ``gate_response.json`` — a *request* written by the board when the human
  presses APPROVE or REQUEST CHANGES. It is NOT an approval: only the agent
  writes checkpoints, so the checkpoint's ``human_approved`` flag is still the
  single source of truth for "this gate was approved".
* ``approval_policy.json`` — the run's gate policy. ``"manual"`` (default)
  pauses the agent at every gated stage. ``"automatic"`` is an explicit
  full-run pre-authorization: the agent approves its own gates and continues.

Governance
----------
``"automatic"`` is exactly the "explicit full-run pre-authorization" the
AGENT_GUIDE contemplates, and it carries the same requirement: it MUST be
recorded in ``decision_log`` under ``category: "approval_policy"``. The
checkpoint writer cannot enforce that (it does not own the decision log), so
the agent records it once, at the moment the policy is read, and the policy
change is visible in the audit trail.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

GATE_RESPONSE_FILE = "gate_response.json"
APPROVAL_POLICY_FILE = "approval_policy.json"

DECISIONS = ("approve", "reject")
MODES = ("manual", "automatic")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Optional[dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, OSError):
        return None


def _write_json(path: Path, data: dict[str, Any]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    tmp.replace(path)
    return data


# ---------------------------------------------------------------- responses


def write_gate_response(
    project_dir: Path,
    project_id: str,
    stage: str,
    decision: str,
    note: str = "",
    actor: str = "board",
) -> dict[str, Any]:
    """Record a human decision about a gate.

    Raises ``ValueError`` on an unknown decision. The caller (HTTP layer)
    turns that into a 400.
    """
    decision = str(decision or "").strip().lower()
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}, got {decision!r}")
    stage = str(stage or "").strip()
    if not stage:
        raise ValueError("stage is required")

    payload = {
        "project_id": project_id,
        "stage": stage,
        "decision": decision,
        "note": str(note or "").strip(),
        "actor": str(actor or "board"),
        "created_at": _now(),
    }
    project_dir = Path(project_dir)
    _write_json(project_dir / GATE_RESPONSE_FILE, payload)
    return payload


def read_gate_response(project_dir: Path) -> Optional[dict[str, Any]]:
    """The pending gate request, if any."""
    return _read_json(Path(project_dir) / GATE_RESPONSE_FILE)


def gate_response_for_stage(
    project_dir: Path, stage: str
) -> Optional[dict[str, Any]]:
    """The pending gate request only when it targets ``stage``."""
    response = read_gate_response(project_dir)
    if not response:
        return None
    if response.get("stage") != stage:
        return None
    return response


def clear_gate_response(project_dir: Path) -> bool:
    """Consume the pending gate request. Returns True when one was removed."""
    path = Path(project_dir) / GATE_RESPONSE_FILE
    if path.exists():
        path.unlink()
        return True
    return False


# ------------------------------------------------------------------ policy


def read_approval_policy(project_dir: Path) -> str:
    """The run's gate policy — ``"manual"`` (default) or ``"automatic"``."""
    data = _read_json(Path(project_dir) / APPROVAL_POLICY_FILE)
    mode = (data or {}).get("mode")
    return mode if mode in MODES else "manual"


def write_approval_policy(
    project_dir: Path, project_id: str, mode: str
) -> dict[str, Any]:
    """Set the run's gate policy.

    Raises ``ValueError`` on an unknown mode.
    """
    mode = str(mode or "").strip().lower()
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    payload = {
        "project_id": project_id,
        "mode": mode,
        "updated_at": _now(),
    }
    _write_json(Path(project_dir) / APPROVAL_POLICY_FILE, payload)
    return payload


def is_auto_approved(project_dir: Path) -> bool:
    """True when the run opted into automatic gate approval."""
    return read_approval_policy(project_dir) == "automatic"


def gate_state(project_dir: Path) -> dict[str, Any]:
    """Everything the board needs to render the gate controls."""
    project_dir = Path(project_dir)
    response = read_gate_response(project_dir)
    return {
        "policy": read_approval_policy(project_dir),
        "response": response,
        "pending_decision": (response or {}).get("decision"),
        "pending_stage": (response or {}).get("stage"),
    }
