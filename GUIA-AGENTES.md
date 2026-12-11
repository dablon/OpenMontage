# Guía: video con Wan 2.2 TI2V-5B local, conducido por Claude Code u OpenCode

> Guía local del fork. Todo el stack de video corre **en esta máquina**, sin API
> de pago y sin internet en el momento de renderizar.

---

## 0. TL;DR

```powershell
cd C:\repos\nico\OpenMontage

# 1. Render de un clip vertical (TikTok) con el preset de entrega
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "a rain-slicked neon street at night, slow dolly forward" `
  --orientation portrait --tier quality --out out\tiktok_hook.mp4
```

El script devuelve JSON por stdout. `success: true` + `output` = archivo listo.
`success: false` + `error` = qué falló.

Los agentes (Claude Code / OpenCode) **no hablan con ComfyUI directamente**:
llaman a ese script, leen el JSON y deciden el siguiente paso.

---

## 1. Arquitectura

```
Claude Code / OpenCode          (leen el skill wan22-5b-local)
        │
        │  python scripts/wan22_render.py --prompt ... --tier ...
        ▼
OpenMontage  (tool wan22_5b_gguf_video, registro por importlib)
        │  POST /prompt + polling de /history
        ▼
ComfyUI 0.48.0  (127.0.0.1:8188, custom node ComfyUI-GGUF)
        │
        ▼
Wan 2.2 TI2V-5B  (GGUF Q5_K_M)  →  mp4 h264 24fps
```

Tres piezas, tres lugares:

| Pieza | Ruta | Nota |
|---|---|---|
| Fork de OpenMontage | `C:\repos\nico\OpenMontage` | repo donde vive el tool y los skills |
| ComfyUI | `C:\repos\nico\comfyui-wan22\ComfyUI` | servidor de inferencia, 24 GB en disco |
| Modelos | dentro de `ComfyUI\models\` | ~11 GB, ver sección 2 |

---

## 2. Requisitos y estado actual

| Requisito | Estado | Detalle |
|---|---|---|
| GPU | ✅ | RTX 3060 12GB (GA106, sm_86, Ampere) — 12.288 MB VRAM |
| ComfyUI | ✅ | 0.48.0 + torch 2.14.1+cu130 + ComfyUI-GGUF (city96) |
| Modelos | ✅ | GGUF Q5_K_M + umT5 INT8 + VAE, verificados por sha256 |
| venv del fork | ✅ | `C:\repos\nico\OpenMontage\.venv` (Python 3.12) |
| RAM libre | ⚠️ | 48 GB totales; ComfyUI reserva ~19,6 GB fijados |

**El limitante es VRAM, no disco ni RAM.** El pico medido es 98% de la tarjeta
en renders verticales. Ver sección 8.

### Variables de entorno (ya están en `.env`)

```ini
VIDEO_GEN_LOCAL_ENABLED=true
VIDEO_GEN_LOCAL_MODEL=wan2.2-ti2v-5b
COMFYUI_SERVER_URL=http://127.0.0.1:8188
COMFYUI_VIDEO_SERVER_URL=http://127.0.0.1:8188
```

`VIDEO_GEN_LOCAL_MODEL` es lo que hace que el selector de video de OpenMontage
elija la ruta local en vez de un proveedor de pago.

---

## 3. Puesta en marcha

### 3.1 Arrancar ComfyUI

```powershell
cd C:\repos\nico\comfyui-wan22\ComfyUI
.\.venv\Scripts\python.exe main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch
```

Dejarlo en una terminal aparte. **No** usar `--fast fp16_accumulation`: el
kernel cutlass fp16 rechaza las formas GGUF y revienta con
`cutlass_fp16_linear: K mismatch`.

> El servidor debe seguir vivo durante todo el render. Si se cierra a mitad de
> camino, el trabajo **no** se cancela: el error trae el `prompt_id` y se puede
> reanudar.

### 3.2 Verificar el stack de modelos

```powershell
cd C:\repos\nico\OpenMontage
.\.venv\Scripts\python.exe scripts\setup_wan22_models.py --verify
```

Salida esperada:

```
  ok   wan22-5b-q5      ok
  ok   umt5-int8        ok
  ok   wan22-vae        ok
```

Si falta algo, el propio script lo descarga con rango en paralelo y verifica el
sha256:

```powershell
.\.venv\Scripts\python.exe scripts\setup_wan22_models.py
```

> **No descargues modelos mientras se renderiza.** ComfyUI mueve pesos entre
> disco, RAM y VRAM durante el offload; una descarga compitiendo por el disco
> ralentiza el sampling (medido: 15,4 s/it → 15,8 s/it con una descarga de
> 3,6 GB en paralelo). No es grave, pero es tiempo gratis que se pierde.

### 3.3 Render de humo

```powershell
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "a coffee cup on a wooden table, morning light, static shot" `
  --orientation landscape --tier preview --out out\smoke.mp4
```

