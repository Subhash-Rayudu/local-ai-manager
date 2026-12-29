import copy
import json
import tempfile
import unittest
from pathlib import Path

from local_ai_manager.config import DEFAULT_CONFIG_EXAMPLE
from local_ai_manager.continue_config import DEFAULT_ROLES, build_continue_config, write_continue_config
from local_ai_manager.errors import LocalAIError


class ContinueConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(DEFAULT_CONFIG_EXAMPLE)

    def test_exposes_every_profile_for_every_generation_role_and_agent_use(self):
        generated = build_continue_config(self.config)
        models = generated["models"]

        self.assertEqual({model["model"] for model in models}, set(self.config["profiles"]))
        for model in models:
            self.assertEqual(model["roles"], DEFAULT_ROLES)
            self.assertEqual(model["capabilities"], ["tool_use"])
            self.assertEqual(model["apiBase"], "http://127.0.0.1:1234/v1")

    def test_future_profiles_inherit_defaults_and_can_override_continue_settings(self):
        self.config["profiles"]["custom-small"] = {
            "name": "Custom Small",
            "file": "custom-small/model.gguf",
            "continue": {
                "roles": ["chat", "edit"],
                "capabilities": [],
                "defaultCompletionOptions": {"maxTokens": 256, "temperature": 0.3},
            },
        }

        models = build_continue_config(self.config)["models"]
        custom = next(model for model in models if model["model"] == "custom-small")
        self.assertEqual(custom["roles"], ["chat", "edit"])
        self.assertEqual(custom["capabilities"], [])
        self.assertEqual(custom["defaultCompletionOptions"]["contextLength"], 4096)
        self.assertEqual(custom["defaultCompletionOptions"]["maxTokens"], 256)
        self.assertEqual(custom["defaultCompletionOptions"]["temperature"], 0.3)

    def test_rejects_unsupported_roles(self):
        self.config["profiles"]["qwen-fast"]["continue"] = {"roles": ["imagine"]}
        with self.assertRaisesRegex(LocalAIError, "unsupported roles"):
            build_continue_config(self.config)

    def test_sync_preserves_existing_config_and_writes_valid_yaml_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "config.yaml"
            output.write_text("previous user config\n", encoding="utf-8")

            destination, backup = write_continue_config(self.config, output)

            self.assertEqual(destination, output)
            self.assertIsNotNone(backup)
            self.assertEqual(backup.read_text(encoding="utf-8"), "previous user config\n")
            parsed = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual({model["model"] for model in parsed["models"]}, set(self.config["profiles"]))
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
