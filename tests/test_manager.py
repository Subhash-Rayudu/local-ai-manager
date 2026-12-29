import unittest
from unittest.mock import patch

from local_ai_manager.errors import LocalAIError
from local_ai_manager.manager import load_profile


class ModelProfileTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "port": 1234,
            "profiles": {
                "fast": {"name": "Fast model"},
                "agent": {"name": "Agent model"},
            },
        }

    @patch("local_ai_manager.manager.wait_for_model")
    @patch("local_ai_manager.manager.request_json")
    @patch("local_ai_manager.manager.get_models")
    @patch("local_ai_manager.manager.launch_agent.is_loaded", return_value=True)
    def test_loads_selected_profile_through_local_router(
        self, _is_loaded, get_models, request_json, wait_for_model
    ):
        get_models.return_value = [{"id": "fast", "status": {"value": "unloaded"}}]
        load_profile(self.config, "agent")
        request_json.assert_called_once_with(
            self.config, "/models/load", method="POST", body={"model": "agent"}, timeout=180
        )
        wait_for_model.assert_called_once_with(self.config, "agent")

    @patch("local_ai_manager.manager.request_json")
    @patch("local_ai_manager.manager.get_models")
    @patch("local_ai_manager.manager.launch_agent.is_loaded", return_value=True)
    def test_does_not_reload_already_active_profile(self, _is_loaded, get_models, request_json):
        get_models.return_value = [{"id": "fast", "status": {"value": "loaded"}}]
        load_profile(self.config, "fast")
        request_json.assert_not_called()

    def test_rejects_unknown_profile_without_calling_router(self):
        with self.assertRaisesRegex(LocalAIError, "Unknown profile"):
            load_profile(self.config, "not-configured")


if __name__ == "__main__":
    unittest.main()
