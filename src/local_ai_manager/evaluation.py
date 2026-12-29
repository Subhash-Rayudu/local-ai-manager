"""Local model evaluation with reproducible candidate and task matrices."""

import copy
import json
import re
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from . import manager
from .api import request_json
from .config import SUPPORT_DIR
from .errors import LocalAIError
from . import launch_agent


EVALS_DIR = SUPPORT_DIR / "evals"
DEFAULT_MATRIX_PATH = EVALS_DIR / "matrix.json"
DEFAULT_SUITE_PATH = EVALS_DIR / "suite.json"
ALLOWED_OPTIONS = frozenset(
    {
        "temperature",
        "top_p",
        "top_k",
        "min_p",
        "max_tokens",
        "seed",
        "repeat_penalty",
        "chat_template_kwargs",
        "tools",
        "tool_choice",
        "response_format",
        "stop",
    }
)


def load_json(path, description):
    try:
        return json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LocalAIError(f"Cannot read {description} {path}: {error}") from error


def validate_matrix(matrix, config):
    if not isinstance(matrix, dict) or not isinstance(matrix.get("candidates"), list):
        raise LocalAIError("Eval matrix must contain a candidates list.")
    if not matrix["candidates"]:
        raise LocalAIError("Eval matrix must contain at least one candidate.")
    seen = set()
    for candidate in matrix["candidates"]:
        if not isinstance(candidate, dict):
            raise LocalAIError("Each eval candidate must be an object.")
        candidate_id = candidate.get("id")
        profile_id = candidate.get("profile")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            raise LocalAIError("Each eval candidate requires a non-empty id.")
        if not isinstance(profile_id, str) or not profile_id:
            raise LocalAIError(f"Eval candidate {candidate_id!r} requires a profile id.")
        if candidate_id in seen:
            raise LocalAIError(f"Duplicate eval candidate id: {candidate_id}")
        seen.add(candidate_id)
        if profile_id not in config["profiles"]:
            raise LocalAIError(f"Eval candidate {candidate_id!r} uses unknown profile {profile_id!r}.")
        _validate_options(candidate.get("options", {}), f"candidate {candidate_id!r}")


def validate_suite(suite):
    if not isinstance(suite, dict) or not isinstance(suite.get("cases"), list):
        raise LocalAIError("Eval suite must contain a cases list.")
    if not suite["cases"]:
        raise LocalAIError("Eval suite must contain at least one case.")
    _validate_options(suite.get("defaults", {}), "suite defaults")
    seen = set()
    for case in suite["cases"]:
        if not isinstance(case, dict):
            raise LocalAIError("Each eval case must be an object.")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise LocalAIError("Each eval case requires a non-empty id.")
        if case_id in seen:
            raise LocalAIError(f"Duplicate eval case id: {case_id}")
        seen.add(case_id)
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            raise LocalAIError(f"Eval case {case_id!r} requires a prompt.")
        if "system" in case and not isinstance(case["system"], str):
            raise LocalAIError(f"Eval case {case_id!r} system message must be a string.")
        _validate_options(case.get("options", {}), f"case {case_id!r}")
        _validate_check(case_id, case.get("check"))


def _validate_options(options, label):
    if not isinstance(options, dict):
        raise LocalAIError(f"Eval options for {label} must be an object.")
    unsupported = set(options) - ALLOWED_OPTIONS
    if unsupported:
        raise LocalAIError(f"Unsupported eval options for {label}: {', '.join(sorted(unsupported))}.")
    for key in ("temperature", "top_p", "min_p", "repeat_penalty"):
        value = options.get(key)
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise LocalAIError(f"Eval option {key!r} for {label} must be numeric.")
        if value is not None and (
            (key == "temperature" and not 0 <= value <= 2)
            or (key in {"top_p", "min_p"} and not 0 <= value <= 1)
            or (key == "repeat_penalty" and value <= 0)
        ):
            raise LocalAIError(f"Eval option {key!r} for {label} is outside its supported range.")
    for key in ("top_k", "max_tokens", "seed"):
        value = options.get(key)
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            raise LocalAIError(f"Eval option {key!r} for {label} must be an integer.")
        if key in {"top_k", "max_tokens"} and value is not None and value < 1:
            raise LocalAIError(f"Eval option {key!r} for {label} must be positive.")
    for key in ("chat_template_kwargs", "response_format"):
        if key in options and not isinstance(options[key], dict):
            raise LocalAIError(f"Eval option {key!r} for {label} must be an object.")
    if "tools" in options and not isinstance(options["tools"], list):
        raise LocalAIError(f"Eval option 'tools' for {label} must be a list.")
    if "stop" in options and not isinstance(options["stop"], (str, list)):
        raise LocalAIError(f"Eval option 'stop' for {label} must be a string or list.")


