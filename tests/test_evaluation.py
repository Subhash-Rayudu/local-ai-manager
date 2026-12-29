import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_manager.config import DEFAULT_CONFIG_EXAMPLE
from local_ai_manager.errors import LocalAIError
from local_ai_manager.evaluation import (
    _check_result,
    load_json,
    run_evaluation,
    validate_matrix,
    validate_suite,
)


class EvaluationTests(unittest.TestCase):
    def test_checked_in_example_matrix_and_suite_are_valid(self):
        project_root = Path(__file__).resolve().parents[1]
        matrix = load_json(project_root / "evals/matrix.example.json", "eval matrix")
        suite = load_json(project_root / "evals/suite.example.json", "eval suite")
        validate_matrix(matrix, DEFAULT_CONFIG_EXAMPLE)
        validate_suite(suite)

    def test_checkers_cover_text_json_and_tool_calls(self):
        self.assertTrue(_check_result({"type": "exact", "value": "BLUE"}, " BLUE\n", [])["passed"])
        self.assertTrue(
            _check_result(
                {"type": "json_equals", "value": {"ok": True}},
                '{"ok": true}',
                [],
            )["passed"]
        )
        self.assertTrue(
            _check_result(
                {"type": "tool_call", "name": "choose", "arguments": {"choice": "blue"}},
                "",
                [
                    {
                        "function": {
                            "name": "choose",
                            "arguments": '{"choice":"blue"}',
                        }
                    }
                ],
            )["passed"]
        )

    def test_matrix_rejects_unknown_profiles_and_suite_rejects_unknown_checks(self):
        with self.assertRaisesRegex(LocalAIError, "unknown profile"):
            validate_matrix(
                {"candidates": [{"id": "missing", "profile": "not-installed"}]},
                DEFAULT_CONFIG_EXAMPLE,
            )
        with self.assertRaisesRegex(LocalAIError, "Unsupported eval check"):
            validate_suite(
                {"cases": [{"id": "bad", "prompt": "test", "check": {"type": "judge-me"}}]}
            )

    def test_run_saves_local_report_and_measures_candidate_options(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            matrix_path = root / "matrix.json"
            suite_path = root / "suite.json"
            report_path = root / "report.json"
            matrix_path.write_text(
                json.dumps(
                    {
                        "candidates": [
                            {
                                "id": "coder-cold",
                                "profile": "qwen-code",
                                "options": {"temperature": 0.0},
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            suite_path.write_text(
                json.dumps(
                    {
                        "defaults": {"max_tokens": 64},
                        "cases": [
                            {
                                "id": "exact-blue",
                                "prompt": "Say BLUE",
                                "check": {"type": "exact", "value": "BLUE"},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            response = {
                "choices": [
                    {"message": {"content": "BLUE"}, "finish_reason": "stop"}
                ],
                "timings": {
                    "prompt_n": 5,
                    "predicted_n": 1,
                    "predicted_per_second": 12.5,
                    "prompt_per_second": 25.0,
                },
                "usage": {"prompt_tokens": 5, "completion_tokens": 1},
            }
            output = io.StringIO()
            with patch("local_ai_manager.evaluation.manager.load_profile") as load_profile:
                with patch("local_ai_manager.evaluation.launch_agent.is_loaded", return_value=False):
                    with patch(
                        "local_ai_manager.evaluation.request_json", return_value=response
                    ) as request:
                        with contextlib.redirect_stdout(output):
                            report = run_evaluation(
                                DEFAULT_CONFIG_EXAMPLE,
                                matrix_path=matrix_path,
                                suite_path=suite_path,
                                output_path=report_path,
                            )

            load_profile.assert_called_once_with(DEFAULT_CONFIG_EXAMPLE, "qwen-code")
            payload = request.call_args.kwargs["body"]
            self.assertEqual(payload["temperature"], 0.0)
            self.assertEqual(payload["max_tokens"], 64)
            self.assertEqual(payload["model"], "qwen-code")
            self.assertTrue(report["results"][0]["automatic_check"]["passed"])
            self.assertEqual(report["summary"][0]["median_generation_tokens_per_second"], 12.5)
            saved = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["results"][0]["response"], "BLUE")
            self.assertIn("Candidate comparison", output.getvalue())
            self.assertEqual(report_path.stat().st_mode & 0o777, 0o600)

    def test_unknown_selection_and_nonpositive_repeats_are_reported(self):
        with self.assertRaisesRegex(LocalAIError, "repeat count"):
            run_evaluation(DEFAULT_CONFIG_EXAMPLE, repeat=0)


if __name__ == "__main__":
    unittest.main()
