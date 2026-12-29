"""Small JSON client for the loopback-only llama.cpp server."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .errors import LocalAIError


def service_url(config, endpoint=""):
    return f"http://127.0.0.1:{config['port']}{endpoint}"


def request_json(config, endpoint, method="GET", body=None, timeout=30):
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = Request(
        service_url(config, endpoint),
        data=payload,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        raise LocalAIError(f"Local API returned HTTP {error.code}: {detail}") from error
    except (URLError, TimeoutError, OSError) as error:
        raise LocalAIError(f"Cannot reach the local AI service: {error}") from error
