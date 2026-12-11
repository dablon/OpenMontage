---
description: Open the Backlot living storyboard — the browser board that shows pipeline stages, script, scene plan, and generated assets live as a production runs. Usage: /backlot [project-id (optional — defaults to the current/most recent project)]
---

Open the Backlot board for the requested project:

```bash
python -m backlot open $ARGUMENTS
```

- No argument → open the library view (all projects): `python -m backlot open`
- The command is idempotent: it starts the Backlot server if it isn't running, then opens the browser at the project's board.
- If the command fails, report it and continue with whatever the user asked — the board is never a blocker.
- The board derives everything from disk (`projects/<id>/` checkpoints, artifacts, assets, events). You never update the UI manually; keep checkpoints and artifacts honest per `skills/meta/checkpoint-protocol.md` and the board stays honest too.

**The board can answer a gate.** Its review-gate card has APPROVE / REQUEST CHANGES buttons and an AUTO-APPROVE toggle.

- Before interpreting any user message, check for an armed decision:
  `python scripts/gate.py status <project-id>`
  If a decision is armed for the stage currently at `awaiting_human`, act on it — the chat message is only the wake-up.
- `approve` → re-write the checkpoint as `completed` with `human_approved=True`, then `python scripts/gate.py consume <project-id>`.
- `reject` → treat the note as revision feedback, revise, re-review, re-checkpoint.
- `policy: "automatic"` → the run pre-authorized the rest of itself. Write gated stages as `completed` with `human_approved=True` and keep going without ending your turn. Record it once in the `decision_log` as `category: "approval_policy"`.
- The board never writes checkpoints. Approving there arms a decision; only you advance the stage.

