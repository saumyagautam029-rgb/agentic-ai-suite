import io
import json
from urllib import error

from app.mcp.search_adapter import MCPSearchAdapter


def test_mcp_search_falls_back_when_url_unset():
    adapter = MCPSearchAdapter(endpoint_url="")
    res = adapter.search("fastapi policy engine")
    assert res.used_fallback is True
    assert res.provider == "local-stub"
    assert res.results == []


def test_mcp_search_parses_structured_result(monkeypatch):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "structuredContent": {
                "results": [{"title": "MCP Spec", "url": "https://modelcontextprotocol.io"}]
            }
        },
    }

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=15.0: FakeResponse())
    adapter = MCPSearchAdapter(endpoint_url="https://example.test/mcp")
    res = adapter.search("mcp tools", limit=3)
    assert res.used_fallback is False
    assert res.provider == "mcp-http"
    assert len(res.results) == 1
    assert res.results[0]["title"] == "MCP Spec"


def test_mcp_search_handles_http_error(monkeypatch):
    def fake_urlopen(req, timeout=15.0):
        raise error.HTTPError(req.full_url, 503, "Service Unavailable", hdrs=None, fp=io.BytesIO(b""))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    adapter = MCPSearchAdapter(endpoint_url="https://example.test/mcp")
    res = adapter.search("mcp tools")
    assert res.used_fallback is True
    assert res.error == "HTTP 503"
