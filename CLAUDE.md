# OpenMontage

**MANDATORY: Read [`AGENT_GUIDE.md`](AGENT_GUIDE.md) before responding to ANY user message.**

Do not act on the user's request until you have read AGENT_GUIDE.md.
It contains routing rules that determine your first action based on what the user asked.
Skipping it WILL cause you to take the wrong action.

There are no instructions in this file. All instructions are in AGENT_GUIDE.md.

## Local fork note

This checkout is wired to a **local ComfyUI serving Wan 2.2 TI2V-5B (GGUF)** on
this machine. Video generation is free and offline here.

- Skill: `wan22-5b-local` (see `.claude/skills/wan22-5b-local/SKILL.md`).
- Render with `scripts/wan22_render.py`; install or verify the model stack with
  `scripts/setup_wan22_models.py`.
- Operating guide: **`GUIA-AGENTES.md`** — read it before the first local render.

When a task is about generating video, prefer the local `wan22_5b_gguf_video`
tool over any paid cloud provider.
