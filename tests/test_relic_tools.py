"""Unit and registration contract tests for hermes-ablion-relics; no live HTTP."""

import importlib.util
import io
import json
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.response import addinfourl

import pytest


def _load_plugin_module():
    init_path = Path(__file__).resolve().parents[1] / "__init__.py"
    spec = importlib.util.spec_from_file_location("hermes_ablion_relics_under_test", init_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class _FakeHttpResponse:
    def __init__(self, payload: dict):
        self._buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_register_exposes_both_declared_tools(monkeypatch):
    monkeypatch.setenv("ABLION_API_KEY", "test-key")
    mod = _load_plugin_module()
    ctx = MagicMock()
    mod.register(ctx)
    registered_names = [call.kwargs["name"] for call in ctx.register_tool.call_args_list]
    assert registered_names == ["ablion_relic_catalog", "ablion_relic_run"]
    assert mod._check_ablion_available() is True


def test_relic_catalog_filters_by_kind_and_query(monkeypatch):
    monkeypatch.setenv("ABLION_API_KEY", "test-key")
    mod = _load_plugin_module()
    sample = {
        "object": "list",
        "data": [
            {
                "slug": "firecrawl",
                "name": "Firecrawl Web Connector",
                "kind": "tool",
                "command": "/relic firecrawl",
                "aliases": ["web.scrape"],
                "summary": "Live URL-to-Markdown scraping in ZDR RAM.",
                "live_connector": True,
                "artifact_mode": None,
                "capabilities": ["URL to Markdown"],
            },
            {
                "slug": "solidity-audit-skill",
                "name": "Smart Contract Audit",
                "kind": "skill",
                "command": "/relic solidity-audit-skill",
                "aliases": ["audit"],
                "summary": "Vulnerability triage and patch diffs.",
                "live_connector": False,
                "artifact_mode": None,
                "capabilities": ["Reentrancy checks"],
            },
        ],
    }
    with patch("urllib.request.OpenerDirector.open", return_value=_FakeHttpResponse(sample)) as mocked:
        raw = mod.handle_relic_catalog({"kind": "tool", "query": "markdown"})
    parsed = json.loads(raw)
    assert parsed["count"] == 1
    assert parsed["relics"][0]["slug"] == "firecrawl"
    req = mocked.call_args.args[0]
    assert req.full_url == "https://api.ablion.ai/v1/relics"
    assert req.get_header("Authorization") == "Bearer test-key"


def test_relic_run_sends_normalized_slugs_and_returns_output(monkeypatch):
    monkeypatch.setenv("ABLION_API_KEY", "test-key")
    mod = _load_plugin_module()
    api_reply = {
        "id": "chatcmpl_1",
        "model": "deepseek-v4.1-flash-abliterated",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "Scraped summary."}}],
        "usage": {"prompt_tokens": 24, "completion_tokens": 12, "total_tokens": 36},
    }
    with patch("urllib.request.OpenerDirector.open", return_value=_FakeHttpResponse(api_reply)) as mocked:
        raw = mod.handle_relic_run({
            "relics": ["/relic firecrawl", "live_research_tool", "firecrawl"],
            "prompt": "Summarize https://www.ablion.ai/docs",
            "reasoning_effort": "medium",
        })
    parsed = json.loads(raw)
    assert parsed["ok"] is True
    assert parsed["relics"] == ["firecrawl", "live-research-tool"]
    assert parsed["output"] == "Scraped summary."
    req = mocked.call_args.args[0]
    assert req.full_url == "https://api.ablion.ai/v1/chat/completions"
    assert req.get_header("Authorization") == "Bearer test-key"
    sent_body = json.loads(req.data.decode("utf-8"))
    assert sent_body["relics"] == ["firecrawl", "live-research-tool"]
    assert sent_body["reasoning_effort"] == "medium"
    assert sent_body["stream"] is False


def test_relic_run_errors_cleanly_when_api_key_missing(monkeypatch):
    monkeypatch.delenv("ABLION_API_KEY", raising=False)
    mod = _load_plugin_module()
    parsed = json.loads(mod.handle_relic_run({"relics": ["firecrawl"], "prompt": "Test"}))
    assert "ABLION_API_KEY" in parsed["error"]


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize("location", ["/moved", "https://other.invalid/moved", "http://api.ablion.ai/moved"])
@pytest.mark.parametrize("method", ["GET", "POST"])
def test_authenticated_requests_refuse_redirects(monkeypatch, status, location, method):
    monkeypatch.setenv("ABLION_API_KEY", "test-key")
    mod = _load_plugin_module()
    headers = Message()
    headers["Location"] = location
    response = addinfourl(io.BytesIO(b"private response"), headers, mod.API_BASE_URL, status)
    response.msg = "Redirect"

    # Exercise urllib's real redirect logic while keeping both HTTP and HTTPS offline.
    with patch("urllib.request.AbstractHTTPHandler.do_open", side_effect=[response]) as send:
        if method == "GET":
            result = mod.handle_relic_catalog({})
        else:
            result = mod.handle_relic_run({"relics": ["firecrawl"], "prompt": "Test"})

    send.assert_called_once()
    request = send.call_args.args[1]
    assert request.get_method() == method
    assert request.get_header("Authorization") == "Bearer test-key"
    assert response.closed
    assert "redirect refused" in json.loads(result)["error"]
    assert all(value not in result for value in ("test-key", location, "private response"))