def _validate_check(case_id, check):
    if check is None:
        return
    if not isinstance(check, dict):
        raise LocalAIError(f"Eval check for {case_id!r} must be an object.")
    kind = check.get("type")
    if kind not in {"exact", "contains", "regex", "json_equals", "tool_call", "manual"}:
        raise LocalAIError(f"Unsupported eval check type for {case_id!r}: {kind!r}.")
    if kind in {"exact", "contains"} and not isinstance(check.get("value"), str):
        raise LocalAIError(f"Eval {kind} check for {case_id!r} requires a string value.")
    if kind == "json_equals" and "value" not in check:
        raise LocalAIError(f"Eval json_equals check for {case_id!r} requires an expected value.")
    if kind == "regex":
        pattern = check.get("pattern")
        if not isinstance(pattern, str):
            raise LocalAIError(f"Eval regex check for {case_id!r} requires a pattern.")
        try:
            re.compile(pattern)
        except re.error as error:
            raise LocalAIError(f"Invalid eval regex for {case_id!r}: {error}") from error
    if kind == "tool_call":
        if not isinstance(check.get("name"), str):
            raise LocalAIError(f"Eval tool_call check for {case_id!r} requires a function name.")
        if not isinstance(check.get("arguments", {}), dict):
            raise LocalAIError(f"Eval tool_call arguments for {case_id!r} must be an object.")


def run_evaluation(
    config,
    matrix_path=None,
    suite_path=None,
    output_path=None,
    candidate_ids=None,
    case_ids=None,
    repeat=1,
    rate=False,
    input_fn=input,
):
    if isinstance(repeat, bool) or not isinstance(repeat, int) or repeat < 1:
        raise LocalAIError("Eval repeat count must be a positive integer.")
    matrix_path = matrix_path or DEFAULT_MATRIX_PATH
    suite_path = suite_path or DEFAULT_SUITE_PATH
    matrix = load_json(matrix_path, "eval matrix")
    suite = load_json(suite_path, "eval suite")
    validate_matrix(matrix, config)
    validate_suite(suite)
    candidates = _select_items(matrix["candidates"], candidate_ids, "candidate", "id")
    cases = _select_items(suite["cases"], case_ids, "case", "id")
    destination = _report_path(output_path)
    if destination.exists():
        raise LocalAIError(f"Eval report already exists; choose a different output path: {destination}")

    report = {
        "schema_version": 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "service": {
            "host": "127.0.0.1",
            "port": config["port"],
            "threads": config["threads"],
            "context_size": config["context_size"],
            "offline": config["offline"],
            "model_presets": _model_presets_snapshot(),
        },
        "matrix": {"path": str(Path(matrix_path).expanduser()), "config": matrix},
        "suite": {"path": str(Path(suite_path).expanduser()), "config": suite},
        "repeat": repeat,
        "candidates": [
            {
                "id": item["id"],
                "profile": item["profile"],
                "profile_settings": config["profiles"][item["profile"]],
                "options": item.get("options", {}),
            }
            for item in candidates
        ],
        "results": [],
    }
    _write_report(report, destination)

    for candidate in candidates:
        candidate_id = candidate["id"]
        profile_id = candidate["profile"]
        profile = config["profiles"][profile_id]
        already_loaded = False
        if launch_agent.is_loaded():
            already_loaded = any(
                model.get("id") == profile_id and model.get("status", {}).get("value") == "loaded"
                for model in manager.get_models(config)
            )
        load_started = time.monotonic()
        try:
            manager.load_profile(config, profile_id)
        except LocalAIError as error:
            report["results"].append(
                {"candidate_id": candidate_id, "profile": profile_id, "error": str(error)}
            )
            print(f"[{candidate_id}] ERROR loading {profile_id}: {error}")
            _write_report(report, destination)
            continue
        load_seconds = time.monotonic() - load_started

        for case in cases:
            for repetition in range(1, repeat + 1):
                result = _run_case(
                    config,
                    candidate,
                    profile,
                    case,
                    suite.get("defaults", {}),
                    repetition,
                )
                result["candidate_id"] = candidate_id
                result["profile"] = profile_id
                result["model_load_seconds"] = None if already_loaded else round(load_seconds, 3)
                result["profile_selection_seconds"] = round(load_seconds, 3)
                report["results"].append(result)
                _write_report(report, destination)
                _print_result(result)
                if rate and result.get("error") is None:
                    _collect_rating(result, input_fn)
                    _write_report(report, destination)

    report["summary"] = _summarize(report["results"], candidates)
    report["completed_at"] = datetime.now(timezone.utc).isoformat()
    _write_report(report, destination)
    _print_summary(report["summary"])
    print(f"Saved private eval report: {destination}")
    return report


