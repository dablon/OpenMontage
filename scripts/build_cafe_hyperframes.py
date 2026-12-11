"""Generate the atelier HyperFrames composition for "El último café".

index.html          host: 5 <video> beats (direct root children) + 5 title-card
                    sub-composition slots + the impact flash.
compositions/tc*.html  one sub-composition per title card.

Sub-composition rules that this generator encodes:
  - everything the runtime needs lives INSIDE <template> (style, markup, script)
  - host data-composition-id == inner template data-composition-id ==
    window.__timelines key, per card
  - the root is styled by #root, never by a class
  - ids are prefixed with the composition id so they stay unique once assembled
  - entrance tweens use fromTo (re-seek safe), never from()
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HF = ROOT / "projects" / "cafe-endgame" / "hyperframes"
COMPS = HF / "compositions"
COMPS.mkdir(parents=True, exist_ok=True)

GOOGLE_FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
    '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
    '    <link href="https://fonts.googleapis.com/css2?family=Anton&family=Archivo:wght@600;800&display=block" rel="stylesheet" />'
)

# --- shared palette, duplicated per file (CSS is scoped per composition) ----
PALETTE = """
        :root {
          --cream: #f6ead6;
          --ember: #ff6a1f;
          --ink: #0b0507;
          --display: "Anton", "Archivo", sans-serif;
        }
"""

# --- the five title cards --------------------------------------------------
# each: id, host start, host duration, html body, local timeline, extra css
CARDS = [
    {
        "id": "tc1",
        "start": 0.15,
        "duration": 1.65,
        "layout": "stamp",
        "css": """
        .stamp {
          position: absolute;
          top: 204px;
          left: 96px;
          display: flex;
          align-items: baseline;
          gap: 12px;
          opacity: 0;
        }
        .stamp .time {
          font-family: var(--display);
          font-size: 31px;
          font-weight: 400;
          letter-spacing: 0.16em;
          color: var(--cream);
          text-shadow: 0 2px 16px rgba(0, 0, 0, 0.92);
          white-space: nowrap;
        }
        .stamp .rule {
          display: block;
          width: 64px;
          height: 2px;
          background: var(--ember);
          transform-origin: left center;
          box-shadow: 0 0 14px rgba(255, 106, 31, 0.75);
        }
""",
        "body": """<div class="stamp">
          <span class="time">7:12 AM</span>
          <span class="rule"></span>
        </div>""",
        "timeline": """        tl.fromTo(
          "#tc1-stamp",
          { opacity: 0, x: -26 },
          { opacity: 1, x: 0, duration: 0.42, ease: "power4.out" },
          0
        );
        tl.fromTo(
          "#tc1-rule",
          { scaleX: 0 },
          { scaleX: 1, duration: 0.5, ease: "power3.out" },
          0.13
        );""",
    },
    {
        "id": "tc2",
        "start": 2.0,
        "duration": 2.2,
        "layout": "stack",
        "css": """
        .stack {
          position: absolute;
          left: 56px;
          right: 56px;
          bottom: 470px;
          display: flex;
          flex-direction: column;
          align-items: center;
          text-align: center;
        }
        .stack .l1 {
          display: block;
          font-family: var(--display);
          font-size: 60px;
          font-weight: 400;
          line-height: 0.96;
          letter-spacing: 0.004em;
          text-transform: uppercase;
          color: var(--cream);
          text-shadow: 0 3px 5px rgba(0, 0, 0, 0.92), 0 12px 38px rgba(0, 0, 0, 0.85);
          opacity: 0;
        }
        .stack .l2 {
          display: block;
          font-family: var(--display);
          font-size: 60px;
          font-weight: 400;
          line-height: 0.96;
          letter-spacing: 0.004em;
          text-transform: uppercase;
          color: var(--ember);
          text-shadow: 0 3px 5px rgba(0, 0, 0, 0.92), 0 12px 44px rgba(255, 106, 31, 0.5);
          opacity: 0;
        }
