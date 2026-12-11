"""Runtime capability probe for the cafe-endgame production."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.tool_registry import registry

registry.discover()

print("=== video_generation (what video_selector can route to) ===")
for t in registry.get_by_capability("video_generation"):
    i = t.get_info()
    print(f"  {i['name']:<26} provider={i.get('provider'):<14} status={i.get('status'):<10} runtime={i.get('runtime')}")

print()
print("=== tts ===")
for t in registry.get_by_capability("tts"):
    i = t.get_info()
    print(f"  {i['name']:<26} provider={i.get('provider'):<14} status={i.get('status'):<10} runtime={i.get('runtime')}")

print()
print("=== music_generation ===")
for t in registry.get_by_capability("music_generation"):
    i = t.get_info()
    print(f"  {i['name']:<26} provider={i.get('provider'):<14} status={i.get('status'):<10} runtime={i.get('runtime')}")

print()
print("=== music_search ===")
for t in registry.get_by_capability("music_search"):
    i = t.get_info()
    print(f"  {i['name']:<26} provider={i.get('provider'):<14} status={i.get('status'):<10} runtime={i.get('runtime')}")

print()
print("=== video_post / audio / subtitle ===")
for cap in ("video_post", "audio_processing", "subtitle", "publish"):
    names = [t.get_info()["name"] for t in registry.get_by_capability(cap)]
    print(f"  {cap}: {names}")

print()
print("=== video_compose render engines ===")
info = registry._tools["video_compose"].get_info()
print("  render_engines:", info.get("render_engines"))
print("  remotion_note:", info.get("remotion_note"))
print("  hyperframes_note:", info.get("hyperframes_note"))
