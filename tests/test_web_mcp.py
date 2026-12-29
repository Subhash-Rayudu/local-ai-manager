import sys
import types
import unittest
from unittest.mock import patch

from local_ai_manager.web_mcp import (
    PageTextParser,
    WebToolError,
    _handle_request,
    fetch_page,
    search_web,
)


class WebMCPTests(unittest.TestCase):
    def test_search_returns_cited_results_and_caps_result_count(self):
        calls = {}

        class FakeDDGS:
            def __init__(self, timeout):
                calls["timeout"] = timeout

            def text(self, query, **kwargs):
                calls["query"] = query
                calls.update(kwargs)
                return [
                    {"title": "Result", "href": "https://example.com/", "body": "Snippet"},
                    {"title": "Extra", "href": "https://example.org/", "body": "Ignored"},
                ]

        ddgs_module = types.ModuleType("ddgs")
        ddgs_module.DDGS = FakeDDGS
        exceptions_module = types.ModuleType("ddgs.exceptions")
        exceptions_module.DDGSException = type("DDGSException", (Exception,), {})
        with patch.dict(
            sys.modules,
            {"ddgs": ddgs_module, "ddgs.exceptions": exceptions_module},
        ):
            result = search_web("local inference", result_count=1)

        self.assertIn("https://example.com/", result)
        self.assertNotIn("https://example.org/", result)
        self.assertEqual(calls["query"], "local inference")
        self.assertEqual(calls["max_results"], 1)

    def test_search_rejects_empty_or_oversized_queries(self):
        with self.assertRaisesRegex(WebToolError, "1-300 characters"):
            search_web(" ")
        with self.assertRaisesRegex(WebToolError, "1-300 characters"):
            search_web("x" * 301)

    def test_fetch_rejects_local_or_non_https_destinations(self):
        for url in ("http://example.com", "https://127.0.0.1", "https://localhost"):
            with self.subTest(url=url), self.assertRaises(WebToolError):
                fetch_page(url)

    def test_html_parser_ignores_scripts_and_navigation(self):
        parser = PageTextParser()
        parser.feed("<header>Header</header><main>Useful <b>text</b><script>hidden</script></main>")
        self.assertEqual(" ".join(parser.parts), "Useful text")

    def test_mcp_lists_tools_and_surfaces_invalid_tool_calls(self):
        listing = _handle_request({"id": 4, "method": "tools/list"})
        self.assertEqual({tool["name"] for tool in listing["result"]["tools"]}, {"web_search", "web_fetch"})

        failed_call = _handle_request(
            {
                "id": 5,
                "method": "tools/call",
                "params": {"name": "web_fetch", "arguments": {"url": "http://localhost"}},
            }
        )
        self.assertTrue(failed_call["result"]["isError"])
        self.assertIn("HTTPS", failed_call["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
