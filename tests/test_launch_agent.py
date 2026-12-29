import json
import tempfile
import unittest
from pathlib import Path

from local_ai_manager.config import DEFAULT_CONFIG_EXAMPLE
from local_ai_manager.errors import LocalAIError
from local_ai_manager.launch_agent import make_plist


class LaunchAgentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.binary = self.root / "llama"
        self.binary.touch()
        (self.root / "model-presets.ini").write_text("[*]\nn-predict = 1024\n", encoding="utf-8")
        self.models = self.root / "models"
        for profile in DEFAULT_CONFIG_EXAMPLE["profiles"].values():
            path = self.models / profile["file"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.config = dict(DEFAULT_CONFIG_EXAMPLE)
        self.config.update(binary=str(self.binary), models_directory=str(self.models))

    def tearDown(self):
        self.temporary.cleanup()

    def test_creates_offline_loopback_only_agent_and_disables_builtin_tools(self):
        agent = make_plist(self.config, support_dir=self.root, home_dir=self.root)
        args = agent["ProgramArguments"]
        self.assertEqual(agent["Label"], "com.localai.llama")
        self.assertIn("--host", args)
        self.assertEqual(args[args.index("--host") + 1], "127.0.0.1")
        self.assertIn("--offline", args)
        self.assertIn("--no-agent", args)
        self.assertEqual(args[args.index("--models-max") + 1], "1")
        self.assertEqual(args[args.index("--models-preset") + 1], str(self.root / "model-presets.ini"))
        ui_config = json.loads(args[args.index("--ui-config") + 1])
        self.assertFalse(ui_config["enableMcp"])
        self.assertIn("MoE means Mixture of Experts", ui_config["systemMessage"])
        self.assertEqual(args[0:2], ["/usr/bin/caffeinate", "-s"])

    def test_does_not_add_sleep_assertion_when_disabled(self):
        self.config["prevent_sleep_on_ac"] = False
        args = make_plist(self.config, support_dir=self.root, home_dir=self.root)["ProgramArguments"]
        self.assertEqual(Path(args[0]), self.binary.resolve())
        self.assertNotIn("/usr/bin/caffeinate", args)

    def test_fails_explicitly_if_a_model_file_is_missing(self):
        (self.models / self.config["profiles"]["qwen-fast"]["file"]).unlink()
        with self.assertRaisesRegex(LocalAIError, "not found"):
            make_plist(self.config, support_dir=self.root, home_dir=self.root)

    def test_fails_explicitly_if_generation_presets_are_missing(self):
        (self.root / "model-presets.ini").unlink()
        with self.assertRaisesRegex(LocalAIError, "model presets not found"):
            make_plist(self.config, support_dir=self.root, home_dir=self.root)

    def test_web_access_adds_only_the_configured_local_mcp_server(self):
        web_python = self.root / "web-venv" / "bin" / "python"
        web_python.parent.mkdir(parents=True)
        web_python.touch()
        self.config["web_access"] = True

        args = make_plist(self.config, support_dir=self.root, home_dir=self.root)["ProgramArguments"]

        self.assertIn("--no-agent", args)
        self.assertIn("--mcp-servers-config", args)
        self.assertEqual(
            args[args.index("--mcp-servers-config") + 1],
            str(self.root / "mcp-servers.json"),
        )

    def test_web_access_fails_if_its_isolated_environment_is_missing(self):
        self.config["web_access"] = True
        with self.assertRaisesRegex(LocalAIError, "install-web-tools.sh"):
            make_plist(self.config, support_dir=self.root, home_dir=self.root)


if __name__ == "__main__":
    unittest.main()