Debe devolver `success: true` en ~2 min.

Para ver el contrato completo del tool (geometría, tiers, tiempos medidos):

```powershell
.\.venv\Scripts\python.exe scripts\wan22_render.py --prompt x --info
```

---

## 4. Claude Code

### 4.1 Qué encuentra Claude Code solo

Al abrir el repo, Claude Code lee:

| Archivo | Para qué |
|---|---|
| `CLAUDE.md` | puntero a `AGENT_GUIDE.md` (reglas de ruteo de OpenMontage) |
| `.claude/skills/wan22-5b-local/SKILL.md` | **el skill de video local** |
| `.claude/skills/*/` | los otros 90+ skills del proyecto |
| `.env` | configuración (Claude Code lo lee si lo pides explícitamente) |

El skill **no** se inyecta entero: Claude ve su `description` y lo carga con la
herramienta `Skill` cuando la tarea encaja. Por eso la `description` del skill
menciona explícitamente Wan 2.2, ComfyUI y el rango de VRAM.

### 4.2 Sesión típica

```powershell
cd C:\repos\nico\OpenMontage
claude
```

```
> Generame un clip vertical para TikTok: un café humeando en una ventana con
  lluvia, la cámara hace un push-in lento. Quiero el archivo en out/cafe.mp4
```

Lo que debería hacer Claude:

1. Cargar el skill `wan22-5b-local` (por la `description`).
2. Detectar que ComfyUI no está corriendo → arrancar el server o pedirlo.
3. Renderizar primero en `preview` (o `draft`), mirar el resultado, ajustar el
   prompt y solo entonces pasar a `quality`.
4. Entregar la ruta del archivo.

Si quieres mandarlo directo:

```
> Usa wan22_5b_gguf_video con orientation portrait, tier quality,
  prompt "..." y salida out/cafe.mp4
```

### 4.3 Permisos (para que no pregunte cada comando)

En `settings.local.json` del proyecto (Claude Code lo crea solo la primera vez
que aprobás un comando, con el formato que él usa):

```json
{
  "permissions": {
    "allow": [
      "Bash(.\\.venv\\Scripts\\python.exe scripts\\wan22_render.py:*)",
      "Bash(.\\.venv\\Scripts\\python.exe scripts\\setup_wan22_models.py:*)"
    ]
  }
}
```

Si Claude invoca el script con otro formato de path (por ejemplo
`python scripts\wan22_render.py`), copiá la regla que él te sugiera: las
reglas de Bash hacen prefijo sobre el comando literal.

### 4.4 Atajos que funcionan con Claude Code

| Comando | Qué hace |
|---|---|
| `/skills` | lista los skills disponibles en el proyecto |
| `/wan22-5b-local` | carga el skill explícitamente |
| `!` al inicio de línea | ejecuta un comando shell en la sesión |

> `/skills` existe en Claude Code 2.1.x. Si tu build no lo expone, pedile la
> lista de skills al agente: la información es la misma.

---

## 5. OpenCode

### 5.1 Qué encuentra OpenCode solo

OpenCode busca skills en seis rutas, y las tres del proyecto aplican:

| Ruta | Estado |
|---|---|
| `.opencode/skills/` | nativa de OpenCode — **copia local** |
| `.claude/skills/` | compatibilidad — ya existía |
| `.agents/skills/` | estándar Agent Skills — ya existía |

Y las reglas del proyecto salen de `AGENTS.md` (con fallback a `CLAUDE.md`).

> Nota: OpenCode 2.3.1+ cae a `CLAUDE.md` cuando no hay `AGENTS.md`. Este repo
> tiene los dos, así que manda `AGENTS.md`.

### 5.2 Configuración local

El repo ya trae un `opencode.json` en la raíz con los permisos del script de
render (esquema `permission` de OpenCode 2.5, el mismo que usa tu config
global):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "permission": {
    "skill": { "*": "allow" },
    "bash": {
      "*wan22_render.py*": "allow",
      "*setup_wan22_models.py*": "allow"
    }
  }
}
```

> No se define `instructions` a propósito: el config global ya trae el suyo y
> pisarlo dejaría fuera tus reglas globales. OpenCode carga `AGENTS.md` del
> proyecto por su cuenta.

Para verificar que el skill quedó discovered, en la sesión de OpenCode pedí la
lista de skills; debería aparecer `wan22-5b-local` con su descripción.

### 5.3 Sesión típica

```powershell
cd C:\repos\nico\OpenMontage
opencode
```

```
> Generame un clip vertical para TikTok: un café humeando en una ventana con
  lluvia, push-in lento. Salida out/cafe.mp4
