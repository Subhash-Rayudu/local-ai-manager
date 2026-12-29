# Security policy

## Scope

This project manages local inference through llama.cpp. It handles model paths, a local HTTP API, macOS launch services, and optional coding-agent clients.

## Security invariants

- Bind the inference API to loopback (`127.0.0.1`) only.
- Force llama.cpp offline mode; model downloads and updates must remain separate, explicit operator actions.
- Keep only one model loaded by default on this 32 GB laptop.
- Do not enable llama.cpp host-side built-in tools or MCP proxy in the inference server.
- Keep model paths within the configured models directory.
- Keep user config, logs, model weights, and generated app bundles out of source control.
- Preserve interactive approval for coding-agent operations.
- Keep optional web access disabled by default; when enabled, expose only read-only search and public-page extraction through a separate MCP process.

## Reporting

For private reports, contact the repository owner directly. Do not include private prompts, credentials, or model content in public issue reports.

## Known boundaries

Offline inference does not block unrelated applications from using the network. The optional web MCP sends search terms to DuckDuckGo and sends page requests to the selected public websites; do not include private prompts, credentials, or project content. Its page reader blocks non-public IP destinations, limits response size, follows only a few redirects, removes script/style text, and never executes page scripts, but fetched text is still untrusted and may contain prompt injection. In the embedded chat, MCP remains off until enabled in the UI; Continue MCP runs in Agent mode under Continue's tool approval flow.

The user-level LaunchAgent does not harden the whole machine, restore SIP, configure the firewall, or sandbox VS Code's own approved tools.
