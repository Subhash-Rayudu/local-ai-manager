# Local AI Manager

A source-first macOS project for managing private, local llama.cpp inference and a local coding-agent workflow. This repository contains the complete manager source, macOS app source, tests, installation/build scripts, operational documentation, and a pinned llama.cpp Git submodule. It does **not** contain model weights, user prompts, or private configuration.

## What this repository provides

- **Python CLI** for service lifecycle, diagnostics, model-profile switching, local chat requests, logs, and configuration application.
- **Local model evaluation** with configurable model/settings matrices, repeatable task suites, throughput metrics, automatic checks, optional human ratings, and private JSON reports.
- **Local AI Manager.app** with a native macOS menu for the same common controls.
- **LaunchAgent generation** for login startup, localhost-only API binding, offline inference, and AC-only sleep prevention.
- **Five selectable model profiles:** Qwen3.5-2B Q4_K_M for general chat, Qwen3.5-4B Q4_K_M for harder tasks, Qwen2.5-Coder-1.5B Q4_K_M for focused code edits, Qwen3.5-0.8B Q4_0 for quick bounded tasks, and Nemotron Bolt E2B Q4_K_M for local tool-call-capable agent clients.
- **Bounded generation:** the 2B model has a 192-token thinking budget and 768-token output cap; the 4B model has a 256-token thinking budget and 1,024-token cap; the coder model has a 768-token cap; Nemotron keeps its 1,536-token cap.
- **Technical prompt guidance:** the embedded chat defaults to concise answers and recognizes MoE as Mixture of Experts in LLM discussions, reducing acronym drift on small local models.
- **Offline-first runtime controls:** reject non-loopback hosts and cloud mode; keep at most one model loaded; keep llama.cpp's built-in host tools and MCP proxy disabled.
- **Runtime model/task selection in Continue:** every configured model is exposed for chat, edit, apply, autocomplete, and experimental Agent/tool use. The generated `~/.continue/config.yaml` is synchronized from the LocalAI profile registry; Continue retains its own interactive tool approval flow.

These are convenience and privacy boundaries within the local application, not a whole-machine network firewall or a security sandbox. Other software can still use the network. Qwen's measured speed varied by prompt length and context; the measured target and hardware caveats are recorded in [Model profiles and measured performance](docs/MODELS.md).

## Quick start on the configured Mac

The working checkout is `~/Developer/local-ai-manager`; its installed manager/config/models are under `~/Library/Application Support/LocalAI`.

The source checkout contains the exact third-party runtime source as a Git submodule. It is not downloaded implicitly by the app installer. Build it or fetch model weights only by explicitly running the corresponding command:

```sh
cd "$HOME/Developer/local-ai-manager"
git submodule update --init --recursive
./scripts/check.sh
./scripts/build-llama.sh --with-chat-ui
./scripts/download-models.sh
./scripts/install.sh
"$HOME/Library/Application Support/LocalAI/bin/local-ai" apply
"$HOME/Library/Application Support/LocalAI/bin/local-ai" doctor
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use qwen-general
"$HOME/Library/Application Support/LocalAI/bin/local-ai" open
```

`build-llama.sh --with-chat-ui` may download embedded UI assets from Hugging Face; it does not send prompts. Omit the flag for a build without embedded web chat and without build-time UI network access. `download-models.sh` needs internet access to Hugging Face, resumes interrupted downloads, and verifies each file's expected size and SHA-256 before installing it. Prompts and inference requests stay local/offline. With no arguments it downloads all five configured profiles; pass profile IDs to fetch a subset, and remove any skipped profiles from `config.json` before applying the configuration.

Optional: install a profile-generated Continue config only when no Continue config exists:

```sh
./scripts/install-continue.sh
```

It preserves an existing `~/.continue/config.yaml`. After adding or changing a live profile, run `local-ai apply` to register it with the API, then `local-ai sync-continue` to regenerate the IDE model/task choices; the prior Continue config is saved to a timestamped backup. Reload VS Code after syncing. New profiles inherit all generation roles and experimental tool use; a profile's optional `continue` settings can narrow roles/capabilities or tune its IDE defaults.

To add optional web research tools to the embedded chat and Continue:

```sh
./scripts/install-web-tools.sh
```

This installs a local MCP server and search dependency, enables its capability in the manager, and adds a Continue MCP config under `~/.continue/mcpServers/`. Continue MCP tools are available in Agent mode; the embedded chat still requires **Settings → Enable MCP and browser tools**. Search queries go to DuckDuckGo and page fetches go to the requested websites. The inference server remains offline and no cloud LLM is used; do not send private prompts, code, or project content as search terms.

