import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_manager.cli import main
from local_ai_manager.config import DEFAULT_CONFIG_EXAMPLE


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.config_path = Path(self.temporary.name) / "config.json"
        self.config_path.write_text(json.dumps(DEFAULT_CONFIG_EXAMPLE), encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def test_profiles_command_reflects_user_config_not_a_hard_coded_list(self):
        config = dict(DEFAULT_CONFIG_EXAMPLE)
        config["profiles"] = {"custom-small": {"name": "Custom", "file": "custom.gguf"}}
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main(["--config", str(self.config_path), "profiles"])
        self.assertEqual(result, 0)
        self.assertEqual(output.getvalue().strip(), "custom-small")

    def test_stop_remains_available_if_configuration_is_broken(self):
        self.config_path.write_text("{", encoding="utf-8")
        with patch("local_ai_manager.cli.manager.stop_service") as stop_service:
            result = main(["--config", str(self.config_path), "stop"])
        self.assertEqual(result, 0)
        stop_service.assert_called_once_with()

    def test_invalid_configuration_reports_failure(self):
        config = dict(DEFAULT_CONFIG_EXAMPLE)
        config["offline"] = False
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            result = main(["--config", str(self.config_path), "status"])
        self.assertEqual(result, 1)
        self.assertIn("offline", errors.getvalue())

    def test_sync_continue_generates_runtime_choices_from_configured_profiles(self):
        output_path = Path(self.temporary.name) / "continue.yaml"
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main(
                [
                    "--config",
                    str(self.config_path),
                    "sync-continue",
                    "--output",
                    str(output_path),
                ]
            )
        self.assertEqual(result, 0)
        generated = json.loads(output_path.read_text(encoding="utf-8"))
        self.assertEqual(
            {model["model"] for model in generated["models"]},
            set(DEFAULT_CONFIG_EXAMPLE["profiles"]),
        )
        self.assertIn("Reload VS Code", output.getvalue())

    def test_eval_passes_model_and_case_filters_to_runner(self):
        with patch("local_ai_manager.cli.evaluation.run_evaluation") as run_evaluation:
            result = main(
                [
                    "--config",
                    str(self.config_path),
                    "eval",
                    "--candidate",
                    "coder",
                    "--case",
                    "coding",
                    "--repeat",
                    "2",
                    "--rate",
                ]
            )
        self.assertEqual(result, 0)
        run_evaluation.assert_called_once()
        self.assertEqual(run_evaluation.call_args.kwargs["candidate_ids"], ["coder"])
        self.assertEqual(run_evaluation.call_args.kwargs["case_ids"], ["coding"])
        self.assertEqual(run_evaluation.call_args.kwargs["repeat"], 2)
        self.assertTrue(run_evaluation.call_args.kwargs["rate"])


if __name__ == "__main__":
    unittest.main()
