"""Operations for the local service, model profiles, and quick prompts."""

import subprocess
import time

from .api import request_json, service_url
from .config import SUPPORT_DIR, configured_paths
from .errors import LocalAIError
from . import launch_agent


def wait_for_health(config, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            request_json(config, "/health", timeout=3)
            return
        except LocalAIError:
            time.sleep(0.5)
    raise LocalAIError(f"Local API did not become healthy within {timeout} seconds.")


def start_service(config, announce=True):
    loaded = launch_agent.is_loaded()
    if loaded:
        state = launch_agent.launchctl("print", f"{launch_agent.DOMAIN}/{launch_agent.LABEL}", check=False).stdout
        if "state = running" in state:
            if announce:
                print("Local AI service is already running.")
            return
        launch_agent.launchctl("kickstart", f"{launch_agent.DOMAIN}/{launch_agent.LABEL}")
    else:
        launch_agent.launchctl("bootstrap", launch_agent.DOMAIN, str(launch_agent.PLIST_PATH))
        if not config.get("start_at_login", True):
            launch_agent.launchctl("kickstart", f"{launch_agent.DOMAIN}/{launch_agent.LABEL}")
    launch_agent.wait_for_job(expected_running=True)
    wait_for_health(config)
    if announce:
        print("Local AI service started.")


def stop_service(announce=True):
    if not launch_agent.is_loaded():
        if announce:
            print("Local AI service is already stopped.")
        return
    launch_agent.launchctl("bootout", f"{launch_agent.DOMAIN}/{launch_agent.LABEL}")
    launch_agent.wait_for_job(expected_running=False)
    if announce:
        print("Local AI service stopped.")


def restart_service(config):
    stop_service(announce=False)
    start_service(config, announce=False)
    print("Local AI service restarted.")


def get_models(config):
    response = request_json(config, "/v1/models")
    return response.get("data", [])


def print_models(config):
    models = get_models(config)
    profiles = config["profiles"]
    if not models:
        print("No model profiles are registered.")
        return
    for model in models:
        profile_id = model.get("id", "unknown")
        name = profiles.get(profile_id, {}).get("name", profile_id)
        status = model.get("status", {}).get("value", "unknown")
        print(f"{profile_id:18} {status:9} {name}")


def wait_for_model(config, profile_id, timeout=180):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for model in get_models(config):
            if model.get("id") == profile_id and model.get("status", {}).get("value") == "loaded":
                return
        time.sleep(2)
    raise LocalAIError(f"Timed out waiting for {profile_id} to load.")


def load_profile(config, profile_id):
    if profile_id not in config["profiles"]:
        known = ", ".join(config["profiles"])
        raise LocalAIError(f"Unknown profile {profile_id!r}. Choose from: {known}")
    if not launch_agent.is_loaded():
        start_service(config)
    if any(
        model.get("id") == profile_id and model.get("status", {}).get("value") == "loaded"
        for model in get_models(config)
    ):
        print(f"Active profile: {profile_id} ({config['profiles'][profile_id]['name']})")
        return
    request_json(config, "/models/load", method="POST", body={"model": profile_id}, timeout=180)
    wait_for_model(config, profile_id)
    print(f"Active profile: {profile_id} ({config['profiles'][profile_id]['name']})")


def unload_model(config):
    models = [model for model in get_models(config) if model.get("status", {}).get("value") == "loaded"]
    if not models:
        print("No model is loaded.")
        return
    profile_id = models[0]["id"]
    request_json(config, "/models/unload?wait=1", method="POST", body={"model": profile_id}, timeout=180)
    print(f"Unloaded {profile_id}.")


def status(config):
    running = launch_agent.is_loaded()
    print(f"Local AI service: {'running' if running else 'stopped'}")
    if not running:
        return
    request_json(config, "/health", timeout=5)
    print(f"Health: OK at {service_url(config)}")
    print_models(config)


def apply_config(config):
    if launch_agent.is_loaded():
        stop_service()
    launch_agent.write_plist(config)
    if config.get("start_at_login", True):
        start_service(config)
    print("Applied configuration.")


def quick_test(config, profile_id):
    load_profile(config, profile_id)
    payload = {
        "model": profile_id,
        "messages": [{"role": "user", "content": "Reply exactly LOCAL_TEST_OK and nothing else."}],
        "temperature": 0,
        "max_tokens": 16,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    response = request_json(config, "/v1/chat/completions", method="POST", body=payload, timeout=180)
    choice = response.get("choices", [{}])[0]
    message = choice.get("message", {})
    output = (message.get("content") or message.get("reasoning_content") or "").strip()
    if "LOCAL_TEST_OK" not in output:
        raise LocalAIError(f"Model loaded but quick-test response was unexpected: {output or '(empty response)'}")
    print(output)
    timings = response.get("timings", {})
    if "predicted_per_second" in timings:
        print(f"Generation: {timings['predicted_per_second']:.2f} tokens/s")


def ask(config, profile_id, prompt):
    load_profile(config, profile_id)
    payload = {
        "model": profile_id,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 512,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    response = request_json(config, "/v1/chat/completions", method="POST", body=payload, timeout=300)
    message = response.get("choices", [{}])[0].get("message", {})
    output = message.get("content") or message.get("reasoning_content")
    print(output or "(empty response)")


def doctor(config):
    config_paths = configured_paths(config)
    print(f"llama.cpp: {'OK' if config_paths['binary'].is_file() else 'MISSING'} ({config_paths['binary']})")
    for profile_id, profile in config["profiles"].items():
        model_path = config_paths["models"] / profile["file"]
        print(f"{profile_id}: {'OK' if model_path.is_file() else 'MISSING'} ({model_path})")
    loaded = launch_agent.is_loaded()
    print(f"LaunchAgent: {'loaded' if loaded else 'not loaded'}")
    if loaded:
        request_json(config, "/health", timeout=5)
        print("Local API: healthy")


def show_logs(follow=False):
    log_file = launch_agent.LOG_DIR / "llama.stderr.log"
    args = ["/usr/bin/tail", "-n", "100"]
    if follow:
        args.append("-f")
    args.append(str(log_file))
    subprocess.run(args, check=False)


def open_chat(config):
    subprocess.run(["/usr/bin/open", service_url(config, "/")], check=True)


def edit_config(config_path):
    subprocess.run(["/usr/bin/open", "-a", "TextEdit", str(config_path)], check=True)