```

El flujo es el mismo que en Claude Code: OpenCode carga el skill, lanza el
script, lee el JSON.

---

## 6. Referencia del CLI

`scripts/wan22_render.py` es la superficie que ambos agentes usan.

| Flag | Valores | Default | Notas |
|---|---|---|---|
| `--prompt` | texto | — | **obligatorio** |
| `--operation` | `text_to_video` \| `image_to_video` | `text_to_video` | |
| `--ref` | ruta a imagen | — | primer frame para i2v |
| `--orientation` | `landscape` \| `portrait` \| `square` | `landscape` | 1280x704 / 720x1280 / 704x704 |
| `--tier` | `preview` \| `draft` \| `quality` | `quality` | 49f/10, 49f/20, 121f/20 |
| `--width` / `--height` | enteros | según tier | múltiplos de 16 |
| `--frames` | 4n+1 | según tier | 49, 121, 241 |
| `--steps` | entero | según tier | 20 es el piso real del modelo |
| `--seed` | entero | aleatorio | misma seed = mismo clip |
| `--cfg` | float | 5.0 | |
| `--tiled` | flag | off | decode VAE tileado, menos VRAM |
| `--out` | ruta .mp4 | autogenerado | |
| `--timeout` | segundos | 3600 | |
| `--info` | flag | — | imprime el contrato del tool y sale |

**Regla de oro:** `--frames` y `--steps` pisan al `--tier`; `--width` y
`--height` pisan al `--orientation`.

### Formato de salida

```json
{
  "success": true,
  "wall_s": 250.8,
  "output": "C:\\repos\\nico\\OpenMontage\\out\\clip.mp4",
  "width": 720, "height": 1280, "num_frames": 49, "steps": 10,
  "quality_tier": "quality", "tiled_decode": false,
  "duration_seconds": 2.04, "codec": "h264", "size_bytes": 637439,
  "timing": { "comfy_prompt_exec_s": 247.26, "wall_s": 250.8 },
  "seed": 20261210, "error": null
}
```

---

## 7. Recetas

### 7.1 TikTok / Reels / Shorts (9:16)

```powershell
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "a rain-slicked neon street at night, reflections on wet asphalt, slow dolly forward" `
  --orientation portrait --tier quality --tiled --out out\tiktok_hook.mp4
```

- `portrait` → **720x1280**, que es 9:16 exacto. Es el frame que TikTok, Reels y
  Shorts esperan; no hay que letterboxear ni recortar.
- 121 frames @ 24fps = **5,04 s**.
- `--tiled` es lo que deja el render de entrega en **79,9% de VRAM** en vez de
  98,3%, sin costo de tiempo. Usalo siempre en `quality`.
- Si el clip va a ser un insert corto dentro de un montaje, `draft` (49f/20
  pasos) es más eficiente y suele bastar.

### 7.2 YouTube (16:9)

```powershell
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "a wide shot of a lone cyclist crossing a bridge at dawn, fog, long lens" `
  --orientation landscape --tier quality --tiled --out out\yt_broll.mp4
```

- `landscape` → **1280x704**, el frame nativo del checkpoint.
- Ojo: 1280x704 es 16:9-ish pero **no** es 1920x1080 exacto. Si necesitas
  1080p real, escala con ffmpeg después (`scale=1920:1080`) — estirar no.

### 7.3 Image-to-video (primer frame controlado)

```powershell
.\.venv\Scripts\python.exe scripts\wan22_render.py `
  --prompt "the character turns slowly to look at the camera, hair moving in the wind" `
  --operation image_to_video --ref assets\primer_frame.png `
  --orientation portrait --tier quality --tiled --out out\i2v.mp4
```

La imagen es el **primer frame**: el modelo la anima. Para consistencia de
personaje entre escenas, generar todos los primeros frames con el mismo
prompt de personaje y con la misma seed.

### 7.4 Barrido de prompts (el flujo correcto)

Renderizar todas las variantes en `preview` y solo la ganadora en `quality`:

