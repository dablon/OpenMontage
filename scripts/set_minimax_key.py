"""Write MINIMAX_API_KEY into .env without echoing the secret to stdout."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(ROOT, ".env")
KEY = sys.argv[1]

if not os.path.exists(ENV_PATH):
    raise SystemExit(".env not found")

with open(ENV_PATH, encoding="utf-8") as fh:
    lines = fh.read().splitlines()

pattern = re.compile(r"^\s*MINIMAX_API_KEY\s*=")
updated = []
found = False
for line in lines:
    if pattern.match(line):
        updated.append(f"MINIMAX_API_KEY={KEY}")
        found = True
    else:
        updated.append(line)

if not found:
    updated.append(f"MINIMAX_API_KEY={KEY}")

with open(ENV_PATH, "w", encoding="utf-8") as fh:
    fh.write("\n".join(updated) + "\n")

# Verify without printing the value.
with open(ENV_PATH, encoding="utf-8") as fh:
    for line in fh:
        if line.startswith("MINIMAX_API_KEY="):
            value = line.split("=", 1)[1].strip()
            print(f"MINIMAX_API_KEY written: length={len(value)} prefix={value[:7]}...")
