# Architecture

## Runtime flow

1. `bin/local-ai` adds the checkout's `src/` directory to `sys.path` (installed command uses the installed `lib/` package) and enters `local_ai_manager.cli`.
2. `config.py` loads the user's JSON config, expands local paths, and validates loopback-only/offline/one-loaded-model policy and model-path containment.
3. `manager.py` owns user-facing operations: service lifecycle, profile loading, chat completion, status, and quick tests.
4. `api.py` sends JSON requests to the fixed `127.0.0.1` address and surfaces server/transport errors.
5. `launch_agent.py` generates a per-user plist for `llama service run`, enabling offline mode and disabling llama.cpp host tools. Model files are served from a local directory and the router's max-loaded-model setting is one.
6. When `web_access` is explicitly enabled, the launcher adds a separate stdio MCP server with read-only `web_search` and `web_fetch` tools. The inference process stays offline; only a requested tool call makes external HTTP requests.
7. `src/LocalAIManager.applescript` provides a native menu UI that delegates to the same installed command. It does not duplicate model/service logic.
8. Continue is configured separately as an OpenAI-compatible client; its model endpoint connects only to localhost, while optional MCP tools run in Agent mode under Continue's approval flow.
9. The llama.cpp runtime is an upstream Git submodule pinned to `runtime/llama.cpp.commit`; it is built separately from the manager and model weights.

## Configuration and installed state

The source checkout is not the runtime's authority. `config.example.json` is checked in as a template. The live config, model files, installed package, logs, generated LaunchAgent, and compiled `.app` all live under the user's Library or Applications folders. The installer preserves user config and models.

`local-ai apply` consumes the already-saved live config. It stops the old service, validates required runtime/model files while generating a fresh LaunchAgent, and starts the service if `start_at_login` is true. Failures are reported and not converted into successful status.

## Extension points

- Add or change profile metadata in the live config and config example; server model discovery is directory-based.
- Add service lifecycle/API operations in `manager.py`, keeping wire protocol code in `api.py`.
- Keep platform-specific process and LaunchAgent code in `launch_agent.py`.
- Add UI actions to the AppleScript source and route them through the CLI.
- Add offline unit tests in `tests/`; no test needs to contact Hugging Face or send a prompt to a network service.

## Trust boundaries

The inference API listens on loopback and runs offline. Its built-in shell/file tools and MCP CORS proxy are disabled. Optional web MCP tools are separate, read-only processes: search terms go to DuckDuckGo, and page requests go to public websites. They cannot read local files or execute fetched scripts. Their results are untrusted; search providers and websites can rate-limit requests, log queries, and see the public IP. The model router can still be controlled by local clients; local users/processes are trusted. Continue's tools run with the VS Code user's permissions and depend on Continue's approval behavior; this is not a sandbox.
