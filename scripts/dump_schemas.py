"""Compact recursive dump of the artifact schemas this production must satisfy."""
import json
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def walk(node, path, depth, out):
    if depth > 4:
        return
    if not isinstance(node, dict):
        return
    props = node.get("properties") or {}
    req = set(node.get("required") or [])
    for name, sub in props.items():
        p = f"{path}.{name}"
        if isinstance(sub, dict):
            t = sub.get("type", "?")
            enum = sub.get("enum")
            reqmark = "*" if name in req else ""
            out.append(f"{'  '*depth}{p}{reqmark} : {t}" + (f" enum={enum}" if enum else ""))
            if t == "array" and isinstance(sub.get("items"), dict):
                walk(sub["items"], p + "[]", depth + 1, out)
            else:
                walk(sub, p, depth + 1, out)
        elif isinstance(sub, list):
            items = sub.get("items") or {}
            out.append(f"{'  '*depth}{p}{'*' if name in req else ''} : list")
            if isinstance(items, dict):
                walk(items, p + "[]", depth + 1, out)
        else:
            out.append(f"{'  '*depth}{p}{'*' if name in req else ''} : {sub}")


targets = sys.argv[1:] or [
    "research_brief", "proposal_packet", "decision_log", "script",
    "scene_plan", "asset_manifest", "edit_decisions", "render_report", "final_review",
]

for name in targets:
    path = f"schemas/artifacts/{name}.schema.json"
    if not os.path.exists(path):
        continue
    s = json.load(open(path, encoding="utf-8"))
    out = [f"===== {name}.schema.json ====="]
    walk(s, name, 0, out)
    print("\n".join(out))
    print()