""",
        "body": """<div class="stack">
          <span class="l1">La ciudad</span>
          <span class="l2">arde</span>
        </div>""",
        "timeline": """        tl.fromTo(
          "#tc2-l1",
          { opacity: 0, y: 46 },
          { opacity: 1, y: 0, duration: 0.55, ease: "power3.out" },
          0
        );
        tl.fromTo(
          "#tc2-l2",
          { opacity: 0, y: 18 },
          { opacity: 1, y: 0, duration: 0.45, ease: "power4.out" },
          0.22
        );
        tl.to("#tc2-l1", { opacity: 0, y: -18, duration: 0.4, ease: "power2.in" }, 1.7);
        tl.to("#tc2-l2", { opacity: 0, y: -18, duration: 0.4, ease: "power2.in" }, 1.7);""",
    },
    {
        "id": "tc3",
        "start": 5.8,
        "duration": 4.0,
        "layout": "stack",
        "css": """
        .stack {
          position: absolute;
          left: 56px;
          right: 56px;
          bottom: 268px;
          display: flex;
          flex-direction: column;
          align-items: center;
          text-align: center;
        }
        .stack .l1 {
          display: block;
          font-family: var(--display);
          font-size: 50px;
          font-weight: 400;
          line-height: 0.98;
          letter-spacing: 0.004em;
          text-transform: uppercase;
          color: var(--cream);
          text-shadow: 0 3px 5px rgba(0, 0, 0, 0.92), 0 12px 38px rgba(0, 0, 0, 0.85);
          opacity: 0;
        }
        .stack .l2 {
          display: block;
          font-family: var(--display);
          font-size: 50px;
          font-weight: 400;
          line-height: 0.98;
          letter-spacing: 0.004em;
          text-transform: uppercase;
          color: var(--cream);
          text-shadow: 0 3px 5px rgba(0, 0, 0, 0.92), 0 12px 38px rgba(0, 0, 0, 0.85);
          opacity: 0;
        }
""",
        "body": """<div class="stack">
          <span class="l1">Y algo viene</span>
          <span class="l2">del cielo</span>
        </div>""",
        "timeline": """        tl.fromTo(
          "#tc3-l1",
          { opacity: 0, y: 34 },
          { opacity: 1, y: 0, duration: 0.6, ease: "power3.out" },
          0
        );
        tl.fromTo(
          "#tc3-l2",
          { opacity: 0, y: 24 },
          { opacity: 1, y: 0, duration: 0.6, ease: "power3.out" },
          0.14
        );
        tl.to("#tc3-l1", { opacity: 0, y: -16, duration: 0.45, ease: "power2.in" }, 3.55);
        tl.to("#tc3-l2", { opacity: 0, y: -16, duration: 0.45, ease: "power2.in" }, 3.55);""",
    },
    {
        "id": "tc4",
        "start": 13.0,
        "duration": 5.9,
        "layout": "stack",
        "css": """
        .stack {
          position: absolute;
          left: 56px;
          right: 56px;
          top: 230px;
          bottom: auto;
          display: flex;
          flex-direction: column;
          justify-content: flex-start;
          align-items: center;
          text-align: center;
        }
        .stack .l1 {
          display: block;
          font-family: var(--display);
          font-size: 42px;
          font-weight: 400;
          line-height: 0.98;
          letter-spacing: 0.01em;
          text-transform: uppercase;
          color: var(--cream);
          text-shadow: 0 3px 5px rgba(0, 0, 0, 0.92), 0 12px 38px rgba(0, 0, 0, 0.85);
          opacity: 0;
        }
        .stack .l2 {
          display: block;
          margin-top: 18px;
          font-family: var(--display);
          font-size: 56px;
          font-weight: 400;
          line-height: 0.96;
          letter-spacing: 0.004em;
          text-transform: uppercase;
          color: var(--ember);
          text-shadow: 0 3px 5px rgba(0, 0, 0, 0.92), 0 12px 44px rgba(255, 106, 31, 0.5);
          opacity: 0;
        }
