import copy
import json
import unittest
from pathlib import Path

from local_ai_manager.config import DEFAULT_CONFIG_EXAMPLE, configured_paths, validate_config
from local_ai_manager.errors import LocalAIError


class ConfigValidationTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(DEFAULT_CONFIG_EXAMPLE)

    def test_accepts_local_offline_multi_profile_configuration(self):
        self.assertIs(validate_config(self.config), self.config)
        self.assertEqual(
            set(self.config["profiles"]),
            {"qwen-general", "qwen-code", "qwen-strong", "qwen-fast", "nemotron-agent"},
        )

    def test_checked_in_example_matches_package_defaults(self):
        project_root = Path(__file__).resolve().parents[1]
        checked_in = json.loads((project_root / "config.example.json").read_text(encoding="utf-8"))
        self.assertEqual(checked_in, DEFAULT_CONFIG_EXAMPLE)

    def test_rejects_non_loopback_bind(self):
        self.config["host"] = "0.0.0.0"
        with self.assertRaisesRegex(LocalAIError, "127.0.0.1"):
            validate_config(self.config)

    def test_rejects_cloud_enabled_configuration(self):
        self.config["offline"] = False
        with self.assertRaisesRegex(LocalAIError, "offline"):
            validate_config(self.config)

    def test_rejects_non_boolean_web_access(self):
        self.config["web_access"] = "yes"
        with self.assertRaisesRegex(LocalAIError, "web_access"):
            validate_config(self.config)

    def test_rejects_boolean_port_even_though_bool_is_an_int_subclass(self):
        self.config["port"] = True
        with self.assertRaisesRegex(LocalAIError, "port"):
            validate_config(self.config)

    def test_rejects_more_than_one_loaded_model(self):
        self.config["max_loaded_models"] = 2
        with self.assertRaisesRegex(LocalAIError, "one model"):
            validate_config(self.config)

    def test_rejects_absolute_model_paths(self):
        self.config["profiles"]["qwen-fast"]["file"] = "/tmp/model.gguf"
        with self.assertRaisesRegex(LocalAIError, "relative"):
            validate_config(self.config)

    def test_rejects_model_paths_that_escape_model_directory(self):
        self.config["profiles"]["qwen-fast"]["file"] = "../../private/model.gguf"
        with self.assertRaisesRegex(LocalAIError, "escapes"):
            validate_config(self.config)

    def test_returns_expanded_runtime_paths(self):
        paths = configured_paths(self.config)
        self.assertTrue(paths["binary"].is_absolute())
        self.assertTrue(paths["models"].is_absolute())

if __name__ == "__main__":
    unittest.main()
