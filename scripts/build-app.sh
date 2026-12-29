#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
OUTPUT="${1:-$ROOT/build/Local AI Manager.app}"
OUTPUT_DIR="$(dirname -- "$OUTPUT")"
mkdir -p "$OUTPUT_DIR"
TMP_DIR="$(mktemp -d "$OUTPUT_DIR/.local-ai-manager-build.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT HUP INT TERM

osacompile -o "$TMP_DIR/Local AI Manager.app" "$ROOT/src/LocalAIManager.applescript"
plutil -lint "$TMP_DIR/Local AI Manager.app/Contents/Info.plist"

if [ -e "$OUTPUT" ]; then
	BACKUP="${OUTPUT}.backup.$(date +%Y%m%d%H%M%S)"
	mv "$OUTPUT" "$BACKUP"
	if ! mv "$TMP_DIR/Local AI Manager.app" "$OUTPUT"; then
		mv "$BACKUP" "$OUTPUT"
		exit 1
	fi
	printf 'Previous app bundle backed up to: %s\n' "$BACKUP"
else
	mv "$TMP_DIR/Local AI Manager.app" "$OUTPUT"
fi

printf 'Built: %s\n' "$OUTPUT"