def _select_items(items, selected_ids, label, key):
    if not selected_ids:
        return items
    unknown = set(selected_ids) - {item[key] for item in items}
    if unknown:
        raise LocalAIError(f"Unknown eval {label}(s): {', '.join(sorted(unknown))}.")
    selected = set(selected_ids)
    return [item for item in items if item[key] in selected]


def _report_path(output_path):
    if output_path is not None:
        return Path(output_path).expanduser()
    try:
        EVALS_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        EVALS_DIR.chmod(0o700)
    except OSError as error:
        raise LocalAIError(f"Cannot create evaluation directory {EVALS_DIR}: {error}") from error
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return EVALS_DIR / f"eval-{stamp}.json"


def _model_presets_snapshot():
    path = SUPPORT_DIR / "model-presets.ini"
    try:
        contents = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        contents = None
    except OSError as error:
        raise LocalAIError(f"Cannot read model presets for eval report {path}: {error}") from error
    return {"path": str(path), "contents": contents}


def _merge_options(*sources):
    result = {}
    for source in sources:
        for key, value in source.items():
            if key in {"chat_template_kwargs", "response_format"} and isinstance(value, dict):
                result[key] = {**result.get(key, {}), **copy.deepcopy(value)}
            else:
                result[key] = copy.deepcopy(value)
    return result


def _run_case(config, candidate, profile, case, suite_defaults, repetition):
    continue_settings = profile.get("continue", {})
    if not isinstance(continue_settings, dict):
        raise LocalAIError(f"Profile {candidate['profile']!r} continue settings must be an object.")
    completion = continue_settings.get("defaultCompletionOptions", {})
    extra_body = continue_settings.get("extraBodyProperties", {})
    if not isinstance(completion, dict) or not isinstance(extra_body, dict):
        raise LocalAIError(f"Profile {candidate['profile']!r} has invalid Continue settings.")
    profile_options = {
        "temperature": completion.get("temperature", 0.1),
        "max_tokens": completion.get("maxTokens", 256),
    }
    _validate_options(profile_options, f"profile {candidate['profile']!r}")
    default_options = {
        "temperature": profile_options["temperature"],
        "max_tokens": profile_options["max_tokens"],
        "seed": 1,
        "chat_template_kwargs": extra_body.get("chat_template_kwargs", {"enable_thinking": False}),
    }
    options = _merge_options(
        default_options,
        suite_defaults,
        candidate.get("options", {}),
        case.get("options", {}),
    )
    messages = []
    if case.get("system"):
        messages.append({"role": "system", "content": case["system"]})
    messages.append({"role": "user", "content": case["prompt"]})
    payload = {"model": candidate["profile"], "messages": messages, **options}
    started = time.monotonic()
    try:
        response = request_json(
            config,
            "/v1/chat/completions",
            method="POST",
            body=payload,
            timeout=300,
        )
    except LocalAIError as error:
        return {
            "case_id": case["id"],
            "repetition": repetition,
            "prompt": case["prompt"],
            "options": options,
            "error": str(error),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }

    elapsed = time.monotonic() - started
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return {
            "case_id": case["id"],
            "repetition": repetition,
            "prompt": case["prompt"],
            "options": options,
            "error": "Local API response did not contain a completion choice.",
            "elapsed_seconds": round(elapsed, 3),
        }
    choice = choices[0]
    message = choice.get("message", {})
    if not isinstance(message, dict):
        message = {}
    content = message.get("content") or message.get("reasoning_content") or ""
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    tool_calls = message.get("tool_calls") or []
    timings = response.get("timings") or {}
    usage = response.get("usage") or {}
    if not isinstance(tool_calls, list) or not isinstance(timings, dict) or not isinstance(usage, dict):
        return {
            "case_id": case["id"],
            "repetition": repetition,
            "prompt": case["prompt"],
            "options": options,
            "error": "Local API response contained invalid timing or usage data.",
            "elapsed_seconds": round(elapsed, 3),
        }
    completion_tokens = usage.get("completion_tokens", timings.get("predicted_n"))
    tokens_per_second = timings.get("predicted_per_second")
    if tokens_per_second is None and completion_tokens and elapsed > 0:
        tokens_per_second = completion_tokens / elapsed
    check = _check_result(case.get("check"), text, tool_calls)
    return {
        "case_id": case["id"],
        "repetition": repetition,
        "prompt": case["prompt"],
        "options": options,
        "response": text,
        "tool_calls": tool_calls,
        "finish_reason": choice.get("finish_reason"),
        "prompt_tokens": usage.get("prompt_tokens", timings.get("prompt_n")),
        "completion_tokens": completion_tokens,
        "elapsed_seconds": round(elapsed, 3),
        "prompt_tokens_per_second": timings.get("prompt_per_second"),
        "generation_tokens_per_second": tokens_per_second,
        "automatic_check": check,
    }


