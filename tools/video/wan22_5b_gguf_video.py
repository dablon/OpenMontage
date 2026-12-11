"""Wan 2.2 TI2V-5B video generation through a local ComfyUI server.

Why this tool exists
--------------------
OpenMontage ships two Wan 2.2 paths:

* ``wan_video``  -- diffusers, loads ``Wan-AI/Wan2.2-TI2V-5B-Diffusers`` in bf16.
  Correct, but the resident weights are ~10GB before activations, and the
  whole stack lands around 25GB of checkpoint on disk.
* ``comfyui_video`` -- ComfyUI with the **14B** FP8 experts plus LightX2V
  4-step LoRAs. Those need 16GB+ VRAM.

This tool is the third path: the same 5B checkpoint served by ComfyUI through
ComfyUI-GGUF as ``Q5_K_M``. That is the configuration that actually fits a
12GB consumer card, and it was measured end to end on an RTX 3060 12GB:

* 1280x704, 121 frames, 20 steps -> 21.4 min wall clock, 12077MB peak VRAM
* 832x480,  49 frames,  10 steps -> 89.8s wall clock,  11453MB peak VRAM
* 704x1280, 49 frames,  10 steps -> 230.5s wall clock (vertical preview)
* The transformer loads complete ("full load: True") rather than streaming.

Geometry
--------
The TI2V line compresses 16x spatially and patches 2x on top, so **both
dimensions must be multiples of 16** (32-aligned sizes are preferred).
The checkpoint was trained at **1280x704** (landscape). For vertical
short-form two frames are useful:

* **704x1280** -- the model's own portrait frame (11:16), the cheapest 16-aligned
  portrait that keeps the trained aspect.
* **720x1280** -- exact **9:16**, what TikTok / Reels / Shorts frame for.
  Costs ~2% more pixels than 704x1280, so it is marginally slower.

Frame counts must be 4n+1 (49, 121, ...).

Memory
------
Peak VRAM at 121 frames is 98.3% of a 12GB card, so the tool can decode with
``VAEDecodeTiled`` instead of ``VAEDecode``. The tiled node takes a spatial
tile and, for video VAEs, a temporal chunk, which is what actually keeps the
121-frame decode inside the card.

The TI2V-5B model is dense and single-checkpoint, so there is no 4-step
LightX2V distill for it (those LoRAs ship for the 14B only). 20 steps at
cfg 5.0 is the ComfyUI reference configuration for this checkpoint.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    ToolResult,
    ToolStability,
    ToolStatus,
    ToolTier,
)
from tools._comfyui.client import ComfyUIClient, ComfyUIError
from tools._comfyui.metadata import (
    BUNDLED_MODEL_STACKS,
    COMFYUI_SETUP_OFFER,
    missing_models_payload,
    model_stack,
    workflow_hash,
)
from tools.video._shared import probe_output

_WORKFLOWS = Path(__file__).resolve().parent.parent / "_comfyui" / "workflows"

# Both bundled graphs end in the same SaveVideo node id.
OUTPUT_NODE = "16"

# Node ids in the bundled graphs that this tool rewrites.
_DECODE_NODE = "14"

# The 5B stack: one GGUF transformer, one INT8 umT5 encoder, one Wan2.2 VAE.
_REQUIRED_MODELS = [
    "Wan2.2-TI2V-5B-Q5_K_M.gguf",
    "umt5_xxl_int8_convrot.safetensors",
    "wan2.2_vae.safetensors",
]

# The TI2V VAE compresses 16x spatially, so dimensions must be multiples of 16.
# The model's *native* frame is 32-aligned (1280x704) because the transformer
# patches 2x on top of the 16x latent; 32-aligned sizes are preferred.
SPATIAL_ALIGNMENT = 16
PREFERRED_SPATIAL_ALIGNMENT = 32
TEMPORAL_ALIGNMENT = 4

# Native frames per orientation.
NATIVE_LANDSCAPE = (1280, 704)
# True 9:16 -- the framing TikTok / Reels / Shorts expect.
NATIVE_PORTRAIT = (720, 1280)
# The model's own portrait frame (11:16), the cheapest tall frame.
MODEL_PORTRAIT = (704, 1280)
NATIVE_SQUARE = (704, 704)

# Reference configuration for Wan2.2 TI2V-5B in ComfyUI.
DEFAULT_WIDTH = NATIVE_LANDSCAPE[0]
DEFAULT_HEIGHT = NATIVE_LANDSCAPE[1]
DEFAULT_FRAMES = 121
DEFAULT_STEPS = 20
DEFAULT_CFG = 5.0
DEFAULT_SAMPLER = "uni_pc"
DEFAULT_SCHEDULER = "simple"
DEFAULT_SHIFT = 8.0
FPS = 24

# Quality tiers. Frames and steps are the two knobs that actually move cost:
# sampling time grows superlinearly with the frame count because attention
# cost is quadratic in the latent sequence length.
QUALITY_TIERS: dict[str, dict[str, Any]] = {
    "preview": {
        "num_frames": 49,
        "steps": 10,
        "landscape": (832, 480),
        "portrait": MODEL_PORTRAIT,
        "square": (480, 480),
        "note": "2.04s at 24fps. The iteration preset.",
    },
    "draft": {
        "num_frames": 49,
        "steps": 20,
        "landscape": NATIVE_LANDSCAPE,
        "portrait": NATIVE_PORTRAIT,
        "square": NATIVE_SQUARE,
        "note": "2.04s at 24fps at the reference step count.",
    },
    "quality": {
        "num_frames": 121,
        "steps": 20,
        "landscape": NATIVE_LANDSCAPE,
        "portrait": NATIVE_PORTRAIT,
        "square": NATIVE_SQUARE,
        "note": "5.04s at 24fps. The delivery preset.",
    },
}

ORIENTATIONS = ("landscape", "portrait", "square")


def _validate_geometry(width: int, height: int, num_frames: int) -> str | None:
    """Return a human-readable problem description, or None when valid."""
    if width % SPATIAL_ALIGNMENT or height % SPATIAL_ALIGNMENT:
        return (
            f"width/height must be multiples of {SPATIAL_ALIGNMENT} for the Wan 2.2 "
            f"TI2V-5B VAE (16x spatial compression). Got {width}x{height}. "
            f"Use {NATIVE_LANDSCAPE[0]}x{NATIVE_LANDSCAPE[1]} (landscape), "
            f"{NATIVE_PORTRAIT[0]}x{NATIVE_PORTRAIT[1]} (9:16 vertical) or "
            f"{MODEL_PORTRAIT[0]}x{MODEL_PORTRAIT[1]} (native portrait)."
        )
    if num_frames % TEMPORAL_ALIGNMENT != 1:
        return (
            f"num_frames must be 4n+1 for Wan 2.2 TI2V-5B. Got {num_frames}. "
            f"Use 49 (~2s), 121 (~5s), or 241 (~10s)."
        )
    # The pixel budget is per orientation: the checkpoint is trained at the
    # landscape area, and the vertical frames are measured equivalents.
    if width >= height:
        max_area = NATIVE_LANDSCAPE[0] * NATIVE_LANDSCAPE[1]
        reference = f"{NATIVE_LANDSCAPE[0]}x{NATIVE_LANDSCAPE[1]}"
    else:
        max_area = NATIVE_PORTRAIT[0] * NATIVE_PORTRAIT[1]
        reference = f"{NATIVE_PORTRAIT[0]}x{NATIVE_PORTRAIT[1]} (9:16)"
    if width * height > max_area:
        return (
            f"pixel budget exceeded: {width}x{height} is above the {reference} "
            f"native frame for this orientation. The TI2V-5B checkpoint was "
            f"trained at that area and larger frames will not fit in 12GB VRAM."
        )
    return None


class Wan225BGgufVideo(BaseTool):
    name = "wan22_5b_gguf_video"
    version = "0.2.0"
    tier = ToolTier.CORE
    capability = "video_generation"
    provider = "wan"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.SEEDED
    dependencies = []
    setup_offer = COMFYUI_SETUP_OFFER
    install_instructions = (
        "Start a ComfyUI server with the ComfyUI-GGUF custom node and the Wan 2.2 "
        "TI2V-5B model stack, then set COMFYUI_VIDEO_SERVER_URL "
        "(default http://localhost:8188).\n"
        "Required files (see data.missing_models for download URLs):\n"
        "  models/diffusion_models/Wan2.2-TI2V-5B-Q5_K_M.gguf\n"
        "  models/text_encoders/umt5_xxl_int8_convrot.safetensors\n"
        "  models/vae/wan2.2_vae.safetensors\n"
        "See https://github.com/city96/ComfyUI-GGUF for the loader node."
    )
    agent_skills = ["comfyui", "wan22-5b-local", "video-gen-prompting"]

    capabilities = ["text_to_video", "image_to_video"]
    supports = {
        "seed": True,
        "reference_image": True,
        "offline": True,
        "portrait": True,
        "custom_workflow": True,
        "quality_tiers": True,
        "tiled_decode": True,
    }
    best_for = [
        "free local video generation on 8-12GB consumer GPUs",
        "vertical short-form video (TikTok / Reels / Shorts) at 720x1280 (9:16)",
        "720p 24fps output with a single dense checkpoint (no expert swapping)",
        "replacing paid per-clip video APIs with a local GPU",
    ]
    not_good_for = [
        "setups without a running ComfyUI server",
        "CPU-only machines",
        "the 14B A14B models (higher ceiling, but 16GB+ VRAM)",
    ]
    fallback = "wan_video"
    fallback_tools = ["wan_video", "comfyui_video", "ltx_video_local"]

    resource_profile = ResourceProfile(
        cpu_cores=4,
        ram_mb=24000,
        vram_mb=12000,
        disk_mb=11000,
        network_required=False,
    )

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {
                "type": "string",
                "description": "Text prompt describing the shot.",
            },
            "operation": {
                "type": "string",
                "enum": ["text_to_video", "image_to_video"],
                "default": "text_to_video",
            },
            "orientation": {
                "type": "string",
                "enum": list(ORIENTATIONS),
                "description": (
                    "Frame shape. landscape=1280x704, portrait=720x1280 (true 9:16 "
                    "for TikTok/Reels/Shorts), square=704x704. Overridden when "
                    "width and height are given explicitly."
                ),
            },
            "quality_tier": {
                "type": "string",
                "enum": list(QUALITY_TIERS),
                "description": (
                    "Cost preset. preview=49f/10 steps (fast iteration), "
                    "draft=49f/20 steps, quality=121f/20 steps. Overridden when "
                    "num_frames or steps are given explicitly."
                ),
            },
            "width": {
                "type": "integer",
                "description": (
                    "Frame width, multiple of 16. 1280 for 16:9 landscape, "
                    "720 for 9:16 vertical short-form."
                ),
            },
            "height": {
                "type": "integer",
                "description": "Frame height, multiple of 16. 704 or 1280.",
            },
            "num_frames": {
                "type": "integer",
                "description": "Frames, must be 4n+1. 121 = 5.04s at 24fps.",
            },
            "steps": {
                "type": "integer",
                "description": "Denoising steps. 20 is the reference setting.",
            },
            "cfg": {"type": "number", "default": DEFAULT_CFG},
            "sampler_name": {"type": "string", "default": DEFAULT_SAMPLER},
            "scheduler": {"type": "string", "default": DEFAULT_SCHEDULER},
            "shift": {"type": "number", "default": DEFAULT_SHIFT},
            "seed": {"type": "integer", "description": "Random if omitted"},
            "reference_image_path": {
                "type": "string",
                "description": "Local path to the first-frame image (image_to_video).",
            },
            "reference_image_url": {
                "type": "string",
                "description": "URL of the first-frame image (image_to_video).",
            },
            "tiled_decode": {
                "type": "boolean",
                "description": (
                    "Decode with VAEDecodeTiled instead of VAEDecode. Trades a "
                    "little sharpness for a much lower peak VRAM; recommended "
                    "for 121-frame renders on a 12GB card."
                ),
            },
            "output_path": {"type": "string", "description": "Where to save the mp4"},
            "timeout_seconds": {
                "type": "integer",
                "description": (
                    "How long to wait for the ComfyUI job. Default 3600s covers a "
                    "720p/121-frame clip on a 12GB GPU (~21 min measured)."
                ),
            },
        },
    }

    def __init__(self) -> None:
        self._client = ComfyUIClient(capability="video")

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def get_status(self) -> ToolStatus:
        if not self._client.is_available():
            return ToolStatus.UNAVAILABLE
        if not self._client.has_node("UnetLoaderGGUF"):
            return ToolStatus.UNAVAILABLE
        return ToolStatus.AVAILABLE

    def get_info(self) -> dict[str, Any]:
        info = super().get_info()
        info["bundled_model_stack"] = BUNDLED_MODEL_STACKS["wan22-ti2v-5b-gguf"]
        info["geometry_rules"] = {
            "spatial_alignment": SPATIAL_ALIGNMENT,
            "preferred_spatial_alignment": PREFERRED_SPATIAL_ALIGNMENT,
            "temporal_alignment": TEMPORAL_ALIGNMENT,
            "landscape": f"{NATIVE_LANDSCAPE[0]}x{NATIVE_LANDSCAPE[1]}",
            "portrait_9_16": f"{NATIVE_PORTRAIT[0]}x{NATIVE_PORTRAIT[1]}",
            "portrait_native": f"{MODEL_PORTRAIT[0]}x{MODEL_PORTRAIT[1]}",
            "square": f"{NATIVE_SQUARE[0]}x{NATIVE_SQUARE[1]}",
            "fps": FPS,
            "note": (
                "Dimensions must be multiples of 16 (16x VAE compression); 32-aligned "
                "sizes are preferred and the checkpoint's native frame is 1280x704. "
                "The pixel budget is per orientation: 1280x704 landscape, "
                "720x1280 vertical (true 9:16 for TikTok/Reels/Shorts), "
                "704x1280 native portrait. Frame counts must be 4n+1."
            ),
        }
        info["quality_tiers"] = {
            name: {
                "num_frames": spec["num_frames"],
                "steps": spec["steps"],
                "frames_by_orientation": {
                    "landscape": f"{spec['landscape'][0]}x{spec['landscape'][1]}",
                    "portrait": f"{spec['portrait'][0]}x{spec['portrait'][1]}",
                    "square": f"{spec['square'][0]}x{spec['square'][1]}",
                },
                "duration_seconds": round(spec["num_frames"] / FPS, 2),
                "note": spec["note"],
            }
            for name, spec in QUALITY_TIERS.items()
        }
        info["measured_reference"] = {
            "gpu": "NVIDIA GeForce RTX 3060 12GB (GA106, sm_86)",
            "landscape_1280x704_121f_20steps": {
                "wall_s": 1286.8,
                "peak_vram_mb": 12077,
                "note": "21.4 min; 98.3% of the card's VRAM",
            },
            "preview_832x480_49f_10steps": {
                "wall_s": 89.8,
                "peak_vram_mb": 11453,
                "note": "1.5 min; the iteration preset",
            },
            "portrait_704x1280_49f_10steps": {
                "wall_s": 230.5,
                "note": "3.8 min; vertical preview, validated end to end",
            },
        }
        info["operational_notes"] = [
            "Close GPU-heavy desktop apps (Chrome, Teams, Spotify) before rendering: "
            "the 720p peak is 98.3% of a 12GB card.",
            "Use tiled_decode for 121-frame renders: the full VAE decode is the "
            "single biggest VRAM spike in the graph.",
            "On Windows, Triton is unavailable so comfy-kitchen fused kernels do not load; "
            "the CUDA and eager backends are used instead.",
            "Do not start ComfyUI with --fast fp16_accumulation: the cutlass fp16 kernel "
            "rejects the dequantized GGUF shapes with 'cutlass_fp16_linear: K mismatch'.",
        ]
        return info

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def _resolve_geometry(self, inputs: dict[str, Any]) -> tuple[int, int, int, int, str]:
        """Work out width, height, num_frames and steps from the inputs.

        Explicit width/height/num_frames/steps always win; the orientation and
        quality tier only fill in what the caller left out.
        """
        tier_name = str(inputs.get("quality_tier") or "quality")
        if tier_name not in QUALITY_TIERS:
            tier_name = "quality"
        tier = QUALITY_TIERS[tier_name]

        orientation = str(inputs.get("orientation") or "landscape")
        if orientation not in ORIENTATIONS:
            orientation = "landscape"

        width = inputs.get("width")
        height = inputs.get("height")
        if width is None or height is None:
            base = tier[orientation]
            width = base[0] if width is None else width
            height = base[1] if height is None else height

        num_frames = inputs.get("num_frames")
        if num_frames is None:
            num_frames = tier["num_frames"]

        steps = inputs.get("steps")
        if steps is None:
            steps = tier["steps"]

        return int(width), int(height), int(num_frames), int(steps), tier_name

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        operation = inputs.get("operation", "text_to_video")
        if operation not in {"text_to_video", "image_to_video"}:
            return ToolResult(
                success=False,
                error=f"Unsupported operation: {operation}",
            )

        width, height, num_frames, steps, tier_name = self._resolve_geometry(inputs)

        problem = _validate_geometry(width, height, num_frames)
        if problem:
            return ToolResult(success=False, error=problem)

        if not self._client.is_available():
            return ToolResult(
                success=False,
                error=self._client.unavailable_reason(),
            )

        _, missing = self._client.check_models(_REQUIRED_MODELS)
        if missing:
            return ToolResult(
                success=False,
                data=missing_models_payload(
                    missing,
                    workflow_key="wan22-ti2v-5b-gguf",
                    workflow_name="wan22-ti2v-5b-gguf-t2v.json",
                    operation=operation,
                ),
                error=(
                    "ComfyUI server is running but missing models for the Wan 2.2 "
                    f"TI2V-5B stack: {', '.join(missing)}.\n"
                    "See data.missing_models for destination hints and download URLs."
                ),
            )

        start = time.time()
        seed = inputs.get("seed") or ComfyUIClient.random_seed()
        output_path = Path(
            inputs.get("output_path", f"wan22_5b_{operation}_{seed}.mp4")
        )

        try:
            workflow = self._build_workflow(
                inputs, seed, output_path, operation, width, height, num_frames, steps
            )
            paths = self._client.generate(
                workflow,
                output_node=OUTPUT_NODE,
                dest=output_path,
                timeout=inputs.get("timeout_seconds", 3600),
                interval=10,
                resume_prompt_id=inputs.get("resume_prompt_id"),
            )
        except ComfyUIError as exc:
            data = {"prompt_id": exc.prompt_id} if exc.prompt_id else {}
            return ToolResult(success=False, error=str(exc), data=data)
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Wan 2.2 TI2V-5B generation failed: {exc}",
            )

        wall = round(time.time() - start, 3)
        comfy_timing = dict(getattr(self._client, "last_timing", None) or {})

        result_data: dict[str, Any] = {
            "provider": "wan",
            "model": "Wan 2.2 TI2V-5B (GGUF Q5_K_M)",
            "model_variant": "wan2.2-ti2v-5b-gguf",
            "prompt": inputs["prompt"],
            "operation": operation,
            "output": str(paths[0]),
            "format": "mp4",
            "width": width,
            "height": height,
            "num_frames": num_frames,
            "steps": steps,
            "quality_tier": tier_name,
            "tiled_decode": bool(inputs.get("tiled_decode", False)),
            "fps": FPS,
            "duration_seconds": round(num_frames / FPS, 2),
            "hosted": False,
            "network_required": False,
            "workflow_provenance": {
                "source": "bundled",
                "workflow": (
                    "wan22-ti2v-5b-gguf-i2v.json"
                    if operation == "image_to_video"
                    else "wan22-ti2v-5b-gguf-t2v.json"
                ),
                "workflow_hash_sha256": workflow_hash(workflow),
                "model_stack": model_stack("wan22-ti2v-5b-gguf", inputs),
                "output_node": OUTPUT_NODE,
            },
            "timing": {**comfy_timing, "wall_s": wall},
        }
        result_data.update(probe_output(paths[0]))

        return ToolResult(
            success=True,
            data=result_data,
            artifacts=[str(p) for p in paths],
            cost_usd=0.0,
            duration_seconds=wall,
            seed=seed,
            model="Wan 2.2 TI2V-5B (GGUF Q5_K_M)",
        )

    # ------------------------------------------------------------------
    # Workflow builder
    # ------------------------------------------------------------------

    def _build_workflow(
        self,
        inputs: dict[str, Any],
        seed: int,
        output_path: Path,
        operation: str,
        width: int,
        height: int,
        num_frames: int,
        steps: int,
    ) -> dict:
        cfg = float(inputs.get("cfg", DEFAULT_CFG))
        sampler = str(inputs.get("sampler_name", DEFAULT_SAMPLER))
        scheduler = str(inputs.get("scheduler", DEFAULT_SCHEDULER))
        shift = float(inputs.get("shift", DEFAULT_SHIFT))

        patches: dict[str, dict[str, Any]] = {
            "2": {"text": inputs["prompt"]},
            "9": {"shift": shift},
            "11": {
                "width": width,
                "height": height,
                "length": num_frames,
                "batch_size": 1,
            },
            "13": {
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
            },
            "16": {"filename_prefix": output_path.stem},
        }

        if operation == "image_to_video":
            workflow_name = "wan22-ti2v-5b-gguf-i2v.json"
            server_name = self._stage_reference_image(inputs, output_path)
            patches["12"] = {"image": server_name}
        else:
            workflow_name = "wan22-ti2v-5b-gguf-t2v.json"

        workflow = ComfyUIClient.load_workflow(_WORKFLOWS / workflow_name)
        workflow = ComfyUIClient.patch_workflow(workflow, patches)

        if inputs.get("tiled_decode"):
            self._switch_to_tiled_decode(workflow, inputs)

        return workflow

    def _switch_to_tiled_decode(self, workflow: dict, inputs: dict[str, Any]) -> None:
        """Replace the plain VAE decode with the tiled one.

        The tiled node keeps the same output index, so the CreateVideo node
        downstream does not need to change.
        """
        node = workflow.get(_DECODE_NODE)
        if not node:
            return
        node["class_type"] = "VAEDecodeTiled"
        node["inputs"] = {
            "samples": ["13", 0],
            "vae": ["4", 0],
            "tile_size": int(inputs.get("tile_size", 256)),
            "overlap": int(inputs.get("overlap", 64)),
            "temporal_size": int(inputs.get("temporal_size", 16)),
            "temporal_overlap": int(inputs.get("temporal_overlap", 4)),
        }

    def _stage_reference_image(self, inputs: dict[str, Any], output_path: Path) -> str:
        """Upload the reference image to ComfyUI and return its server-side name."""
        ref_path = inputs.get("reference_image_path")
        ref_url = inputs.get("reference_image_url")

        if ref_path:
            source = Path(ref_path)
            if not source.exists():
                raise ComfyUIError(f"Reference image not found: {source}")
        elif ref_url:
            import requests

            response = requests.get(ref_url, timeout=60)
            response.raise_for_status()
            tmp = Path(output_path.parent) / f"{output_path.stem}_ref.png"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(response.content)
            source = tmp
        else:
            raise ComfyUIError(
                "image_to_video requires reference_image_path or reference_image_url"
            )

        upload_name = f"om_{output_path.stem}.png"
        return self._client.upload_image(source, upload_name)
