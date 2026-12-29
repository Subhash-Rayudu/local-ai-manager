# Operations

## Runtime locations

- User configuration: `~/Library/Application Support/LocalAI/config.json`
- Model weights: `~/Library/Application Support/LocalAI/models/`
- Installed Python package: `~/Library/Application Support/LocalAI/lib/local_ai_manager/`
- Installed command: `~/Library/Application Support/LocalAI/bin/local-ai`
- LaunchAgent: `~/Library/LaunchAgents/com.localai.llama.plist`
- Logs: `~/Library/Logs/LocalAI/`
- VS Code Continue configuration: `~/.continue/config.yaml`

## Control commands

```sh
"$HOME/Library/Application Support/LocalAI/bin/local-ai" status
"$HOME/Library/Application Support/LocalAI/bin/local-ai" start
"$HOME/Library/Application Support/LocalAI/bin/local-ai" stop
"$HOME/Library/Application Support/LocalAI/bin/local-ai" restart
"$HOME/Library/Application Support/LocalAI/bin/local-ai" models
"$HOME/Library/Application Support/LocalAI/bin/local-ai" profiles
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use qwen-general
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use qwen-code
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use qwen-strong
"$HOME/Library/Application Support/LocalAI/bin/local-ai" sync-continue
"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use qwen-fast
"$HOME/Library/Application Support/LocalAI/bin/local-ai" use nemotron-agent
"$HOME/Library/Application Support/LocalAI/bin/local-ai" unload
"$HOME/Library/Application Support/LocalAI/bin/local-ai" ask qwen-general "Summarize this idea"
"$HOME/Library/Application Support/LocalAI/bin/local-ai" test qwen-general
"$HOME/Library/Application Support/LocalAI/bin/local-ai" logs --follow
"$HOME/Library/Application Support/LocalAI/bin/local-ai" doctor
```

The API is at `http://127.0.0.1:1234`; the built-in chat UI is opened with the `open` command.

## Model evaluation

Run `local-ai eval` to compare models and generation settings using the installed matrix and suite. Use `--candidate`, `--case`, `--repeat`, and `--rate` to narrow or deepen a run. Results and generated outputs are saved locally with user-only permissions. The evaluation runner uses no cloud judge; see [Local model evaluation](EVALUATION.md) for matrix editing, score interpretation, and privacy details.

## Optional internet research

The inference API stays in `offline: true` mode. For current information, `scripts/install-web-tools.sh` installs a separate local MCP process with two read-only tools: web search through DuckDuckGo and text extraction from public HTTPS pages. It enables the manager's `web_access` capability and installs a Continue MCP entry under `~/.continue/mcpServers/`; Continue exposes MCP only in Agent mode. The script also refreshes the installed manager before applying the service configuration.

The embedded chat does not expose MCP by default. To use it after installation, turn on **Settings → Enable MCP and browser tools** in Llama Chat. This is intentionally opt-in. The MCP server sends only the query selected for `web_search` to DuckDuckGo; `web_fetch` makes a request to the selected website and exposes your public IP to that site. Neither tool can read local files or execute page scripts. Search only with non-sensitive terms; never submit private prompts, source code, credentials, or project context. Retrieved pages are untrusted and may contain prompt-injection text; check cited sources independently.

DuckDuckGo may rate-limit automated searches. Such errors are surfaced to the client; page fetching remains available for a known public URL. A different search provider may require its own API key and will likewise receive the search query.

To disable web tools in the embedded service, set `"web_access": false` in the manager config and run `local-ai apply`. To disable them in Continue, remove `~/.continue/mcpServers/local-ai-web.yaml` or disable that server in Continue. Disabling web tools does not affect local model inference.

## Configuration changes

Edit `config.json`, then apply with:

```sh
"$HOME/Library/Application Support/LocalAI/bin/local-ai" apply
```

The config validator rejects non-loopback hosts, online mode, more than one simultaneously loaded model, absolute model paths, and paths that escape the model directory. Run `doctor` to check binaries and model files.

The installed `model-presets.ini` sets bounded output limits for the Qwen and Nemotron profiles. Change these profile settings in the source `config/model-presets.ini`, then rerun `scripts/install.sh` and `local-ai apply`. These are generation defaults; clients that explicitly request a different output length may override them.

The chat UI and Continue model picker expose all registered profiles. Continue lists each profile for chat, edit, apply, autocomplete, and Agent/tool-use experimentation. Add a profile to `~/Library/Application Support/LocalAI/config.json`, run `local-ai apply` to register it with the API, then run `local-ai sync-continue`; this regenerates `~/.continue/config.yaml` and preserves the previous file as a timestamped backup. Tool calling and autocomplete are not guaranteed for every model. The same localhost API serves all profiles, and the service loads at most one model at a time.

On this Intel CPU-only Mac, matched local API runs measured about 15.4 tokens/s for Qwen3.5-2B and 19.5 tokens/s for Qwen2.5-Coder with ~600 prompt tokens and 128 generated tokens. Use `qwen-fast` when speed matters more than answer quality; 30–40+ tokens/s is not reliable for the stronger models here.

The embedded chat also receives a concise technical system message, including the standard LLM meaning of MoE. This UI default is applied on first visit. Existing browser preferences are preserved; to use the updated instruction on an existing installation, set it in **Settings → System message**. This changes browser-side prompt context only; prompts remain on the local server.

If a model's active chat still behaves as though its old output limit is in effect, start a new conversation or reset the local chat UI's generation settings to the server defaults.

## Source development

Edit source in the checkout, run `scripts/check.sh`, and deploy with `scripts/install.sh`. The installer copies the Python package and CLI, rebuilds the AppleScript application, and leaves model weights and live user config untouched.

Clone this project with `git clone --recurse-submodules` to include the pinned llama.cpp source. `scripts/build-llama.sh` verifies the pin before building; add `--with-chat-ui` to opt into CMake downloading embedded UI assets from Hugging Face. Model weights are not in Git; run `scripts/download-models.sh` to fetch all five configured profiles from Hugging Face and verify manifest sizes and SHA-256 hashes. Pass profile IDs to download a subset, and remove skipped profiles from the live config before applying it. `scripts/install-continue.sh` installs generated Continue choices only when no user config exists; `local-ai sync-continue` refreshes the choices later while backing up the previous file.

## Maintenance notes

- Upgrading llama.cpp is a separate build/update task. After updating it, run `doctor`, switch/load each required model, and verify chat/tool-call behavior.
- Re-test generation speed on AC at both short and realistic context lengths after changing runtime flags or models.
- Check free disk before adding models; do not commit model weights or logs to this repository.
- A user LaunchAgent starts after login, not before login. AC-only `caffeinate -s` prevents system sleep while the service is running; it does not provide power-loss recovery.
