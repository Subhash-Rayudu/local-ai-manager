#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/local-ai-manager-check.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT HUP INT TERM

PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}" python3 -m local_ai_manager --help >/dev/null
PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}" python3 -m unittest discover -s "$ROOT/tests" -v
python3 -m json.tool "$ROOT/config.example.json" >/dev/null
python3 -m json.tool "$ROOT/models/manifest.json" >/dev/null
PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}" python3 - "$ROOT" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
manifest = json.loads((root / "models/manifest.json").read_text(encoding="utf-8"))
for profile in manifest.values():
    if len(profile["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in profile["sha256"]):
        raise SystemExit(f"Invalid SHA-256 digest for {profile['name']}")
    if not profile["url"].startswith("https://huggingface.co/"):
        raise SystemExit(f"Unexpected download host for {profile['name']}")
    if Path(profile["filename"]).is_absolute() or ".." in Path(profile["filename"]).parts:
        raise SystemExit(f"Unsafe destination for {profile['name']}")

example = json.loads((root / "config.example.json").read_text(encoding="utf-8"))
from local_ai_manager.config import DEFAULT_CONFIG_EXAMPLE

if example != DEFAULT_CONFIG_EXAMPLE:
    raise SystemExit("config.example.json differs from package defaults")
PY
python3 -m compileall -q "$ROOT/src" "$ROOT/bin"
python3 -m py_compile "$ROOT/scripts/install-vscode-settings.py"
for shell_script in "$ROOT"/scripts/*.sh; do
	sh -n "$shell_script"
done
if [ "$(uname -s)" = "Darwin" ]; then
	osacompile -o "$TMP_DIR/Local AI Manager.app" "$ROOT/src/LocalAIManager.applescript"
	plutil -lint "$TMP_DIR/Local AI Manager.app/Contents/Info.plist"
fi
printf 'Source and app checks passed.\n'
