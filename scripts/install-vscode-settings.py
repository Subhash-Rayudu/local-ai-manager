#!/usr/bin/env python3
"""Merge privacy settings into the user's VS Code settings without losing others."""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SETTINGS_FILE = ROOT / "config/vscode-settings.local.json"
DESTINATION = Path.home() / "Library/Application Support/Code/User/settings.json"


def main():
    updates = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    if DESTINATION.exists():
        try:
            settings = json.loads(DESTINATION.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise SystemExit(f"Cannot safely parse existing VS Code settings; left untouched: {error}")
        if not isinstance(settings, dict):
            raise SystemExit("Existing VS Code settings must contain a JSON object; left untouched.")
        backup = DESTINATION.with_suffix(
            DESTINATION.suffix + ".backup." + datetime.now().strftime("%Y%m%d%H%M%S%f")
        )
        backup.write_bytes(DESTINATION.read_bytes())
        backup.chmod(0o600)
    else:
        DESTINATION.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        settings = {}
        backup = None

    settings.update(updates)
    fd, temporary_name = tempfile.mkstemp(prefix=".settings.", dir=DESTINATION.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(settings, stream, indent=2)
            stream.write("\n")
        temporary.chmod(0o600)
        temporary.replace(DESTINATION)
    finally:
        temporary.unlink(missing_ok=True)

    if backup is not None:
        print(f"Backed up previous VS Code settings to: {backup}")
    print(f"Applied local-AI privacy settings to: {DESTINATION}")


if __name__ == "__main__":
    main()
