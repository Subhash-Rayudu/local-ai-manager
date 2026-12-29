# Local model evaluation

The evaluator runs the same task suite against a configurable candidate matrix through the loopback LocalAI API. It does not call a cloud model or an LLM judge. Reports include each prompt and response, generation settings, automatic-check results, token counts, elapsed time, and llama.cpp token-throughput timings.

## Run the starter comparison

After installing or updating the manager, run:

```sh
"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval
```

By default this compares the candidates in `~/Library/Application Support/LocalAI/evals/matrix.json` against `suite.json`. The source templates are `evals/matrix.example.json` and `evals/suite.example.json`. The installer copies them only when the corresponding live file does not exist, so your edits survive future installs.

The starter matrix compares the five installed profiles, Qwen3.5 general with thinking off/on, and Qwen2.5-Coder at two temperatures. The suite includes exact instruction following, arithmetic, strict JSON, a manually reviewed coding task, and a harmless tool-call request. Tool calls are recorded for evaluation but are never executed.

Useful options:

```sh
"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval --candidate qwen-code-deterministic --candidate qwen-general-no-thinking
"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval --case coding-merge-intervals --rate
"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval --repeat 3 --output "$HOME/Desktop/model-eval.json"
"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval --matrix ./my-matrix.json --suite ./my-suite.json
```

Use `"$HOME/Library/Application Support/LocalAI/bin/local-ai" eval --help` for all filters. `--rate` prompts for an optional human rating from 1–5 and a note after each response; without it, subjective cases remain marked for manual review. Repeat runs when comparing close results. Deterministic settings help, but hardware load and model output can still vary.

## Customize a comparison

Each matrix candidate has a unique display ID, a configured LocalAI profile, and optional generation overrides:

```json
{
  "candidates": [
    {
      "id": "coder-temperature-zero",
      "profile": "qwen-code",
      "options": {
        "temperature": 0.0,
        "max_tokens": 256,
        "seed": 42,
        "chat_template_kwargs": {
          "enable_thinking": false
        }
      }
    }
  ]
}
```

Candidate options can be compared on the same profile. Profile defaults are overlaid by suite-wide defaults, candidate options, and case-specific options in that order, so a case can override the candidate. Supported request options include temperature, top-p/top-k/min-p, max tokens, seed, repeat penalty, chat-template kwargs, response format, stop sequences, and function-tool definitions.

Each suite case has a stable ID, prompt, optional system message, optional request options, and an optional check. Check types are `exact`, `contains`, `regex`, `json_equals`, and `tool_call`; omit a check or use `manual` for tasks that need human judgment. Tool-call checks inspect the requested function and arguments without running the tool.

The report includes the service's configured thread count and context size. These are service-level settings, not per-candidate overrides: change them in `config.json`, run `local-ai apply`, and start a separate eval report to compare them. Model-load time is recorded separately from completion timings. Only one model remains loaded at a time.

## Reports and interpretation

Reports are written under `~/Library/Application Support/LocalAI/evals/` with user-only file permissions. An explicit `--output` path must not already exist. Reports contain prompts and generated output, so use only evaluation material you are comfortable storing locally.

The summary shows automatic pass rate, median generation tokens/second, mean human rating, and errors for each candidate. Automatic checks measure narrow properties; they do not prove general correctness. Review the saved outputs, especially code and agent behavior. Use executable tests for code you plan to apply, and do not treat publisher benchmarks or a single local run as a quality guarantee.
