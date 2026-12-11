# Wan 2.2 TI2V-5B Local (ComfyUI-GGUF)

## When to Use

Use the `wan22_5b_gguf_video` tool for **generating new video footage** from a
text prompt or a first-frame image, when the machine has a local ComfyUI server
serving the Wan 2.2 TI2V-5B GGUF stack.

This is the local path for consumer GPUs (8-12GB VRAM). It is free and offline.
It is the **only** Wan 2.2 configuration that fits a 12GB card:

- `wan_video` (diffusers) loads the bf16 TI2V-5B checkpoint (~25GB on disk).
- `comfyui_video`'s bundled workflows are the **14B** FP8 experts + LightX2V
  LoRAs, which are a 16GB-class path.
- `wan22_5b_gguf_video` serves the same 5B checkpoint as GGUF `Q5_K_M` through
  ComfyUI, where the transformer loads complete instead of streaming.

Do not use it for cutting, reframing, narration, or avatar video.

## Tools That Use This Stack

| Tool | Capability |
|------|-----------|
| `wan22_5b_gguf_video` | T2V + I2V, 24fps, 720x1280 portrait (9:16) or 1280x704 landscape |

## How to Call It

Drive the CLI — it is the surface both Claude Code and OpenCode use:

```powershell
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "a rain-slicked neon street at night, slow dolly forward" `
  --orientation portrait --tier quality --out out\clip.mp4
```

`scripts/wan22_render.py --info` prints the full tool contract.

## Geometry Contract

The TI2V line's VAE compresses 16x spatially and the transformer patches 2x on
top, so:

- Both dimensions must be **multiples of 16**; 32-aligned sizes are preferred.
- **720 is valid as a width** — `720x1280` is the true 9:16 vertical frame.
  `1280x720` is not valid (it is over the landscape pixel budget).
- Frame count must be **4n+1** (49, 121, 241).
- The pixel budget is **per orientation**: 1280x704 landscape, 720x1280 vertical.
- Output is **24 fps**.

| Target | Resolution | Frames |
|---|---|---|
| TikTok / Reels / Shorts | `720x1280` | 121 |
| YouTube landscape | `1280x704` | 121 |
| Square / feed | `704x704` | 121 |
| Preview / iteration | `832x480` | 49 |
| Preview vertical | `720x1280` | 49 |

Render vertical for vertical platforms — do not letterbox a landscape render.

## Quality Tiers

| Tier | Frames | Steps | Duration |
|---|---|---|---|
| `preview` | 49 | 10 | 2.04s |
| `draft` | 49 | 20 | 2.04s |
| `quality` | 121 | 20 | 5.04s |

## Measured Performance (RTX 3060 12GB, ComfyUI 0.48.0, torch 2.14.1+cu130)

| Render | Wall clock | Peak VRAM |
|---|---|---|
| `832x480`, 49 frames, 10 steps | 89.8 s | 11453 MB |
| `704x1280`, 49 frames, 10 steps | 230.5 s | — |
| `720x1280`, 49 frames, 10 steps | 250.8 s | 12062 MB (98.1%) |
| `720x1280`, 49 frames, 10 steps, tiled | 281.0 s | 11428 MB (93.0%) |
| `1280x704`, 121 frames, 20 steps | 1286.8 s (21.4 min) | 12077 MB (98.3%) |
| `1280x704`, 121 frames, 20 steps, tiled | 1292.9 s (21.5 min) | 9816 MB (79.9%) |

Cost is superlinear — attention is quadratic in sequence length — so cutting
frames buys far more than cutting steps. Sweep prompt variations at the preview
tier, then re-render only the winner at the quality tier.

**The VAE decode is the VRAM hog, not the sampler.** Sampling at 49 frames holds
~8.8GB; the jump to 12GB happens during pixel decode. `tiled_decode`
(`VAEDecodeTiled`, spatial tiles plus temporal chunks) at 121 frames costs the
same wall clock as the plain decode (1292.9s vs 1286.8s) and drops the peak
from 12077MB to **9816MB** — 98.3% occupancy becomes 79.9%, returning 2.26GB
of headroom.

**At 121 frames always use `tiled_decode`.** At 49 frames the plain decode is
12% faster and still fits, so use it while iterating.

**ComfyUI caches by node.** Re-rendering the same prompt, seed, size and steps
re-runs only the decode (~100s instead of ~250s). Always take timings with a
cold cache (change the seed).

## Operational Preconditions

The vertical peak is 98% of a 12GB card:

- Close GPU-heavy desktop apps (Chrome, Teams, Spotify) before rendering. They
  hold ~3.7GB and the failure lands in the VAE decode, after the sampling cost
  is already paid.
- On Windows, release RAM before the session: ComfyUI reserves ~19.6GB of
  pinned memory and `wsl --shutdown` typically returns ~16GB.
- Never start ComfyUI with `--fast fp16_accumulation`: it crashes with
  `cutlass_fp16_linear: K mismatch`.
- Triton is unavailable on Windows, so comfy-kitchen fused kernels do not load.
- Do not download models while a render is running — the disk contention slows
  ComfyUI's weight offload (15.4 s/it → 15.8 s/it measured).

## Model Stack

| File | Destination | Size |
|---|---|---|
| `Wan2.2-TI2V-5B-Q5_K_M.gguf` | `models/diffusion_models/` | 3.81 GB |
| `umt5_xxl_int8_convrot.safetensors` | `models/text_encoders/` | 5.69 GB |
| `wan2.2_vae.safetensors` | `models/vae/` | 1.41 GB |

Requires the ComfyUI-GGUF custom node (`city96`) for `UnetLoaderGGUF`.

Install and verify with `scripts/setup_wan22_models.py` (sha256 checked).

- **Q5_K_M over Q4_K_M** — the VRAM peak is dominated by activations, not
  weights, so the smaller quant saves nothing; Q5 measured faster with less
  peak VRAM.
- **INT8 ConvRot over FP8 for the encoder** — INT8 tensor ops are native on
  Ampere while FP8 is emulated there; ~400MB less VRAM at the same speed.
- A GGUF Q4_K_M umT5 (3.66GB, needs `CLIPLoaderGGUF`) is catalogued as an
  optional 2GB-smaller alternative for low-RAM hosts.

## No 4-Step Distill

The LightX2V 4-step LoRAs ship for the 14B models only. TI2V-5B is dense with no
published step-distilled variant. **20 steps is the floor for this model.**

## Reference Configuration

Steps 20, CFG 5.0, sampler `uni_pc`, scheduler `simple`, `ModelSamplingSD3`
shift 8.0, 24 fps.

Full operating guide: `GUIA-AGENTES.md`.