""",
        "body": """<div class="stack">
          <span class="l1">El mundo se acaba.</span>
          <span class="l2">Yo termino el café.</span>
        </div>""",
        "timeline": """        tl.fromTo(
          "#tc4-l1",
          { opacity: 0, y: 26 },
          { opacity: 1, y: 0, duration: 0.55, ease: "power3.out" },
          0
        );
        tl.fromTo(
          "#tc4-l2",
          { opacity: 0, y: 30 },
          { opacity: 1, y: 0, duration: 0.6, ease: "power4.out" },
          2.2
        );""",
    },
]


# The meteor beat (sc3_peak) carries NO title card: the image plus the music
# swell is stronger than a card, and the narration says the line in its own
# words. The closing beat is a single two-line card, cream line then ember
# line, so the punchline is one gesture instead of two.
CARDS = [c for c in CARDS if c["id"] in {"tc1", "tc2", "tc4"}]


def build_card(card):
    cid = card["id"]
    ids = []
    if cid == "tc1":
        ids = ['id="tc1-stamp"', 'id="tc1-rule"']
    elif cid == "tc2":
        ids = ['id="tc2-l1"', 'id="tc2-l2"']
    elif cid == "tc4":
        ids = ['id="tc4-l1"', 'id="tc4-l2"']
    else:
        ids = []

    body = card["body"]
    for attr in ids:
        cls = attr.split('"')[1]
        # attach the id to the matching class in the markup
        suffix = cls.split("-")[-1]
        marker = {
            "stamp": 'class="stamp"',
            "rule": 'class="rule"',
            "l1": 'class="l1"',
            "l2": 'class="l2"',
        }[suffix]
        body = body.replace(marker, f'{attr} {marker}', 1)

    return f"""<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
  </head>
  <body>
    <template>
      <style>
{PALETTE}
        #root {{
          position: absolute;
          inset: 0;
          width: 720px;
          height: 1280px;
          overflow: hidden;
        }}
{card["css"]}
      </style>

      <div id="root" data-composition-id="{cid}" data-width="720" data-height="1280">
        {body}
      </div>

      <script>
        window.__timelines = window.__timelines || {{}};
        const tl = gsap.timeline({{ paused: true }});
{card["timeline"]}
        window.__timelines["{cid}"] = tl;
        tl.seek(0);
      </script>
    </template>
  </body>
</html>
"""


for card in CARDS:
    path = COMPS / f"{card['id']}.html"
    path.write_text(build_card(card), encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")

# --- host ------------------------------------------------------------------
slots = []
for card in CARDS:
    cid = card["id"]
    slots.append(f"""      <div
        id="{cid}-slot"
        data-composition-id="{cid}"
        data-composition-src="compositions/{cid}.html"
        data-start="{card['start']}"
        data-duration="{card['duration']}"
        data-track-index="1"
        data-width="720"
        data-height="1280"
      ></div>""")

videos = [
    ("beat1", 0, 1.8),
    ("beat2", 1.8, 2.4),
    ("beat3", 4.2, 5.7),
    ("beat4", 9.9, 3.0),
    ("beat5", 12.9, 6.1),
]
video_html = []
for vid, start, dur in videos:
    video_html.append(f"""      <video
        id="{vid}"
        class="clip"
        src="assets/{vid}.mp4"
        data-start="{start}"
        data-duration="{dur}"
        data-track-index="0"
        muted
        playsinline
      ></video>""")

host = f"""<!doctype html>
<html lang="es" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=720, height=1280" />
    {GOOGLE_FONTS}
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      :root {{
        --cream: #f6ead6;
        --ember: #ff6a1f;
      }}
      * {{
        margin: 0;
        padding: 0;
        box-sizing: border-box;
      }}
      html,
      body {{
        margin: 0;
        width: 720px;
        height: 1280px;
        overflow: hidden;
        background: #08050a;
      }}
      #root {{
        position: relative;
        width: 720px;
        height: 1280px;
        overflow: hidden;
        background: #08050a;
      }}
      .clip {{
        position: absolute;
        inset: 0;
      }}
      video.clip {{
        width: 100%;
        height: 100%;
        object-fit: cover;
      }}
      #flash {{
        background: #fff4e2;
        opacity: 0;
        pointer-events: none;
      }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="cafe-endgame"
      data-start="0"
      data-duration="19"
      data-width="720"
      data-height="1280"
    >
{chr(10).join(video_html)}

{chr(10).join(slots)}

      <div id="flash" class="clip" data-start="9.9" data-duration="0.28" data-track-index="2"></div>

      <!-- The pre-mixed 19s audio bed: 4 narration sections + music, ducked and
           normalized to -14 LUFS. A direct root child, muted video, audio here. -->
      <audio
        id="mix"
        src="assets/mix_final.wav"
        data-start="0"
        data-duration="19"
        data-track-index="10"
        data-volume="1"
      ></audio>
    </div>

    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});

      /* The impact flash: a full-bleed child, never the composition root. */
      tl.fromTo(
        "#flash",
        {{ opacity: 0 }},
        {{ opacity: 0.92, duration: 0.05, ease: "none" }},
        9.92
      );
      tl.to("#flash", {{ opacity: 0, duration: 0.22, ease: "power2.out" }}, 9.97);

      window.__timelines["cafe-endgame"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""

(HF / "index.html").write_text(host, encoding="utf-8")
print(f"wrote {(HF / 'index.html').relative_to(ROOT)}")
