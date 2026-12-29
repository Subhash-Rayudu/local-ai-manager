import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from local_ai_manager.api import request_json, service_url
from local_ai_manager.errors import LocalAIError


class FakeResponse:
    def __init__(self, value):
        self.buffer = io.BytesIO(json.dumps(value).encode())

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, *args):
        return self.buffer.read(*args)


class LocalAPIClientTests(unittest.TestCase):
    def setUp(self):
        self.config = {"host": "0.0.0.0", "port": 4321}

    def test_url_is_always_loopback_even_if_unvalidated_config_is_passed(self):
        self.assertEqual(service_url(self.config, "/health"), "http://127.0.0.1:4321/health")

    @patch("local_ai_manager.api.urlopen")
    def test_posts_json_and_returns_json_response(self, urlopen):
        urlopen.return_value = FakeResponse({"success": True})
        result = request_json(self.config, "/models/load", method="POST", body={"model": "qwen"})
        self.assertEqual(result, {"success": True})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), {"model": "qwen"})

    @patch("local_ai_manager.api.urlopen", side_effect=URLError("connection refused"))
    def test_surfaces_connection_errors(self, _urlopen):
        with self.assertRaisesRegex(LocalAIError, "Cannot reach"):
            request_json(self.config, "/health")

    @patch(
        "local_ai_manager.api.urlopen",
        side_effect=HTTPError("http://127.0.0.1", 400, "bad request", {}, io.BytesIO(b'{"error":"bad"}')),
    )
    def test_surfaces_api_error_details(self, _urlopen):
        with self.assertRaisesRegex(LocalAIError, "HTTP 400.*bad"):
            request_json(self.config, "/models/load", method="POST", body={})


if __name__ == "__main__":
    unittest.main()
