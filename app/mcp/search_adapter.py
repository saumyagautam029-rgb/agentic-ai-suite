from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
from urllib import error, request

from app.core.config import get_settings


@dataclass(frozen=True)
class SearchResult:
    query: str
    results: list[dict[str, Any]]
    provider: str
    used_fallback: bool
    error: str | None = None


class MCPSearchAdapter:
    """HTTP MCP search adapter with deterministic local-stub fallback."""

    def __init__(self, endpoint_url: str | None = None, timeout_s: float = 15.0) -> None:
        settings = get_settings()
        raw_url = endpoint_url if endpoint_url is not None else settings.mcp_search_url
        self.endpoint_url = (raw_url or "").strip()
        self.timeout_s = timeout_s

    @property
    def is_configured(self) -> bool:
        return bool(self.endpoint_url)

    def search(self, query: str, *, limit: int = 5) -> SearchResult:
        cleaned = query.strip()
        if not self.is_configured:
            return SearchResult(
                query=cleaned,
                results=[],
                provider="local-stub",
                used_fallback=True,
                error="MCP_SEARCH_URL not set",
            )

        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "web_search",
                "arguments": {"query": cleaned, "limit": limit},
            },
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            self.endpoint_url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "agentic-ai-suite/0.1",
            },
        )

        try:
            with request.urlopen(req, timeout=self.timeout_s) as resp:
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))

            if "error" in data:
                return SearchResult(
                    query=cleaned,
                    results=[],
                    provider="mcp-http",
                    used_fallback=True,
                    error="jsonrpc_error",
                )

            result = data.get("result") or {}
            if result.get("isError"):
                return SearchResult(
                    query=cleaned,
                    results=[],
                    provider="mcp-http",
                    used_fallback=True,
                    error="mcp_tool_error",
                )

            structured = result.get("structuredContent")
            if isinstance(structured, dict) and isinstance(structured.get("results"), list):
                items = structured["results"][:limit]
            else:
                items = _extract_items_from_content(result.get("content"), limit=limit)

            return SearchResult(
                query=cleaned,
                results=items,
                provider="mcp-http",
                used_fallback=False,
            )
        except error.HTTPError as exc:
            return SearchResult(
                query=cleaned,
                results=[],
                provider="mcp-http",
                used_fallback=True,
                error=f"HTTP {exc.code}",
            )
        except Exception as exc:
            return SearchResult(
                query=cleaned,
                results=[],
                provider="mcp-http",
                used_fallback=True,
                error=type(exc).__name__,
            )


def _extract_items_from_content(content: Any, *, limit: int) -> list[dict[str, Any]]:
    if not isinstance(content, list):
        return []
    items: list[dict[str, Any]] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        text = block.get("text")
        if isinstance(text, str) and text.strip():
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict) and isinstance(parsed.get("results"), list):
                    items.extend(parsed["results"])
                    continue
                if isinstance(parsed, list):
                    items.extend(parsed)
                    continue
            except json.JSONDecodeError:
                pass
            items.append({"snippet": text.strip()})
        if len(items) >= limit:
            break
    return items[:limit]
