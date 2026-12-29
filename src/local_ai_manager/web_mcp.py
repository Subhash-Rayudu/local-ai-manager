"""Read-only web search and page extraction for local MCP clients."""

import html
import ipaddress
import json
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser


MAX_QUERY_LENGTH = 300
MAX_PAGE_BYTES = 1_000_000
MAX_PAGE_TEXT = 12_000
MAX_REDIRECTS = 3


class WebToolError(Exception):
    """A safe, user-visible web-tool failure."""


class PageTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header"}:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header"}:
            self.skip_depth = max(0, self.skip_depth - 1)

    def handle_data(self, data):
        if not self.skip_depth:
            text = " ".join(data.split())
            if text:
                self.parts.append(text)


def _search_exception_type():
    try:
        from ddgs.exceptions import DDGSException

        return DDGSException
    except ImportError:
        from duckduckgo_search.exceptions import DuckDuckGoSearchException

        return DuckDuckGoSearchException


def search_web(query, result_count=5):
    query = query.strip() if isinstance(query, str) else ""
    if not query or len(query) > MAX_QUERY_LENGTH:
        raise WebToolError(f"Search query must be 1-{MAX_QUERY_LENGTH} characters.")
    if isinstance(result_count, bool) or not isinstance(result_count, int) or not 1 <= result_count <= 5:
        raise WebToolError("result_count must be an integer from 1 to 5.")

    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError as error:
            raise WebToolError("Web search dependencies are missing; run scripts/install-web-tools.sh.") from error

    try:
        results = DDGS(timeout=15).text(
            query,
            region="wt-wt",
            safesearch="moderate",
            max_results=result_count,
        )
    except _search_exception_type() as error:
        raise WebToolError(f"Web search failed: {error}") from error

    if not results:
        return "No search results were returned."
    lines = []
    for index, result in enumerate(results[:result_count], start=1):
        title = " ".join(str(result.get("title", "")).split()) or "(untitled)"
        url = str(result.get("href", "")).strip()
        snippet = " ".join(str(result.get("body", "")).split())
        lines.append(f"[{index}] {title}\nURL: {url}\n{snippet}")
    return "\n\n".join(lines)


def _validate_public_url(url):
    if not isinstance(url, str) or len(url) > 2048:
        raise WebToolError("URL must be a public HTTPS address no longer than 2048 characters.")
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or (parsed.port is not None and parsed.port != 443)
    ):
        raise WebToolError("Only public HTTPS URLs on the default port are allowed.")

    host = parsed.hostname.rstrip(".")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [
                ipaddress.ip_address(record[4][0])
                for record in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            ]
        except OSError as error:
            raise WebToolError(f"Could not resolve the public web host: {error}") from error
    if not addresses or any(not address.is_global for address in addresses):
        raise WebToolError("Requests to private, local, or non-public IP addresses are blocked.")
    return parsed


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def fetch_page(url):
    current_url = url
    opener = urllib.request.build_opener(NoRedirectHandler())
    for redirect_count in range(MAX_REDIRECTS + 1):
        parsed = _validate_public_url(current_url)
        request = urllib.request.Request(
            current_url,
            headers={"User-Agent": "LocalAI-WebResearch/1.0", "Accept": "text/html,text/plain"},
        )
        try:
            response = opener.open(request, timeout=15)
        except urllib.error.HTTPError as error:
            location = error.headers.get("Location")
            if error.code in {301, 302, 303, 307, 308} and location:
                if redirect_count == MAX_REDIRECTS:
                    raise WebToolError("The page exceeded the redirect limit.") from error
                current_url = urllib.parse.urljoin(current_url, location)
                continue
            raise WebToolError(f"Page fetch failed with HTTP {error.code}.") from error
        except urllib.error.URLError as error:
            raise WebToolError(f"Page fetch failed: {error.reason}") from error

        with response:
            content_type = response.headers.get_content_type()
            if content_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
                raise WebToolError(f"Unsupported page content type: {content_type}.")
            raw = response.read(MAX_PAGE_BYTES + 1)
            if len(raw) > MAX_PAGE_BYTES:
                raise WebToolError("Page is larger than the 1 MB fetch limit.")
            charset = response.headers.get_content_charset() or "utf-8"
        text = raw.decode(charset, errors="replace")
        if content_type == "text/plain":
            page_text = " ".join(text.split())
        else:
            parser = PageTextParser()
            parser.feed(text)
            page_text = " ".join(parser.parts)
        if not page_text:
            raise WebToolError("No readable page text was found.")
        return f"Source: {current_url}\n\n{html.unescape(page_text[:MAX_PAGE_TEXT])}"

    raise WebToolError(f"Could not fetch page from {parsed.hostname}.")


TOOLS = [
    {
        "name": "web_search",
        "description": (
            "Search the public web with DuckDuckGo. This sends the query to an external search provider. "
            "Only search short, non-sensitive terms; never include private prompts, code, or project content."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "A concise, non-sensitive web search query."},
                "result_count": {"type": "integer", "minimum": 1, "maximum": 5, "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "web_fetch",
        "description": (
            "Fetch and extract readable text from a public HTTPS page. The request goes to that website. "
            "Use a public search-result URL; private/local hosts and non-HTTPS pages are blocked."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "Public HTTPS URL to read."}},
            "required": ["url"],
        },
    },
]


def _tool_result(name, arguments):
    if not isinstance(arguments, dict):
        raise WebToolError("Tool arguments must be a JSON object.")
    if name == "web_search":
        return search_web(arguments.get("query"), arguments.get("result_count", 5))
    if name == "web_fetch":
        return fetch_page(arguments.get("url"))
    raise WebToolError(f"Unknown tool: {name}")


def _handle_request(request):
    method = request.get("method")
    request_id = request.get("id")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        params = request.get("params", {})
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "local-ai-web-search", "version": "1.0.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = request.get("params", {})
        try:
            text = _tool_result(params.get("name"), params.get("arguments", {}))
        except (WebToolError, OSError, ValueError, LookupError, TimeoutError) as error:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"content": [{"type": "text", "text": str(error)}], "isError": True},
            }
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"content": [{"type": "text", "text": text}], "isError": False},
        }
    if request_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    return None


def main():
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except json.JSONDecodeError as error:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Invalid JSON: {error}"},
            }
        else:
            if not isinstance(request, dict):
                response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Request must be a JSON object."},
                }
            else:
                response = _handle_request(request)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=True) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
