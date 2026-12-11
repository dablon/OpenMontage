# Batch render: 4 shots for the "cafe_endgame" TikTok montage.
# Wan 2.2 TI2V-5B GGUF local, 720x1280, quality tier (121f/20 steps), tiled decode.
# Order matters: each clip is a beat of the same story arc.

$ErrorActionPreference = "Continue"
$py = ".\.venv\Scripts\python.exe"
$shots = @(
  @{ name = "shot2_reveal";
     prompt = "Interior of a small apartment at dawn, the camera slowly dollying backward and pulling away from a ceramic cup of coffee on a windowsill to reveal a large window. Through the glass the city is burning, skyscrapers engulfed in orange flames and thick black smoke, the entire sky glowing blood red. Warm morning light inside the room mixes with the hellish red glow flooding through the window. 35mm lens, slow dolly backward, cinematic, grainy 35mm film look." },
  @{ name = "shot3_meteor";
     prompt = "Wide shot from inside an apartment looking out through a large window at an enormous glowing fireball streaking down toward the horizon over a burning city skyline, a long bright tail of flame trailing behind it, the sky glowing deep red and orange, towers of smoke rising from the city. The camera is static, wide lens, awe-inspiring scale, cinematic, grainy 35mm film look." },
  @{ name = "shot4_impact";
     prompt = "A fireball strikes the horizon behind a burning city skyline, a blinding white and orange shockwave expanding outward across the sky, the horizon erupting into fire and ash, dark buildings silhouetted against the blast, the ground shaking. The camera shakes violently, handheld, extreme wide lens, cinematic, grainy 35mm film look." },
  @{ name = "shot5_landing";
     prompt = "Close-up of a ceramic cup of black coffee on a worn wooden windowsill, thick white steam curling upward from the coffee, the cup completely still and untouched. The room is now bathed in deep red firelight coming from the window, a faint flickering glow playing across the ceramic surface. The camera slowly pushes in, 50mm lens, shallow depth of field, calm and still, cinematic, grainy 35mm film look." }
)

foreach ($s in $shots) {
  Write-Host "=== RENDER $($s.name) ==="
  & $py scripts\wan22_render.py --prompt $s.prompt `
      --orientation portrait --tier quality --tiled `
      --timeout 5400 --out "projects\cafe-endgame\assets\video\$($s.name).mp4"
  Write-Host "=== DONE $($s.name) ==="
}
Write-Host "=== BATCH COMPLETE ==="
