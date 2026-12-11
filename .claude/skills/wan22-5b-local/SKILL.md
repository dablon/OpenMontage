---
name: wan22-5b-local
description: Use when generating video locally with Wan 2.2 TI2V-5B through ComfyUI-GGUF on a consumer GPU (8-12GB VRAM). Covers the wan22_5b_gguf_video tool and its scripts/wan22_render.py CLI, the geometry rules (multiples of 16, per-orientation pixel budget), the 9:16 vertical preset for TikTok and the 16:9 landscape preset for YouTube, quality tiers with measured runtimes, tiled VAE decode for VRAM headroom, and the operational preconditions that keep a 12GB card from OOMing mid-render.
---

# Wan 2.2 TI2V-5B — Local Video Generation

The `wan22_5b_gguf_video` tool generates video from a local ComfyUI server that
serves Wan 2.2 TI2V-5B as a GGUF `Q5_K_M` checkpoint. It is free, offline, and
the only Wan 2.2 path that fits a consumer card.

## When to use

Reach for this tool when the task is **generating new footage** — b-roll, hero
shots, establishing shots, backgrounds — and the machine has a ComfyUI server
running the TI2V-5B stack.

Do **not** use it for: cutting or reframing existing footage (use `video_trimmer`
/ `auto_reframe`), narration (use the TTS tools), or talking-head presenters
(use an avatar tool).

Prefer it over `wan_video` (diffusers) when the ComfyUI server is already up:
the GGUF path needs ~10GB less disk, loads the transformer completely instead
of streaming it, and was measured faster on the same hardware.

## How to call it

Run the CLI. It loads the tool from the registry, renders, and prints JSON:

```powershell
cd C:\repos\nico\OpenMontage
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "a rain-slicked neon street at night, slow dolly forward" `
  --orientation portrait --tier quality --out out\clip.mp4
