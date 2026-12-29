# Model profiles and measured performance

## Recommended local profile set

| Profile ID | Model | Quantization | Intended use | Local model path |
|---|---|---|---|---|
| `qwen-general` | Qwen3.5-2B | Q4_K_M | Default chat, short reasoning, summaries, and local web-research synthesis | `models/qwen-general/Qwen3.5-2B-Q4_K_M.gguf` |
| `qwen-code` | Qwen2.5-Coder-1.5B-Instruct | Q4_K_M | Code explanations and focused edits in an IDE | `models/qwen-code/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` |
| `qwen-strong` | Qwen3.5-4B | Q4_K_M | Slower, higher-capacity option for difficult reasoning and code tasks | `models/qwen-strong/Qwen3.5-4B-Q4_K_M.gguf` |
| `nemotron-agent` | NVIDIA Nemotron-3.5-Bolt-E2B | Q4_K_M | Optional structured tool-use/agent tasks through a consenting local client | `models/nemotron-agent/Nemotron-3.5-Bolt-E2B-Q4_K_M.gguf` |
| `qwen-fast` | Qwen3.5-0.8B | Q4_0 | Fast, short answers where quality is not critical | `models/qwen-fast/Qwen3.5-0.8B-Q4_0.gguf` |

Weights are not in Git. The machine's live weights are under `~/Library/Application Support/LocalAI/models`. `models/manifest.json` records upstream download URLs, exact byte sizes, SHA-256 digests, and license notes; `scripts/download-models.sh` is an explicit opt-in downloader that resumes interrupted transfers and verifies size and digest before placing them. Follow each publisher's license before use or redistribution. Nemotron Bolt is under OpenMDW-1.1 terms; its Gemma base does not replace the governing model terms.

### Why these models