def _check_result(check, text, tool_calls):
    if check is None or check.get("type") == "manual":
        return {"type": "manual", "passed": None}
    kind = check["type"]
    expected = check.get("value")
    if kind == "exact":
        passed = text.strip() == expected
    elif kind == "contains":
        passed = expected in text
    elif kind == "regex":
        passed = re.search(check["pattern"], text) is not None
    elif kind == "json_equals":
        try:
            passed = json.loads(text) == expected
        except json.JSONDecodeError:
            passed = False
    else:
        passed = _matches_tool_call(tool_calls, check)
    return {"type": kind, "passed": passed}


def _matches_tool_call(tool_calls, check):
    expected_args = check.get("arguments", {})
    for tool_call in tool_calls:
        function = tool_call.get("function", {})
        if function.get("name") != check["name"]:
            continue
        arguments = function.get("arguments", {})
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                continue
        if arguments == expected_args:
            return True
    return False


def _collect_rating(result, input_fn):
    while True:
        answer = input_fn("Human quality rating 1-5 (Enter to skip): ").strip()
        if not answer:
            return
        if answer in {"1", "2", "3", "4", "5"}:
            result["human_rating"] = int(answer)
            result["human_note"] = input_fn("Note (optional): ").strip()
            return
        print("Enter a number from 1 to 5, or press Enter to skip.")


def _write_report(report, destination):
    temporary_path = None
    try:
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(report, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
        temporary_path.chmod(0o600)
        temporary_path.replace(destination)
    except OSError as error:
        raise LocalAIError(f"Cannot write eval report {destination}: {error}") from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError as error:
                raise LocalAIError(f"Cannot clean temporary eval report {temporary_path}: {error}") from error


def _print_result(result):
    check = result.get("automatic_check", {})
    check_status = "manual" if check.get("passed") is None else ("PASS" if check["passed"] else "FAIL")
    speed = result.get("generation_tokens_per_second")
    speed_text = f"{speed:.2f} tok/s" if isinstance(speed, (int, float)) else "n/a"
    print(
        f"\n[{result['candidate_id']} / {result['case_id']} #{result['repetition']}] "
        f"{check_status} | {speed_text} | {result.get('elapsed_seconds', 0):.2f}s"
    )
    if result.get("error"):
        print(f"ERROR: {result['error']}")
        return
    if result.get("response"):
        print(result["response"])
    for tool_call in result.get("tool_calls", []):
        print(f"TOOL: {json.dumps(tool_call, ensure_ascii=False)}")


def _summarize(results, candidates):
    summaries = []
    for candidate in candidates:
        candidate_results = [
            result for result in results if result.get("candidate_id") == candidate["id"]
        ]
        completed = [result for result in candidate_results if "error" not in result]
        checked = [
            result["automatic_check"]["passed"]
            for result in completed
            if result.get("automatic_check", {}).get("passed") is not None
        ]
        speeds = [
            result["generation_tokens_per_second"]
            for result in completed
            if isinstance(result.get("generation_tokens_per_second"), (int, float))
        ]
        ratings = [
            result["human_rating"]
            for result in completed
            if isinstance(result.get("human_rating"), int)
        ]
        summaries.append(
            {
                "candidate_id": candidate["id"],
                "profile": candidate["profile"],
                "completed": len(completed),
                "errors": len(candidate_results) - len(completed),
                "automatic_pass_rate": sum(checked) / len(checked) if checked else None,
                "median_generation_tokens_per_second": statistics.median(speeds) if speeds else None,
                "mean_human_rating": statistics.mean(ratings) if ratings else None,
            }
        )
    return summaries


def _print_summary(summaries):
    print("\nCandidate comparison")
    print(f"{'Candidate':28} {'Pass':>8} {'Median tok/s':>14} {'Rating':>8} {'Errors':>8}")
    for item in summaries:
        pass_rate = item["automatic_pass_rate"]
        pass_text = f"{pass_rate:.0%}" if pass_rate is not None else "n/a"
        speed = item["median_generation_tokens_per_second"]
        speed_text = f"{speed:.2f}" if speed is not None else "n/a"
        rating = item["mean_human_rating"]
        rating_text = f"{rating:.2f}/5" if rating is not None else "n/a"
        print(
            f"{item['candidate_id'][:28]:28} {pass_text:>8} {speed_text:>14} "
            f"{rating_text:>8} {item['errors']:>8}"
        )