```

`success: true` plus an `output` path means the file is on disk. `success: false`
plus `error` means it failed — read the error, do not retry blindly.

The tool can also be called directly through the registry, but the CLI is what
both Claude Code and OpenCode should drive.

| Flag | Meaning |
|---|---|
| `--orientation landscape\|portrait\|square` | 1280x704 / 720x1280 / 704x704 |
| `--tier preview\|draft\|quality` | 49f/10 steps, 49f/20 steps, 121f/20 steps |
| `--operation image_to_video --ref <png>` | animate a first frame |
| `--tiled` | tiled VAE decode, lower peak VRAM |
| `--seed` | same seed reproduces the same clip |
| `--info` | print the full tool contract (geometry, tiers, measured times) |

Explicit `--width/--height/--frames/--steps` override the tier and orientation.

## Geometry rules — these are hard constraints

The TI2V line compresses 16x spatially and patches 2x on top:

- **Both dimensions must be multiples of 16.** 32-aligned sizes are preferred
  because the checkpoint's native frame is 32-aligned. `1280x704` is valid;
  `1280x720` is over the pixel budget.
- **720 is not forbidden.** `720x1280` is the true 9:16 vertical frame and is
  exactly the framing TikTok / Reels / Shorts expect. It is the recommended
  vertical size.
- **Frame count must be 4n+1**: 49, 121, 241. 121 frames = 5.04s at 24fps.
- **The pixel budget is per orientation**: 1280x704 for landscape, 720x1280 for
  vertical. Anything larger will not fit in 12GB VRAM.

### Platform mapping

| Target | Resolution | Frames | Notes |
|---|---|---|---|
| TikTok / Reels / Shorts | **720x1280** | 121 | True 9:16. The vertical default. |
| YouTube landscape | **1280x704** | 121 | 16:9-ish, the native frame. |
| Square / feed | **704x704** | 121 | |
| Preview vertical | **720x1280** | 49 | 4.2 min, for checking framing. |
| Preview / iteration | **832x480** | 49 | 1.5 min, the fast iteration preset. |

Do not letterbox a landscape render into a vertical frame. Render vertical.

## Quality tiers

| Tier | Frames | Steps | Duration | Use for |
|---|---|---|---|---|
| `preview` | 49 | 10 | 2.04s | prompt exploration, framing checks |
| `draft` | 49 | 20 | 2.04s | near-final short inserts |
| `quality` | 121 | 20 | 5.04s | the delivery render |

## The iteration split — never burn 21 minutes on a draft

Measured on an RTX 3060 12GB (GA106, sm_86), ComfyUI 0.48.0, torch 2.14.1+cu130:

| Render | Wall clock | Peak VRAM |
|---|---|---|
| 832x480, 49 frames, 10 steps | **89.8 s** | 11453 MB |
| 704x1280, 49 frames, 10 steps | **230.5 s** | — |
| 720x1280, 49 frames, 10 steps | **250.8 s** | 12062 MB (98.1%) |
| 720x1280, 49 frames, 10 steps, tiled | 281.0 s | 11428 MB (93.0%) |
| 1280x704, 121 frames, 20 steps | **1286.8 s (21.4 min)** | 12077 MB (98.3%) |
| 1280x704, 121 frames, 20 steps, tiled | 1292.9 s (21.5 min) | 9816 MB (79.9%) |

Rendering is superlinear in cost — attention is quadratic in sequence length —
so cutting frames buys much more than cutting steps. At 720p the latent holds
109120 tokens against 20280 at 480p: 18x slower, not 5.6x.

**Workflow:** render every prompt variation at the preview tier until one reads
correctly, then re-render only the winner at the quality tier. A 5-prompt sweep
at 720x1280 costs ~21 min at preview and ~2 hours if all five go to quality.

When previewing, use `steps: 10`. The reference quality difference at 10 vs 20
steps is small relative to the 2x time cost, and it is invisible once the shot
is cut to 2-3 second inserts.

## Memory — where the peak actually comes from

Sampling at 49 frames holds ~8.8GB. The jump to 12GB happens when the latent is
decoded to pixels, so **the VAE decode is the VRAM hog, not the sampler**.

`--tiled` swaps `VAEDecode` for `VAEDecodeTiled` (spatial tiles plus temporal
chunks). Measured, cold cache, same graph otherwise:

| Render | Decode | Wall clock | Peak VRAM |
|---|---|---|---|
| 1280x704, 121f, 20 steps | plain | 1286.8 s | 12077 MB (98.3%) |
| 1280x704, 121f, 20 steps | **tiled** | **1292.9 s** | **9816 MB (79.9%)** |
| 720x1280, 49f, 10 steps | plain | 250.8 s | 12062 MB (98.1%) |
| 720x1280, 49f, 10 steps | tiled | 281.0 s | 11428 MB (93.0%) |

**Rule:** at 121 frames use `--tiled` always — it costs nothing in time and
returns 2.26GB of headroom (98.3% → 79.9% VRAM occupancy). At 49 frames the
plain decode is 12% faster and still fits, so use it while iterating.

The tiled decode of a 49-frame latent on its own holds only 4819 MB, which is
where the saving comes from: the plain decode is what pushes the card over.

## ComfyUI caches by node — do not trust a repeat render

ComfyUI reuses a node's output when its inputs do not change. Re-rendering the
same prompt, seed, size and steps **only re-runs the decode**: the job reports
~100 s instead of ~250 s because the sampler output came from cache.

Always take timings with a **cold cache** (change the seed or the prompt). It
is also useful for iteration: if only the decode or the mux changes, the
render is nearly instant.

## Operational preconditions

The vertical peak is **98% of a 12GB card**. That leaves no room for anything
else, so:

- **Close GPU-heavy desktop apps before rendering** — Chrome, Teams, WhatsApp,
  Spotify, NVIDIA Overlay. They hold ~3.7GB. ComfyUI will fight for VRAM and
  the failure lands in the VAE decode at the very end, after the expensive
  sampling has already run.
- **Release RAM before the session.** ComfyUI reserves ~19.6GB of pinned
  memory. On Windows, `wsl --shutdown` typically returns ~16GB.
- **Do not download models while a render is running.** ComfyUI streams weights
  between disk, RAM and VRAM during offload; a concurrent download competes for
  the disk and slows sampling (measured 15.4 s/it → 15.8 s/it with a 3.6GB
  download in flight).
- **Do not start ComfyUI with `--fast fp16_accumulation`.** It fails with
  `RuntimeError: cutlass_fp16_linear: K mismatch` — the cutlass fp16 kernel
  rejects the dequantized GGUF shapes. This is a crash, not a quality trade-off.
- **Triton is unavailable on Windows**, so comfy-kitchen's fused kernels do not
  load. The CUDA and eager backends are used. A Linux/WSL2 host does have Triton
  and will run the same workflow faster.

## Model stack

Three files, all served by ComfyUI:

| File | Destination | Size |
|---|---|---|
| `Wan2.2-TI2V-5B-Q5_K_M.gguf` | `models/diffusion_models/` | 3.81 GB |
| `umt5_xxl_int8_convrot.safetensors` | `models/text_encoders/` | 5.69 GB |
| `wan2.2_vae.safetensors` | `models/vae/` | 1.41 GB |

Requires the **ComfyUI-GGUF** custom node (`city96`) for `UnetLoaderGGUF`.

Install or verify the stack with:

```powershell
.\.venv\Scripts\python.exe scripts\setup_wan22_models.py --verify
```

Two quantization choices worth keeping:

- **Q5_K_M over Q4_K_M.** Q4 is not smaller in practice: the VRAM peak is
  dominated by activations, not weights, and the transformer loads complete
  either way. Q5_K_M measured faster (89.8s vs 92.0s) with 48MB *less* peak
  VRAM.
- **INT8 ConvRot over FP8 for the umT5 encoder.** INT8 tensor ops are native
  on Ampere; FP8 is emulated there. The INT8 encoder used ~400MB less VRAM at
  the same speed.

A GGUF Q4_K_M umT5 (`umt5-xxl-encoder-Q4_K_M.gguf`, 3.66 GB, needs
`CLIPLoaderGGUF`) is in the installer catalog as an optional, 2GB smaller
alternative for low-RAM hosts.

## There is no 4-step distill for the 5B

The LightX2V 4-step LoRAs ship for the **14B** models only. The TI2V-5B is a
dense single checkpoint with no published step-distilled variant. Do not plan
around a 4-step render — 20 steps is the floor for this model.

## Prompting

Wan responds to concrete, filmable description, not adjective stacks.

- **Say what the camera does**: "the camera slowly pans right", "static wide
  shot", "close-up on her hands".
- **Name the lens feel**: "shallow depth of field", "wide lens", "telephoto
  compression".
- **Give the light**: "dim fluorescent light", "hard afternoon sun through a
  window", "overcast".
- **Give the texture**: "grainy 1970s film stock", "clean digital", "35mm".
- **Avoid text in frame.** Signs and subtitles are what the negative prompt
  most often has to suppress.

Structure a prompt as: *subject and action → setting → camera and lens → light
→ texture/mood*. One paragraph, present tense.

## Handling failures

- **`missing_models` in the result** — the ComfyUI server is up but the stack
  is incomplete. Run `scripts/setup_wan22_models.py`, restart ComfyUI (it
  caches the model list), retry.
- **`cutlass_fp16_linear: K mismatch`** — ComfyUI was started with
  `--fast fp16_accumulation`. Restart without it.
- **OOM during the VAE decode** — GPU memory was taken by another app. Close
  them and re-run with `--tiled`. If it persists, drop to the preview tier.
- **Timeout** — the job is *not* cancelled server-side. The error carries the
  `prompt_id`; pass it back as `resume_prompt_id` to keep waiting instead of
  resubmitting and paying for the sampling twice.
- **Render far slower than measured** — something else is using the disk or the
  GPU. Check `nvidia-smi` and the ComfyUI log before assuming a regression.
