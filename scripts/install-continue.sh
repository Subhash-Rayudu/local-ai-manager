#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
DESTINATION="$HOME/.continue/config.yaml"
LOCAL_CONFIG="$HOME/Library/Application Support/LocalAI/config.json"

"$ROOT/scripts/install-vscode-settings.py"

if [ -e "$DESTINATION" ]; then
	printf 'Preserving existing Continue config: %s\n' "$DESTINATION"
	printf 'Regenerate all model/task choices with: local-ai sync-continue\n'
	printf 'The current config will be backed up before it is replaced.\n'
	exit 0
fi

if [ ! -f "$LOCAL_CONFIG" ]; then
	LOCAL_CONFIG="$ROOT/config.example.json"
fi

PYTHONPATH="$ROOT/src" python3 -m local_ai_manager \
	--config "$LOCAL_CONFIG" sync-continue --output "$DESTINATION"