```powershell
foreach ($p in $prompts) {
  .\.venv\Scripts\python.exe scripts\wan22_render.py --prompt $p `
    --orientation portrait --tier preview --out "out\sweep\$($i).mp4"
}
```

A 720x1280 el preview son ~250 s: 5 candidatos = ~21 min. Renderizar los 5 en
`quality` serían ~2 h. La diferencia es el presupuesto entero de la sesión.

---

## 8. Tiempos medidos y presupuesto de VRAM

RTX 3060 12GB, ComfyUI 0.48.0, torch 2.14.1+cu130, ComfyUI-GGUF.

| Render | Wall clock | Pico VRAM | Notas |
|---|---|---|---|
| 832x480, 49f, 10 pasos | 89,8 s | 11.453 MB | iteración horizontal |
| 704x1280, 49f, 10 pasos | 230,5 s | — | vertical nativo del modelo |
| **720x1280, 49f, 10 pasos** | **250,8 s** | **12.062 MB (98,1%)** | **9:16 exacto** |
| 720x1280, 49f, 10 pasos, `--tiled` | 281,0 s | 11.428 MB (93,0%) | mismo plano, decode tileado |
| 720x1280, 49f, 10 pasos, i2v `--tiled` | 291,3 s | 11.510 MB | con imagen de referencia |
| 1280x704, 121f, 20 pasos | 1286,8 s (21,4 min) | 12.077 MB (98,3%) | calidad horizontal |
| **1280x704, 121f, 20 pasos, `--tiled`** | **1292,9 s (21,5 min)** | **9.816 MB (79,9%)** | **calidad, con aire** |

**El costo es superlineal**: la atención es cuadrática en la longitud de la
secuencia. 720p son 109.120 tokens de latente contra 20.280 a 480p, y eso son
18x más lento, no 5,6x. Por eso **cortar frames compra mucho más que cortar
steps**.

### El pico está en el decode del VAE, no en el sampling

Un detalle que cambia la estrategia: el sampling a 49 frames ocupa ~8,8 GB, y
el salto a 12 GB ocurre al decodificar los frames a píxeles. Por eso el
flag `--tiled` (decode VAE tileado, con chunks temporales) es la palanca real
de VRAM, y por eso la precondición operativa es cerrar las apps que toman VRAM.

Medido en el render de entrega de 121 frames:

| Decode | Wall clock | Pico VRAM | VRAM libre |
|---|---|---|---|
| plano `VAEDecode` | 1286,8 s | 12.077 MB | 211 MB (1,7%) |
| **`VAEDecodeTiled`** | **1292,9 s** | **9.816 MB** | **2.472 MB (20,1%)** |

**El tileado es el mismo de tiempo y deja 2,26 GB de aire.** Pasa de 98,3% a
79,9% de ocupación: la tarjeta deja de pelear con el decode y podés renderizar
con el navegador abierto.

En 49 frames el balance es distinto: el decode tileado cuesta +12% de tiempo
(281,0 s vs 250,8 s) a cambio de ~630 MB. Ahí el decode plano aguanta.

**Regla práctica:** para el preset de entrega (121 frames) usá `--tiled`
siempre. Para iteración (49 frames) el decode plano es más rápido.

### Trampa al medir: ComfyUI cachea por nodo

ComfyUI reutiliza la salida de un nodo si sus entradas no cambian. Si
re-renderizas el mismo prompt, seed, tamaño y pasos, **solo se re-ejecuta el
decode** y el render "sale" en 100 s en vez de 250 s — con el sampling cacheado.

Consecuencia práctica: cualquier medición de tiempo tiene que hacerse con
**cache en frío** (cambiar el seed o el prompt). Y es una buena noticia para
iterar: si solo cambiás el decode o el mux, el render es casi instantáneo.

### Precondiciones operativas

- **Cerrá las apps pesadas antes de renderizar** — Chrome, Teams, Spotify,
  overlays de NVIDIA. La falla aparece en el decode, después de que ya pagaste
  el sampling.
- **Liberá RAM antes de la sesión**: `wsl --shutdown` suele devolver ~16 GB
  (Docker/WSL se quedan con 16 GB de los 48).
- **Triton no existe en Windows**, así que no cargan los kernels fusionados de
  comfy-kitchen: se usan los backends CUDA y eager. En Linux/WSL2 el mismo
  workflow rinde más.

---

## 9. Troubleshooting

| Síntoma | Causa | Qué hacer |
|---|---|---|
| `cutlass_fp16_linear: K mismatch` | ComfyUI arrancó con `--fast fp16_accumulation` | reiniciar sin ese flag |
| OOM en el decode | otra app tomó VRAM | cerrarlas, o usar `--tiled`, o bajar a `--tier preview` |
| `status` no es `available` | ComfyUI caído, o falta el nodo GGUF | `curl http://127.0.0.1:8188/object_info` y buscar `UnetLoaderGGUF` |
| `missing_models` en el JSON | el server está arriba pero falta el stack | `scripts/setup_wan22_models.py` y **reiniciar ComfyUI** (cacha la lista de modelos) |
| timeout | el job sigue vivo en el server | reintentar con `resume_prompt_id` en vez de resubir (no se paga dos veces el sampling) |
| el render tarda mucho más de lo medido | otra descarga o un build corriendo | medir con `nvidia-smi`; el sampling va a ~15,8 s/it a 720x1280 |
| el video sale negro o静止 | prompt degenerado | cambiar seed y bajar `cfg` a 4.0 |

