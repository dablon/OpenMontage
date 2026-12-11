# Driving a Full Video Pipeline with OpenCode / Claude Code

How to make the agent run an end-to-end OpenMontage production (research →
proposal → script → scene plan → assets → edit → compose → publish) instead of
handing you one raw generated clip. Worked example: `projects/cafe-endgame/`
(19 s TikTok, 5 Wan shots, VO + music + title cards).

## 0. Before you open the agent

```powershell
# ComfyUI must be up (local Wan 2.2 TI2V-5B)
Invoke-RestMethod http://127.0.0.1:8188/system_stats | Select-Object devices

# Model stack verified once per install
.\.venv\Scripts\python.exe scripts\setup_wan22_models.py --verify
```

The agent will do this as preflight — but if ComfyUI is down you want to know
before it starts burning your context window rediscovering it.

## 1. The one command that starts everything

### Claude Code

```powershell
claude
# inside the session:
/reel Vertical 9:16 TikTok, cinematic, ~20s: "el último café antes del apocalipsis". Local Wan for video, TTS narration in Spanish, music bed, title cards. Full pipeline, not a single clip.
```

`/reel` lives in `.claude/commands/reel.md` and forces Rule Zero: read
`AGENT_GUIDE.md`, pick the pipeline from `pipeline_defs/`, run preflight,
execute stage by stage, checkpoint, log decisions. Open it in a second tab:

```powershell
claude
/backlot cafe-endgame     # living storyboard, observer only, never a blocker
```

### OpenCode

```powershell
opencode                  # TUI, in the repo root
/reel <same request>      # ported to .opencode/commands/reel.md (Dec 2026)
```

OpenCode **does not read `.claude/commands/`** — that is why `/reel` was
Claude-only until now. All four commands (`reel`, `backlot`, `ink-art`,
`animated-drawing`) are mirrored in `.opencode/commands/`.

### Headless / scripted (no TUI)

Slash commands are a composer feature. For `opencode run` paste the request
with the pipeline directive spelled out:

```powershell
opencode run --auto --title cafe-v2 `
  "Full OpenMontage production request. Follow AGENT_GUIDE.md Rule Zero: identify the pipeline in pipeline_defs/, read its manifest, run preflight/tool discovery, execute stage by stage with checkpoint-protocol, log every provider decision in decision_log. Do NOT deliver a single raw clip — pipeline output only. Request: <what you want>"
```

- `--auto` auto-approves permissions that aren't an explicit `deny` (your
  `opencode.json` denies `.env` reads — the agent can never see your keys).
- `--format json` if you're piping it into something.
- `git push` still asks even with `--auto` (config rule). Good.

## 2. What you answer at each gate

The pipeline pauses at checkpoints. Expected answers, in order:

| Gate | Agent asks | You say |
|---|---|---|
| Proposal | concept options + cost/time estimate | "concept B, run all renders at quality tier, full pre-authorization for the rest" |
| Pre-authorization | permission to spend ~22 min GPU × N shots | yes/no — this is the ONLY gate you must not rubber-stamp blindly |
| Mid-render | nothing (it's waiting on ComfyUI) | leave it alone |
| Review | contact sheet / snapshots | react to what you SEE, not what the plan said |
| Final | deliverable path | verify yourself (§4) |

Recording the pre-authorization matters: it goes into `decision_log` as an
`approval_policy` entry, so gated stages can be marked completed honestly.

## 3. The recipes that keep it honest

Copy-paste these when the agent drifts:

**Refuse a raw clip:**
> "That is a generated clip, not a production. Which pipeline stage are we in, which checkpoint is open, and what artifact does the next stage write?"

**Force provider preflight (never let it assume paid APIs work):**
> "Before using any cloud provider, run registry.provider_menu_summary() and report which providers are actually live on this machine. Announce every fallback you take and log it in decision_log."

**Force visual verification (the expensive-bug catcher):**
> "Don't tell me the composition is fine from the JSON. Run hyperframes snapshot at the title-card timestamps, read the PNGs, and tell me what you see — specifically whether the narration text repeats any on-screen card verbatim."

**Resume after crash/close:**
```powershell
opencode --continue                 # last session
opencode --session <id>             # specific one
```
Sessions aside, the real resume state is **on disk**: `projects/<id>/checkpoint_*.json`
+ `artifacts/`. A fresh agent in a fresh session can pick up mid-pipeline —
tell it: "Resume project cafe-endgame from the last open checkpoint."

**Stop mid-render correctly:** never kill ComfyUI. Let the running job finish
(~22 min at quality tier) or cancel the job via the ComfyUI queue; the agent
should checkpoint assets already done before retrying only what's missing.

## 4. Verification commands you run YOURSELF

Don't trust the completion message. In a plain PowerShell:

```powershell
# Deliverable geometry + duration + codecs
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate `
  -show_entries format=duration,size -of default=nw=1 out\<video>.mp4

# Checkpoints all completed
Get-ChildItem projects\<id>\checkpoint_*.json | ForEach-Object {
  "{0,-34} {1}" -f $_.Name, (Get-Content $_ -Raw | ConvertFrom-Json).status }

# Artifacts schema-clean
.\.venv\Scripts\python.exe scripts\validate_cafe_artifacts.py   # TOTAL ERRORS: 0

# Audio actually has the beat structure (per-window, not global)
ffmpeg -hide_banner -ss 9.9 -t 3.0 -i out\<video>.mp4 -af volumedetect -f null -
```

A global `mean_volume` tells you nothing. Measure per beat window.

## 5. Rules of engagement (measured, not vibes)

- **Launch the GPU batch FIRST, in background.** Renders are ~22 min each at
  quality tier; everything else (scripts, artifacts, composition) runs in
  parallel while ComfyUI works.
- **No downloads during a render.** ComfyUI streams weights disk→RAM→VRAM;
  a pip install or music download steals the disk and slows sampling.
- **`--tiled` always at 121 frames.** Peak VRAM 98.3% → 79.9%, zero time cost.
- **Fix seeds, log them.** Reproducibility is the difference between a
  production and a slot machine.
- **Config reloads live.** Editing `.opencode/commands/*.md` or
  `opencode.json` takes effect without restarting the TUI.

## 6. What broke last time (so you recognize it early)

1. Agent delivered one raw clip → the repo is a production system; invoke via
   `/reel`, never "generate me a video of X".
2. Paid TTS/music providers all dead (balance/keys) → preflight discovers this
   in 30 s; without preflight you find out after the renders.
3. Narration echoed title cards word-for-word → only visible in snapshots,
   never in the script JSON.
4. Artifact schema rejections (`additionalProperties: false`) → use
   `scripts/dump_schemas.py <artifact>` BEFORE writing, not after failing.
5. `npx --yes hyperframes check` fails unless the package is installed in the
   workspace (`npm install hyperframes@<ver> --no-save` inside the composition
   dir).
