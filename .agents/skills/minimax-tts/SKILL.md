---
name: minimax-tts
description: Generate multilingual narration with the official MiniMax T2A v2 API (speech-2.8/2.6/02/01). Use when creating Spanish or other non-English voiceovers, when the user prefers MiniMax/Hailuo, when narration needs emotion control or explicit pause markers, or when you need sentence/word-level subtitle timing straight from the provider.
---

# MiniMax TTS

Requires `MINIMAX_API_KEY` in `.env`.
Set `MINIMAX_TTS_VOICE` for the default voice, or pass `voice_id` to the tool.

## Current API

Synchronous text-to-audio:

```text
POST https://api.minimax.io/v1/t2a_v2
Authorization: Bearer ${MINIMAX_API_KEY}
```

Voice discovery:

```text
POST https://api.minimax.io/v1/get_voice
{"voice_type": "system"}
```

Full reference: https://platform.minimax.io/docs/api-reference/speech-t2a-http

Mainland China host is `https://api.minimaxi.com` — set `MINIMAX_REGION=cn`, or
`MINIMAX_BASE_URL` to override the endpoint entirely.

## Models

`speech-2.8-hd` (default, best quality), `speech-2.8-turbo` (cheapest/fastest),
`speech-2.6-hd`, `speech-2.6-turbo`, `speech-02-hd`, `speech-02-turbo`,
`speech-01-hd`, `speech-01-turbo`.

Interjection tags — `(laughs)`, `(sighs)`, `(breath)`, `(gasps)`, `(coughs)`,
`(exhale)`, `(inhale)`, `(sniffs)`, `(humming)`, `(whisper)` — require the
`speech-2.8-*` models.

`emotion` values: `happy`, `sad`, `angry`, `fearful`, `disgusted`, `surprised`,
`calm`, `fluent`, `whisper`. The last two require `speech-2.6-*`. Omit `emotion`
and the model picks the most natural fit for the text — that is usually the
better choice for narration.

## Voice selection

System voices are language-prefixed ids. Spanish set includes:

| Use | voice_id |
|---|---|
| Deadpan male narrator | `Spanish_Deep-tonedMan` |
| Neutral narrator | `Spanish_Narrator` |
| Cinematic storyteller | `Spanish_CaptivatingStoryteller` |
| Calm female | `Spanish_SereneWoman` |
| Grave male | `Spanish_ThoughtfulMan` |

Run `operation="list_voices"` to get the live list for the account, including
quick-cloned and text-to-voice generated voices.

## OpenMontage Usage

Through the selector:

```python
from tools.audio.tts_selector import TTSSelector

result = TTSSelector().execute({
    "preferred_provider": "minimax",
    "text": "El mundo se acaba... yo termino el café.",
    "voice_id": "Spanish_Deep-tonedMan",
    "language_boost": "Spanish",
    "emotion": "calm",
    "output_path": "projects/my-video/assets/audio/narration.mp3",
})
```

Or directly:

```python
from tools.audio.minimax_tts import MiniMaxTTS

result = MiniMaxTTS().execute({
    "text": "El mundo se acaba... yo termino el café.",
    "voice_id": "Spanish_Deep-tonedMan",
    "language_boost": "Spanish",
    "output_path": "projects/my-video/assets/audio/vo.mp3",
})
```

The provider writes:

- `output_path`: the audio file
- `metadata_path`: full provider response JSON, defaulting to `<output_path>.json`
- `<output_path>.subtitles.json`: aligned subtitle timing when `subtitle_enable` is true

## Pause and pronunciation control

- Pause: insert `<#x#>` where `x` is seconds, e.g. `El mundo se acaba<#0.8#>... yo termino el café.`
  Markers cannot be consecutive and must sit between speakable segments.
- Pronunciation: `pronunciation_dict={"tone": ["resume/(rɪˈzjuːm)"]}`.
- Text normalization: `text_normalization_mode="quality"` for digits and abbreviations
  (non-streaming `speech-2.6`/`speech-2.8` only).

## Parameters

- `voice_id`: system/cloned/generated voice. Defaults to `MINIMAX_TTS_VOICE`.
- `model`: defaults to `speech-2.8-hd`.
- `speed`: `0.5`–`2.0`, default `1.0`. Lower is slower and more deliberate.
- `vol`: `(0, 10]`, default `1.0`.
- `pitch`: `-12`–`12` semitones, default `0`.
- `language_boost`: `Spanish`, `English`, `auto`, ... — leave unset for detection.
- `format`: `mp3` (default), `wav`, `flac`, `pcm`, `opus`.
- `sample_rate`: default `32000`. `bitrate` (mp3 only): default `128000`.
- `subtitle_enable` + `subtitle_type` (`sentence` | `word`): provider-aligned captions.
- `output_format`: `hex` (default, inline) or `url` (24h download link).

## Recommended Workflow

1. Generate a 10-15 second sample before a full paid narration.
2. Ask the user to approve accent, naturalness, and pace.
3. Generate the full narration only after approval.
4. Keep the metadata JSON — it is the source of truth for subtitle timing.
5. Build captions from `subtitle_file` timestamps, not estimated text length.
6. Let the video duration follow the approved voice rhythm unless the user asks otherwise.

## Pricing

$100 per 1M characters (HD tier), $60 per 1M (Turbo tier). The tool computes cost
from the provider-reported `usage_characters`, not from an estimate.

## Troubleshooting

- `2013 invalid input parameters`: usually a bad `voice_id` or an unsupported
  combination (e.g. `emotion="whisper"` on a `speech-2.8` model).
- `1004 authentication failed`: the key is wrong or belongs to the other host.
  A global key does not work on `api.minimaxi.com` and vice versa.
- `1002 rate limit exceeded`: slow down and retry; the tool retries twice.
- `1042 invalid characters exceed 10%`: the text contains too many unsupported
  characters — strip control characters before sending.
- No audio in the response: check `base_resp.status_msg` in the metadata JSON.

## Safety

Never print or write the API key to logs, metadata, patches, or project artifacts.
`.env.example` should contain only empty variable names.
