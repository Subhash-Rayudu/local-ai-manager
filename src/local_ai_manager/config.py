"""Configuration loading and privacy-preserving validation."""

import json
import os
from pathlib import Path

from .errors import LocalAIError


SUPPORT_DIR = Path.home() / "Library/Application Support/LocalAI"
DEFAULT_CONFIG_PATH = SUPPORT_DIR / "config.json"
DEFAULT_CONFIG_EXAMPLE = {
    "host": "127.0.0.1",
    "port": 1234,
    "threads": 6,
    "context_size": 4096,
    "max_loaded_models": 1,
    "offline": True,
    "web_access": False,
    "start_at_login": True,
    "prevent_sleep_on_ac": True,
    "binary": "~/Developer/local-ai-manager/third_party/llama.cpp/build/bin/llama",
    "models_directory": "~/Library/Application Support/LocalAI/models",
    "profiles": {
        "qwen-general": {
            "name": "Qwen3.5 2B - General",
            "file": "qwen-general/Qwen3.5-2B-Q4_K_M.gguf",
            "continue": {
                "defaultCompletionOptions": {"maxTokens": 512, "temperature": 0.2},
            },
        },
        "qwen-code": {
            "name": "Qwen2.5 Coder 1.5B - Code",
            "file": "qwen-code/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
            "continue": {
                "defaultCompletionOptions": {"maxTokens": 768, "temperature": 0.1},
            },
        },
        "qwen-strong": {
            "name": "Qwen3.5 4B - Deep Tasks",
            "file": "qwen-strong/Qwen3.5-4B-Q4_K_M.gguf",
            "continue": {
                "defaultCompletionOptions": {"maxTokens": 1024, "temperature": 0.1},
            },
        },
        "qwen-fast": {
            "name": "Qwen3.5 0.8B - Fast",
            "file": "qwen-fast/Qwen3.5-0.8B-Q4_0.gguf",
            "continue": {
                "defaultCompletionOptions": {"maxTokens": 256, "temperature": 0.1},
                "extraBodyProperties": {
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            },
        },
        "nemotron-agent": {
            "name": "Nemotron Bolt E2B - Agent",
            "file": "nemotron-agent/Nemotron-3.5-Bolt-E2B-Q4_K_M.gguf",
            "continue": {
                "defaultCompletionOptions": {"maxTokens": 1024, "temperature": 0.1},
                "extraBodyProperties": {
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            },
        },
    },
}


def expand_path(value):
    """Expand a user-relative path without accepting non-string values."""
    if not isinstance(value, str) or not value:
        raise LocalAIError("Configured paths must be non-empty strings.")
    return Path(os.path.expandvars(os.path.expanduser(value))).resolve()


def validate_config(config):
    if not isinstance(config, dict):
        raise LocalAIError("Configuration root must be a JSON object.")
    if config.get("host") != "127.0.0.1":
        raise LocalAIError("For privacy, host must remain 127.0.0.1.")
    port = config.get("port")
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise LocalAIError("port must be an integer from 1 to 65535.")
    for key in ("threads", "context_size", "max_loaded_models"):
        value = config.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise LocalAIError(f"{key} must be a positive integer.")
    if config["max_loaded_models"] != 1:
        raise LocalAIError("This Mac is configured to keep at most one model loaded.")
    if config.get("offline") is not True:
        raise LocalAIError("For privacy, offline must remain true.")
    if "web_access" in config and not isinstance(config["web_access"], bool):
        raise LocalAIError("web_access must be true or false.")
    for key in ("start_at_login", "prevent_sleep_on_ac"):
        if key in config and not isinstance(config[key], bool):
            raise LocalAIError(f"{key} must be true or false.")
    profiles = config.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        raise LocalAIError("profiles must contain at least one model profile.")
    models_directory = expand_path(config.get("models_directory"))
    for profile_id, profile in profiles.items():
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise LocalAIError("Model profile identifiers must be non-empty strings.")
        if not isinstance(profile, dict):
            raise LocalAIError(f"Invalid model profile: {profile_id!r}")
        if not isinstance(profile.get("name"), str) or not profile["name"].strip():
            raise LocalAIError(f"Profile {profile_id!r} requires a display name.")
        relative_file = profile.get("file")
        if not isinstance(relative_file, str) or not relative_file:
            raise LocalAIError(f"Profile {profile_id!r} requires a model file path.")
        model_path = Path(relative_file)
        if model_path.is_absolute():
            raise LocalAIError(f"Profile {profile_id!r} model path must be relative to models_directory.")
        resolved_model = (models_directory / model_path).resolve()
        try:
            resolved_model.relative_to(models_directory)
        except ValueError as error:
            raise LocalAIError(f"Profile {profile_id!r} model path escapes models_directory.") from error
    expand_path(config.get("binary"))
    return config


def load_config(path=None):
    if path is None:
        path = os.environ.get("LOCAL_AI_CONFIG", DEFAULT_CONFIG_PATH)
    config_path = Path(path).expanduser()
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LocalAIError(f"Cannot read {config_path}: {error}") from error
    return validate_config(config)


def configured_paths(config):
    return {
        "binary": expand_path(config["binary"]),
        "models": expand_path(config["models_directory"]),
    }