- **Qwen3.5-2B is the default recommendation.** Its [official model card](https://huggingface.co/Qwen/Qwen3.5-2B) reports 55.3 MMLU-Pro in non-thinking mode versus 29.7 for Qwen3.5-0.8B, and 43.6 BFCL-v4 / 48.8 TAU2-Bench in thinking-mode agent evaluations. These are publisher-reported evaluations, not tests on this Mac. The 2B model is a hybrid architecture with sparse MoE and ships as a 1.28 GB Q4_K_M GGUF under Apache-2.0 base-model terms.
- **Qwen3.5-4B is an optional higher-capacity option, not the default.** The [official model card](https://huggingface.co/Qwen/Qwen3.5-4B) reports stronger reasoning/coding and agent benchmark scores than its smaller variants within its own test suite. Its Q4_K_M GGUF is 2.74 GB under Apache-2.0 base-model terms. On this CPU-only Mac it generated at 6.43 tokens/s with a 776-token prompt and 128 generated tokens; keep it only for tasks where quality matters more than latency.
- **Qwen2.5-Coder-1.5B is a deliberately small coding specialist.** The [publisher's model-family report](https://qwenlm.github.io/blog/qwen2.5-coder-family/) describes a 1.54B model with 32K model context and Apache-2.0 terms; its official Q4_K_M GGUF is 1.12 GB. It is an older coding release, so local IDE evaluation matters more than the name or benchmark claims.
- **Nemotron remains optional rather than the default.** It is the strongest already-tested tool-call candidate here, but takes about 4.1 GB and measured about 11.9 tokens/s on this CPU. Use it when its tool-use behavior is worth the latency.
- **Quantization is an intentional trade-off.** Q4_K_M cuts the two new model files to roughly 1.2 GB and 1.0 GiB respectively while retaining a useful quality margin; actual quality and speed need local testing. MoE reduces the parameters evaluated per token, not the need to keep expert weights available, so very large-total-parameter MoE models are not a free fit for a 32 GB CPU-only laptop.

The 2B and 1.5B profiles are not substitutes for frontier cloud agents on large, multi-file engineering tasks. Use focused prompts, provide only relevant code context, and review edits. The service context remains 4K even though the coder checkpoint supports more; increasing it raises prompt-processing cost and memory pressure.

### Other candidates considered

- [SmolLM3-3B](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) is Apache-2.0 and has an approximately 1.9 GB Q4_K_M GGUF, but is larger than Qwen3.5-2B. Its publisher reports capable small-model results; benchmark suites and settings differ, so scores are not directly comparable.
- Qwen2.5-Coder-3B has a 2.10 GB Q4_K_M GGUF but is distributed under Qwen Research terms rather than Apache-2.0. The installed 1.5B coder keeps the package smaller and uses the clearer Apache license.
- FunctionGemma-270M is narrowly tuned for function calling and uses Gemma terms; it is not a general conversational/coding model, so it would add another profile without replacing these roles.
- Large-total-parameter MoE models were excluded even when their active-parameter count appears small: quantization reduces weight storage, but all expert weights still need to be resident or repeatedly paged. On this CPU-only laptop, that is a poor speed/memory trade for a local assistant.

The installed Qwen3.5 GGUFs are text-only: their separate vision projectors were not downloaded, so these profiles cannot analyze images. Vision can be added as a separately measured profile later.

## Choosing and switching models

- In the embedded chat, select `qwen-general`, `qwen-code`, `qwen-strong`, `nemotron-agent`, or `qwen-fast` from the model selector. Each conversation uses the selected profile.
- In Continue, every configured profile is listed for `chat`, `edit`, `apply`, and `autocomplete`, and tool use is enabled for experimental Agent-mode comparisons. Pick any model/task combination at runtime; quality, tool calling, and autocomplete behavior are not guaranteed for every combination.
- The runtime keeps only one model loaded at once (`max_loaded_models: 1`). Switching can require unloading the current model and loading another; retaining several GGUFs on disk does not mean they are resident in RAM simultaneously.
- Any IDE that supports an OpenAI-compatible provider can use `http://127.0.0.1:1234/v1` with a profile ID from `/v1/models`. IDE-specific agent/tool approvals still apply.

## Add a model profile

1. Obtain a compatible GGUF through an explicitly approved download process; independently verify its publisher, license, size, and checksum.
2. Store the file below the configured `models_directory`. Give the profile an ID, display name, and a relative file path.
3. Keep `offline: true`, `host: 127.0.0.1`, and `max_loaded_models: 1`.
4. Run `local-ai apply`, `local-ai use <profile-id>`, and `local-ai test <profile-id>`.
5. Check memory pressure, thermal behavior, context length, tool-call handling, and generation speed with both short and realistic prompts.
6. Run `local-ai sync-continue` to expose the new profile in all Continue model/task choices. New profiles inherit `chat`, `edit`, `apply`, `autocomplete`, and experimental `tool_use`; an optional per-profile `continue` object can override `roles`, `capabilities`, `defaultCompletionOptions`, and `extraBodyProperties`. The prior Continue config is retained as a timestamped backup.

The manager rejects absolute model paths and path traversal outside the models directory. Context/tool support and performance are model-specific; a valid GGUF alone does not establish that the model is suitable for agent tasks.

## Hardware and benchmarks from the configured machine

Host: Intel MacBook Pro, Core i7-9750H, 32 GB RAM, Radeon Pro 5500M (4 GB VRAM), macOS 14.8.9. The current llama.cpp build is CPU-only because this installation lacks the Metal compiler. Local benchmarks were run with the CPU backend.

- Qwen3.5-0.8B Q4_0 reached about 31.5 tokens/s in short/empty-prompt `llama-bench` and about 30.6 tokens/s through the API at ~486 prompt tokens.
- With ~3,832 prompt tokens, three persistent-service AC runs generated at 24.42, 24.44, and 24.92 tokens/s. Earlier battery runs at similar context measured 23.9–26.5 tokens/s. AC did not materially improve long-context token generation.
- The new Qwen3.5-2B Q4_K_M generated at 15.43 tokens/s with 595 prompt tokens and 128 generated tokens; Qwen2.5-Coder-1.5B Q4_K_M generated at 19.52 tokens/s with 613 prompt tokens and 128 generated tokens. These were single local API runs on the CPU-only service, not averages.
- Qwen3.5-4B Q4_K_M generated at 6.43 tokens/s with 776 prompt tokens and 128 generated tokens in a single local API run. A short constrained coding spot check produced a non-mutating interval merge implementation, but this is not a broad quality evaluation.
- Nemotron Bolt E2B Q4_K_M measured 11.44 tokens/s (4 threads) and 11.94 tokens/s (6 threads), with a 512-token prompt and 128 generated tokens on AC. A structured tool call was emitted at about 12.7 tokens/s.
- There is no tested profile that combines the best quality with 30–40+ tokens/s on this host. Qwen3.5-0.8B is the speed choice and has lower publisher-reported benchmark scores; larger models are slower, with the 4B result well below 10 tokens/s. The target of 30+ tokens/s is reachable only in some short-context Qwen runs, not reliably near 4K context. 40+ tokens/s was not measured.
- Qwen4-35B-A3B Q2_K was not installed or tested: its weights require about 27.9 GB before runtime, context, macOS, and applications, which is not a safe margin on this 32 GB laptop.