On the already configured Mac, the core control cycle is:

```sh
"$HOME/Library/Application Support/LocalAI/bin/local-ai" status
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use qwen-general
"$HOME/Library/Application Support/LocalAI/bin/local-ai" open
```

To compare model/config combinations when you are ready, run `"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval`; see [Local model evaluation](docs/EVALUATION.md) first for what it measures and how long a full matrix can take.

The chat UI lists registered profile IDs in its model selector. Continue exposes every registered profile in its model picker for chat, edit, apply, autocomplete, and Agent mode, so you can compare model/task combinations at runtime. Tool use and autocomplete are experimental for models that have not been tested for those tasks. Models are switched on demand; the service keeps at most one loaded.

Or launch **Local AI Manager.app** from `~/Applications`. The Open Chat action opens `http://127.0.0.1:1234`.

## Repository map

```text
bin/local-ai                    Checkout-friendly command launcher
src/local_ai_manager/           Complete Python package, including Continue config generation and read-only web MCP tools
src/LocalAIManager.applescript  Editable source for the native macOS app
third_party/llama.cpp/          Pinned upstream runtime source (Git submodule)
tests/                          Offline unit tests (Python standard library)
scripts/check.sh                Tests, syntax checks, and app compilation on macOS
scripts/build-app.sh            Build a standalone .app from the AppleScript source
scripts/build-llama.sh          Build the pinned llama.cpp runtime
scripts/download-models.sh      Explicit downloads with size/SHA-256 verification
scripts/install.sh              Install package/app without overwriting live config/models
scripts/install-continue.sh     Install generated Continue config only if no user config exists
scripts/install-web-tools.sh    Opt into local web search/fetch tools for MCP clients
src/local_ai_manager/evaluation.py Local-only benchmark runner and scoring
evals/                           Starter candidate matrix and task suite
config.example.json             Safe template; never copied over an existing live config
config/continue.example.yaml    Example Continue config generated from default profiles
config/continue-web-mcp.example.yaml Example local web MCP config
config/vscode-settings.local.json VS Code telemetry/autocomplete privacy settings
config/model-presets.ini        Per-model generation budgets and reasoning mode
models/manifest.json            Model source, file, size, hash, and license metadata
docs/OPERATIONS.md              Install, use, update, and troubleshoot
docs/ARCHITECTURE.md            Components and lifecycle
docs/MODELS.md                  Model/license/benchmark notes and selection guidance
docs/EVALUATION.md              Compare local model/task/config combinations
runtime/                         Pinned upstream commit and build notes
CONTRIBUTING.md                 Source workflow and code expectations
SECURITY.md                     Privacy/security invariants and boundaries
.github/workflows/tests.yml     macOS CI for unit checks and app compilation
```

## Develop and extend

Requirements: macOS 14+, Python 3.9+, Git, CMake, and Xcode Command Line Tools to build the pinned runtime. The core Python manager has no third-party runtime dependencies; the optional web MCP installs its search dependency in an isolated virtual environment. The pinned CPU build uses Apple Accelerate; Metal is disabled by default because the tested Intel Mac has no Metal compiler. The build script checks Python's user bin directory for CMake as well as `PATH`.

```sh
cd "$HOME/Developer/local-ai-manager"
./scripts/check.sh
PYTHONPATH=src python3 -m local_ai_manager --help
```

The Python code is organized into `config`, `api`, `launch_agent`, `manager`, and `cli` modules. Add focused tests in `tests/`. The source launcher and package can also be used from a separate checkout. On macOS, compile/test the native app with the standard check script.

To deploy source changes to this Mac:

```sh
./scripts/install.sh
```

This installs the Python package and command, compiles the AppleScript UI, and backs up the replaced app bundle. It preserves model weights and live `config.json`. Runtime configuration changes should be edited in `~/Library/Application Support/LocalAI/config.json`, then applied with the app or `local-ai apply`; run `local-ai sync-continue` to propagate profile changes to Continue.

For model, service, privacy, configuration, troubleshooting, and sleep behavior, see [Operations](docs/OPERATIONS.md). To compare candidate models and settings, see [Local model evaluation](docs/EVALUATION.md). For adding model profiles, see [Model profiles](docs/MODELS.md). For the design, see [Architecture](docs/ARCHITECTURE.md) and [runtime source notes](runtime/README.md).

## Project licensing

No license has been selected for this manager repository yet. The code is currently intended for the owner's local development. Choose a license before publishing it or accepting contributions; model licenses are separate and do not determine the license for this project.
