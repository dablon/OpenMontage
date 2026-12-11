"""Generic CLI wrapper for OpenMontage registry tools.

Usage:
    python scripts/call_tool.py <tool_name> '<json_params>'

Loads the tool from the registry, calls .execute(params) and prints the
ToolResult as JSON on stdout. Mirrors scripts/wan22_render.py: the agent
drives the pipeline through tools, this is just the transport.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.tool_registry import registry  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(json.dumps({"success": False, "error": "usage: call_tool.py <tool_name> [json_params]"}))
        return 2

    tool_name = sys.argv[1]
    params = {}
    if len(sys.argv) > 2 and sys.argv[2].strip():
        try:
            params = json.loads(sys.argv[2])
        except json.JSONDecodeError as exc:
            print(json.dumps({"success": False, "error": f"bad json params: {exc}"}))
            return 2

    registry.discover()
    tool = registry._tools.get(tool_name)
    if tool is None:
        print(json.dumps({"success": False, "error": f"tool not found: {tool_name}"}))
        return 2

    result = tool.execute(params)
    payload = {
        "success": bool(getattr(result, "success", False)),
        "tool": tool_name,
        "data": getattr(result, "data", None),
        "error": getattr(result, "error", None),
    }
    print(json.dumps(payload, indent=2, default=str))
    return 0 if payload["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
