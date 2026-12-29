# Contributing

## Development setup

The manager uses Python's standard library. Python 3.9 or newer is required.

```sh
git clone <your-repository-url>
cd local-ai-manager
./scripts/check.sh
```

The development CLI can be run without installing a package:

```sh
PYTHONPATH=src python3 -m local_ai_manager --help
./bin/local-ai doctor
```

To install the working tree into the current user's local runtime:

```sh
./scripts/install.sh
```

The installer deliberately preserves `~/Library/Application Support/LocalAI/config.json` and model weights.

## Change expectations

- Keep all inference requests and model files local. Do not introduce cloud fallbacks, external telemetry, or remote prompt logging.
- Keep the API bound to `127.0.0.1`; do not expose the UI/API to a LAN or internet.
- Treat host tools and MCP commands as privileged. The current server disables built-in host tools; Continue keeps interactive approval for its own tools.
- Validate user configuration and report actionable failures; avoid silent defaults for invalid input.
- Add focused `unittest` cases for behavior changes and run `./scripts/check.sh`.
- Update `README.md` or `docs/` when changing operator-visible behavior.

## Licensing

No project license has been selected yet. This repository contains original manager code and does not include third-party llama.cpp or model sources/weights. Select a project license before publishing or accepting external contributions.
