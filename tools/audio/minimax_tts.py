"""MiniMax Text-to-Audio provider tool (official first-party T2A v2 API).

Wraps ``POST /v1/t2a_v2`` (synchronous text-to-audio) and
``POST /v1/get_voice`` (voice discovery). Supports the global and mainland
China hosts through ``MINIMAX_REGION``, mirroring ``minimax_video``.

API reference: https://platform.minimax.io/docs/api-reference/speech-t2a-http
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)

REGION_BASE_URLS = {
    "global": "https://api.minimax.io",
    "global_en": "https://api.minimax.io",
    "cn": "https://api.minimaxi.com",
    "cn_zh": "https://api.minimaxi.com",
}
DEFAULT_REGION = "global"

T2A_MODELS = [
    "speech-2.8-hd",
    "speech-2.8-turbo",
    "speech-2.6-hd",
    "speech-2.6-turbo",
    "speech-02-hd",
    "speech-02-turbo",
    "speech-01-hd",
    "speech-01-turbo",
]
DEFAULT_MODEL = "speech-2.8-hd"

EMOTIONS = [
    "happy",
    "sad",
    "angry",
    "fearful",
    "disgusted",
    "surprised",
    "calm",
    "fluent",
    "whisper",
]

AUDIO_FORMATS = ["mp3", "pcm", "flac", "wav", "pcmu_raw", "pcmu_wav", "opus"]

SAMPLE_RATES = [8000, 16000, 22050, 24000, 32000, 44100]
BITRATES = [32000, 64000, 128000, 256000]

# Official list price (https://platform.minimax.io/docs/pricing/overview):
# $100 per 1M characters for the HD tier, $60 per 1M for the Turbo tier.
COST_PER_CHAR_USD = {
    "speech-2.8-hd": 0.0001,
    "speech-2.8-turbo": 0.00006,
    "speech-2.6-hd": 0.0001,
    "speech-2.6-turbo": 0.00006,
    "speech-02-hd": 0.0001,
    "speech-02-turbo": 0.00006,
    "speech-01-hd": 0.0001,
    "speech-01-turbo": 0.00006,
}


class MiniMaxTTS(BaseTool):
    name = "minimax_tts"
    version = "0.1.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "minimax"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    dependencies = ["env:MINIMAX_API_KEY"]
    install_instructions = (
        "Set MINIMAX_API_KEY to your MiniMax API key.\n"
        "  Get one at https://platform.minimax.io/user-center/basic-information/interface-key\n"
        "  (global) or https://platform.minimaxi.com/ (mainland China).\n"
        "  Optionally set MINIMAX_REGION=cn to route to the mainland China host,\n"
        "  MINIMAX_BASE_URL to override the endpoint entirely, or\n"
        "  MINIMAX_TTS_VOICE to set a default voice_id."
    )
    fallback = "piper_tts"
    fallback_tools = ["piper_tts", "google_tts", "elevenlabs_tts", "openai_tts"]
    agent_skills = ["minimax-tts", "text-to-speech"]

    capabilities = [
        "text_to_speech",
        "voice_selection",
        "multilingual",
        "emotion_control",
        "timestamp_alignment",
        "voice_discovery",
    ]
    supports = {
        "voice_cloning": True,
        "multilingual": True,
        "offline": False,
        "native_audio": True,
        "timestamps": True,
        "emotion_control": True,
        "pause_markers": True,
        "pronunciation_dict": True,
        "long_text_async": False,
    }
    best_for = [
        "cinematic multilingual narration with emotion and pause control",
        "Spanish voice-over that needs sentence or word-level subtitle timing",
        "voice discovery and quick-clone voices from the same account",
    ]
    not_good_for = [
        "offline production",
        "text over 10000 characters in a single request",
    ]

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "operation": {
                "type": "string",
                "enum": ["generate", "list_voices"],
                "default": "generate",
            },
            "text": {
                "type": "string",
                "description": (
                    "Text to synthesize. Use <#x#> markers for explicit pauses "
                    "(x = seconds) and (sighs)/(breath) interjections on the "
                    "speech-2.8 models."
                ),
                "maxLength": 10000,
            },
            "voice_id": {
                "type": "string",
                "description": (
                    "System voice id (e.g. Spanish_Deep-tonedMan), cloned voice id, "
                    "or generated voice id. Defaults to MINIMAX_TTS_VOICE."
                ),
            },
            "model": {
                "type": "string",
                "enum": T2A_MODELS,
                "default": DEFAULT_MODEL,
            },
            "speed": {
                "type": "number",
                "minimum": 0.5,
                "maximum": 2,
                "default": 1.0,
                "description": "Speech speed. Higher is faster.",
            },
            "vol": {
                "type": "number",
                "exclusiveMinimum": 0,
                "maximum": 10,
                "default": 1.0,
                "description": "Speech volume. 1.0 is the provider default.",
            },
            "pitch": {
                "type": "integer",
                "minimum": -12,
                "maximum": 12,
                "default": 0,
                "description": "Semitone pitch adjustment. 0 keeps the original pitch.",
            },
            "emotion": {
                "type": "string",
                "enum": EMOTIONS,
                "description": (
                    "Explicit emotion. Omit to let the model pick the most natural "
                    "fit for the text. 'fluent' and 'whisper' need speech-2.6-*."
                ),
            },
            "language_boost": {
                "type": "string",
                "description": (
                    "Language hint, e.g. 'Spanish', 'English', 'auto'. Leave unset "
                    "for automatic detection."
                ),
            },
            "text_normalization_mode": {
                "type": "string",
                "enum": ["basic", "quality"],
                "description": (
                    "'quality' uses hybrid LLM+rule normalization (non-streaming "
                    "speech-2.6/2.8 only)."
                ),
            },
            "format": {
                "type": "string",
                "enum": AUDIO_FORMATS,
                "default": "mp3",
            },
            "sample_rate": {
                "type": "integer",
                "enum": SAMPLE_RATES,
                "default": 32000,
            },
            "bitrate": {
                "type": "integer",
                "enum": BITRATES,
                "default": 128000,
                "description": "Only applies to mp3 output.",
            },
            "channel": {
                "type": "integer",
                "enum": [1, 2],
                "default": 1,
            },
            "output_format": {
                "type": "string",
                "enum": ["hex", "url"],
                "default": "hex",
                "description": (
                    "'hex' returns the audio inline; 'url' returns a 24h download link."
                ),
            },
            "subtitle_enable": {
                "type": "boolean",
                "default": False,
                "description": "Ask the provider to return aligned subtitle timing.",
            },
            "subtitle_type": {
                "type": "string",
                "enum": ["sentence", "word", "word_streaming"],
                "default": "sentence",
            },
            "pronunciation_dict": {
                "type": "object",
                "description": (
                    "Pronunciation overrides, e.g. "
                    '{"tone": ["resume/(rɪˈzjuːm)"]}.'
                ),
            },
            "voice_modify": {
                "type": "object",
                "description": (
                    "Post-processing on the generated voice: pitch, intensity, "
                    "timbre, sound_effects."
                ),
            },
            "timbre_weights": {
                "type": "array",
                "items": {"type": "object"},
                "description": "Mix up to 4 voices by weight.",
            },
            "voice_type": {
                "type": "string",
                "enum": ["system", "voice_cloning", "voice_generation", "all"],
                "default": "system",
                "description": "list_voices operation: which voice groups to list.",
            },
            "output_path": {"type": "string"},
            "metadata_path": {"type": "string"},
            "timeout_seconds": {
                "type": "integer",
                "default": 180,
                "minimum": 10,
            },
        },
    }

    output_schema = {
        "type": "object",
        "properties": {
            "output": {"type": "string"},
            "metadata_path": {"type": "string"},
            "audio_duration_seconds": {"type": ["number", "null"]},
            "usage_characters": {"type": ["integer", "null"]},
            "voices": {"type": "array"},
        },
    }

    artifact_schema = {
        "type": "array",
        "items": {"type": "string"},
    }

    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=50, network_required=True
    )
    retry_policy = RetryPolicy(
        max_retries=2,
        backoff_seconds=2.0,
        retryable_errors=["rate_limit", "timeout"],
    )
    idempotency_key_fields = ["text", "voice_id", "model", "speed", "pitch", "emotion"]
    side_effects = [
        "writes audio file to output_path",
        "writes provider response metadata next to output_path",
        "calls the MiniMax T2A API",
    ]
    user_visible_verification = [
        "Listen to the generated narration for accent, pacing, and intelligibility",
    ]
    quality_score = 0.9
    latency_p50_seconds = 6.0

    # -- helpers ---------------------------------------------------------

    def _get_api_key(self) -> str | None:
        key = os.environ.get("MINIMAX_API_KEY", "").strip()
        return key or None

    def _base_url(self) -> str:
        override = os.environ.get("MINIMAX_BASE_URL")
        if override:
            return override.rstrip("/")
        region = os.environ.get("MINIMAX_REGION", DEFAULT_REGION).strip().lower()
        return REGION_BASE_URLS.get(region, REGION_BASE_URLS[DEFAULT_REGION])

    def _headers(self, api_key: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _redact(text: str, api_key: str) -> str:
        return text.replace(api_key, "***") if api_key else text

    @staticmethod
    def _base_resp_error(payload: dict[str, Any]) -> str | None:
        base_resp = payload.get("base_resp") or {}
        status_code = base_resp.get("status_code")
        if status_code in (None, 0):
            return None
        status_msg = base_resp.get("status_msg", "")
        return f"MiniMax API error {status_code}: {status_msg}".strip()

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        model = inputs.get("model", DEFAULT_MODEL)
        rate = COST_PER_CHAR_USD.get(model, 0.0001)
        return round(len(inputs.get("text", "")) * rate, 6)

    # -- entry point -----------------------------------------------------

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        api_key = self._get_api_key()
        if not api_key:
            return ToolResult(
                success=False,
                error="MINIMAX_API_KEY not set. " + self.install_instructions,
            )

        operation = inputs.get("operation", "generate")
        if operation == "list_voices":
            return self._list_voices(inputs, api_key=api_key)
        if operation != "generate":
            return ToolResult(
                success=False,
                error=f"Unsupported MiniMax TTS operation '{operation}'.",
            )

        start = time.time()
        try:
            result = self._generate(inputs, api_key=api_key)
        except Exception as exc:  # noqa: BLE001 - surface a redacted error
            return ToolResult(
                success=False,
                error=f"MiniMax TTS failed: {self._redact(str(exc), api_key)}",
            )

        result.duration_seconds = round(time.time() - start, 2)
        if not result.cost_usd:
            result.cost_usd = self.estimate_cost(inputs)
        return result

    # -- operations ------------------------------------------------------

    def _list_voices(self, inputs: dict[str, Any], *, api_key: str) -> ToolResult:
        import requests

        base_url = self._base_url()
        voice_type = inputs.get("voice_type", "system")
        try:
            response = requests.post(
                f"{base_url}/v1/get_voice",
                headers=self._headers(api_key),
                json={"voice_type": voice_type},
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:  # noqa: BLE001
            return ToolResult(
                success=False,
                error=f"MiniMax get_voice failed: {self._redact(str(exc), api_key)}",
            )

        error = self._base_resp_error(payload)
        if error:
            return ToolResult(success=False, error=error)

        voices: list[dict[str, Any]] = []
        for group in ("system_voice", "voice_cloning", "voice_generation"):
            for voice in payload.get(group) or []:
                voices.append(
                    {
                        "voice_id": voice.get("voice_id"),
                        "voice_name": voice.get("voice_name"),
                        "description": voice.get("description"),
                        "group": group,
                    }
                )

        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "operation": "list_voices",
                "voice_type": voice_type,
                "region": base_url,
                "voices": voices,
                "voice_count": len(voices),
            },
        )

    def _generate(self, inputs: dict[str, Any], *, api_key: str) -> ToolResult:
        import requests

        text = inputs.get("text", "")
        if not text.strip():
            return ToolResult(success=False, error="MiniMax TTS requires 'text'.")
        if len(text) > 10000:
            return ToolResult(
                success=False,
                error="MiniMax TTS text must not exceed 10000 characters.",
            )

        voice_id = (
            inputs.get("voice_id")
            or os.environ.get("MINIMAX_TTS_VOICE", "").strip()
            or None
        )
        if not voice_id:
            return ToolResult(
                success=False,
                error=(
                    "No voice_id provided. Pass voice_id, set MINIMAX_TTS_VOICE, "
                    "or run operation='list_voices' to discover available voices."
                ),
            )

        model = inputs.get("model", DEFAULT_MODEL)
        if model not in T2A_MODELS:
            return ToolResult(
                success=False, error=f"Unsupported MiniMax TTS model '{model}'."
            )

        base_url = self._base_url()
        payload = self._build_payload(inputs, text=text, voice_id=voice_id, model=model)
        timeout = int(inputs.get("timeout_seconds", 180))

        try:
            response = requests.post(
                f"{base_url}/v1/t2a_v2",
                headers=self._headers(api_key),
                json=payload,
                timeout=timeout,
            )
            response.raise_for_status()
            body = response.json()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"HTTP request to {base_url}/v1/t2a_v2 failed: {exc}"
            ) from exc

        error = self._base_resp_error(body)
        if error:
            raise RuntimeError(error)

        data = body.get("data") or {}
        audio_field = data.get("audio")
        if not audio_field:
            raise RuntimeError("MiniMax T2A returned no audio payload.")

        fmt = inputs.get("format", "mp3")
        output_path = Path(
            inputs.get("output_path", f"minimax_tts_output.{self._extension_for_format(fmt)}")
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if str(audio_field).startswith("http"):
            download = requests.get(str(audio_field), timeout=timeout)
            download.raise_for_status()
            output_path.write_bytes(download.content)
        else:
            try:
                output_path.write_bytes(bytes.fromhex(str(audio_field)))
            except ValueError as exc:
                raise RuntimeError(
                    "MiniMax T2A audio payload was neither a URL nor valid hex."
                ) from exc

        subtitle_path: str | None = None
        subtitle_file = data.get("subtitle_file")
        if subtitle_file:
            try:
                sub_resp = requests.get(str(subtitle_file), timeout=60)
                sub_resp.raise_for_status()
                sub_path = output_path.with_suffix(
                    output_path.suffix + ".subtitles.json"
                )
                sub_path.write_text(
                    sub_resp.text, encoding="utf-8"
                )
                subtitle_path = str(sub_path)
            except Exception:  # noqa: BLE001 - subtitles are optional metadata
                subtitle_path = None

        metadata_path = Path(
            inputs.get("metadata_path")
            or output_path.with_suffix(output_path.suffix + ".json")
        )
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        metadata_path.write_text(
            json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

        extra = body.get("extra_info") or {}
        usage_characters = extra.get("usage_characters")
        audio_duration = extra.get("audio_length")
        if isinstance(audio_duration, (int, float)):
            audio_duration = round(audio_duration / 1000.0, 3)

        cost = None
        if isinstance(usage_characters, (int, float)):
            cost = round(
                usage_characters * COST_PER_CHAR_USD.get(model, 0.0001), 6
            )

        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "model": model,
                "voice_id": voice_id,
                "format": fmt,
                "region": base_url,
                "output": str(output_path),
                "metadata_path": str(metadata_path),
                "subtitle_path": subtitle_path,
                "audio_duration_seconds": audio_duration,
                "audio_sample_rate": extra.get("audio_sample_rate"),
                "usage_characters": usage_characters,
                "word_count": extra.get("word_count"),
                "trace_id": body.get("trace_id"),
                "text_length": len(text),
            },
            artifacts=[str(output_path), str(metadata_path)],
            cost_usd=cost,
            model=model,
        )

    # -- payload ---------------------------------------------------------

    def _build_payload(
        self,
        inputs: dict[str, Any],
        *,
        text: str,
        voice_id: str,
        model: str,
    ) -> dict[str, Any]:
        voice_setting: dict[str, Any] = {
            "voice_id": voice_id,
            "speed": float(inputs.get("speed", 1.0)),
            "vol": float(inputs.get("vol", 1.0)),
            "pitch": int(inputs.get("pitch", 0)),
        }
        emotion = inputs.get("emotion")
        if emotion:
            if emotion in {"fluent", "whisper"} and not model.startswith("speech-2.6"):
                raise RuntimeError(
                    f"Emotion '{emotion}' requires a speech-2.6 model; '{model}' "
                    "does not support it."
                )
            voice_setting["emotion"] = emotion

        audio_setting = {
            "sample_rate": int(inputs.get("sample_rate", 32000)),
            "format": inputs.get("format", "mp3"),
            "channel": int(inputs.get("channel", 1)),
        }
        if audio_setting["format"] == "mp3":
            audio_setting["bitrate"] = int(inputs.get("bitrate", 128000))

        payload: dict[str, Any] = {
            "model": model,
            "text": text,
            "stream": False,
            "output_format": inputs.get("output_format", "hex"),
            "voice_setting": voice_setting,
            "audio_setting": audio_setting,
        }

        language_boost = inputs.get("language_boost")
        if language_boost:
            payload["language_boost"] = language_boost

        normalization = inputs.get("text_normalization_mode")
        if normalization:
            payload["text_normalization_mode"] = normalization

        if inputs.get("pronunciation_dict"):
            payload["pronunciation_dict"] = inputs["pronunciation_dict"]
        if inputs.get("voice_modify"):
            payload["voice_modify"] = inputs["voice_modify"]
        if inputs.get("timbre_weights"):
            payload["timbre_weights"] = inputs["timbre_weights"]

        if inputs.get("subtitle_enable"):
            payload["subtitle_enable"] = True
            payload["subtitle_type"] = inputs.get("subtitle_type", "sentence")

        return payload

    @staticmethod
    def _extension_for_format(fmt: str) -> str:
        return {
            "mp3": "mp3",
            "pcm": "pcm",
            "flac": "flac",
            "wav": "wav",
            "opus": "opus",
            "pcmu_raw": "raw",
            "pcmu_wav": "wav",
        }.get(fmt, "mp3")
