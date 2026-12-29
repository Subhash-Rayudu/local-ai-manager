#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
SUPPORT="$HOME/Library/Application Support/LocalAI"
APP_TARGET="$HOME/Applications/Local AI Manager.app"

mkdir -m 700 -p "$SUPPORT/bin" "$SUPPORT/lib" "$SUPPORT/models" "$SUPPORT/evals" "$HOME/Applications"
install -m 700 "$ROOT/bin/local-ai" "$SUPPORT/bin/local-ai"
rm -rf "$SUPPORT/lib/local_ai_manager"
cp -R "$ROOT/src/local_ai_manager" "$SUPPORT/lib/local_ai_manager"
find "$SUPPORT/lib/local_ai_manager" -type d -exec chmod 700 {} \;
find "$SUPPORT/lib/local_ai_manager" -type f -exec chmod 600 {} \;
install -m 600 "$ROOT/src/LocalAIManager.applescript" "$SUPPORT/LocalAIManager.applescript"
install -m 600 "$ROOT/config/model-presets.ini" "$SUPPORT/model-presets.ini"
install -m 644 "$ROOT/README.md" "$SUPPORT/README.md"
install -m 644 "$ROOT/docs/OPERATIONS.md" "$SUPPORT/OPERATIONS.md"
install -m 644 "$ROOT/docs/MODELS.md" "$SUPPORT/MODELS.md"
install -m 644 "$ROOT/docs/EVALUATION.md" "$SUPPORT/EVALUATION.md"
install -m 644 "$ROOT/docs/ARCHITECTURE.md" "$SUPPORT/ARCHITECTURE.md"
if [ ! -e "$SUPPORT/config.json" ]; then
	install -m 600 "$ROOT/config.example.json" "$SUPPORT/config.json"
fi
if [ ! -e "$SUPPORT/evals/matrix.json" ]; then
	install -m 600 "$ROOT/evals/matrix.example.json" "$SUPPORT/evals/matrix.json"
fi
if [ ! -e "$SUPPORT/evals/suite.json" ]; then
	install -m 600 "$ROOT/evals/suite.example.json" "$SUPPORT/evals/suite.json"
fi

"$ROOT/scripts/check.sh"
"$ROOT/scripts/build-app.sh" "$APP_TARGET"
printf 'Installed Local AI Manager. Existing model files and live config were preserved.\n'
printf 'Use scripts/build-llama.sh to build pinned runtime source and scripts/download-models.sh to explicitly download/verify weights.\n'