---

## 11. Prompts de arranque (copiar y pegar)

Estos prompts están escritos para que el agente Finds el skill solo, arranque
ComfyUI si hace falta y respete el ciclo barato → caro.

### Claude Code

```
Usá el skill wan22-5b-local. Quiero un clip vertical 9:16 para TikTok:
<descripción del plano>. Hacé el render en preview primero, mostrame el
resultado, y solo si la composición funciona lo pasás a quality.
Salida: out/<nombre>.mp4
```

```
Usá el skill wan22-5b-local. Generame 3 variaciones de plano para YouTube
16:9: <descripción>, con distinta iluminación. Todas en preview, después
elegí la mejor y renderizala en quality.
```

### OpenCode

```
Cargá el skill wan22-5b-local y generá un clip vertical para TikTok:
<descripción>. Primero preview, después quality si se ve bien. Salida
out/<nombre>.mp4
```

```
Revisá el video out/<nombre>.mp4. Decime si la composición, el movimiento y
la luz funcionan para un hook de TikTok, y proponé un prompt corregido.
```

### El ciclo correcto (el que el agente debe seguir)

```
1. ¿ComfyUI está vivo?      → si no: arrancar, esperar /system_stats
2. ¿Están los modelos?      → scripts/setup_wan22_models.py --verify
3. preview (49f/10 pasos)   → ~90 s en 832x480, ~250 s en 720x1280
4. ¿El plano funciona?      → mirar el frame, ajustar prompt, cambiar seed
5. quality (121f/20 pasos)  → ~21 min en 1280x704
6. ¿Hace falta --tiled?     → solo si el render de 121f se acerca al límite
```

### Revisando el resultado

Un MP4 renderizado no se juzga por los metadatos: hay que mirarlo.

```powershell
# extraer un frame para revisarlo
ffmpeg -y -v error -i out\clip.mp4 -vf "select=eq(n\,24)" -vframes 1 out\frame.png

# dimensions, duracion, codec
ffprobe -v quiet -print_format json -show_format -show_streams out\clip.mp4
```

Un frame con desviación estándar por debajo de ~5 es un frame negro: el prompt
degeneró, hay que cambiar seed y bajar `cfg` a 4.0.

---

## 12. Mapa de archivos de esta guía

| Archivo | Rol |
|---|---|
| `scripts/wan22_render.py` | CLI que invocan Claude Code y OpenCode |
| `scripts/setup_wan22_models.py` | instalador/verificador del stack (sha256) |
| `tools/video/wan22_5b_gguf_video.py` | el tool: geometría, tiers, workflow, tiled decode |
| `tools/_comfyui/workflows/wan22-ti2v-5b-gguf-t2v.json` | grafo API de ComfyUI (T2V) |
| `tools/_comfyui/workflows/wan22-ti2v-5b-gguf-i2v.json` | grafo API de ComfyUI (I2V) |
| `tools/_comfyui/metadata.py` | catálogo del stack y URLs de descarga |
| `skills/core/wan22-5b-local.md` | skill en el formato interno de OpenMontage |
| `.agents/skills/wan22-5b-local/SKILL.md` | skill estándar (Claude Code, OpenCode, Codex) |
| `.claude/skills/wan22-5b-local/SKILL.md` | skill para Claude Code |
| `.opencode/skills/wan22-5b-local/SKILL.md` | skill para OpenCode |
| `.env` | configuración de la ruta local |

### Comandos de mantenimiento

```powershell
# estado del stack
.\.venv\Scripts\python.exe scripts\setup_wan22_models.py --verify

# contrato del tool
.\.venv\Scripts\python.exe scripts\wan22_render.py --prompt x --info

# ver qué herramientas ve OpenMontage
.\.venv\Scripts\python.exe -c "from tools.tool_registry import ToolRegistry; r=ToolRegistry(); r.discover('tools'); print(len(r.list_all()),'tools')"
```
