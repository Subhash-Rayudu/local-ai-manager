#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
SUPPORT="$HOME/Library/Application Support/LocalAI"
VENV="$SUPPORT/web-venv"
CONTINUE_MCP="$HOME/.continue/mcpServers/local-ai-web.yaml"

"$ROOT/scripts/install.sh"

if [ ! -x "$VENV/bin/python" ]; then
	python3 -m venv "$VENV"
fi

"$VENV/bin/python" -m pip install "$ROOT[web]"

python3 - "$CONTINUE_MCP" "$VENV/bin/python" <<'PY'
import json
import shutil
import sys
import time
from pathlib import Path

destination = Path(sys.argv[1])
python = json.dumps(sys.argv[2])
destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
if destination.exists():
    backup = destination.with_name(f"{destination.name}.backup.{int(time.time())}")
    shutil.copy2(destination, backup)
text = (
    "name: Local Web Research\n"
    "version: 0.0.1\n"
    "schema: v1\n"
    "mcpServers:\n"
    "  - name: Local Web Research\n"
    f"    command: {python}\n"
    "    args: [\"-m\", \"local_ai_manager.web_mcp\"]\n"
)
temporary = destination.with_suffix(".yaml.tmp")
temporary.write_text(text, encoding="utf-8")
temporary.chmod(0o600)
temporary.replace(destination)
PY

python3 - "$SUPPORT/config.json" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
config = json.loads(path.read_text(encoding="utf-8"))
config["web_access"] = True
temporary = path.with_suffix(".json.tmp")
temporary.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
temporary.chmod(0o600)
temporary.replace(path)
PY

"$SUPPORT/bin/local-ai" apply
printf 'Web research tools installed. Search terms and fetched-page requests leave this Mac; local inference stays offline.\n'
printf 'Continue exposes the tools in Agent mode. In the embedded chat, enable MCP in Settings when you want web access.\n'
