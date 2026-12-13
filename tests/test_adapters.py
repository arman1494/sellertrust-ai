"""Protocol and provider tests use local transports only."""

import json
from functools import partial

import httpx
import pytest
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from sellertrust import external
from sellertrust.gateway import Budget
from sellertrust.models import Live
from sellertrust.rag import vectors
from sellertrust.runtime import workspace


async def test_streamable_http(tmp_path, monkeypatch):
    endpoint = "https://mirror.invalid/mcp"
    external.register(tmp_path, endpoint)
    async with workspace(tmp_path, reader=True) as h:
        manager = StreamableHTTPSessionManager(
            external.facade(h, lambda: None), stateless=True, json_response=True
        )
        client = partial(httpx.AsyncClient, transport=httpx.ASGITransport(app=manager.asgi_app))
        monkeypatch.setattr(httpx, "AsyncClient", client)
        async with manager.run():
            async with workspace(tmp_path) as desktop:
                assert "verified" in await external.test_peer(
                    desktop, tmp_path, endpoint, enable=True
                )
                b = Budget()
                docs = await desktop.gateway.execute(
                    desktop.token, b, "search_policies", {"query": "defective products"}
                )
                assert docs["hits"][0]["id"] == "DEF" and b.used == 2


async def test_live_contract(monkeypatch):
    calls = []

    def mock(req):
        calls.append(req.url.path)
        body = json.loads(req.content)
        assert "test-value" not in req.content.decode()
        assert req.headers["authorization"] == "Bearer test-value"
        if req.url.path.endswith("embeddings"):
            return httpx.Response(200, json={"data": [{"index": 0, "embedding": [3.0, 4.0]}]})
        assert body["tool_choice"] == "required"
        assert not body["parallel_tool_calls"]
        name = body["tools"][-1]["function"]["name"]
        args = {"decision": "review"} if name == "assess" else {}
        call = {"function": {"name": name, "arguments": json.dumps(args)}}
        return httpx.Response(
            200,
            json={"choices": [{"message": {"tool_calls": [call]}}], "usage": {"total_tokens": 12}},
        )

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(mock))
    )
    monkeypatch.setattr(httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(mock)))
    model = Live("test-value", "test-model")
    b = Budget()
    assert await model.choose(["get_order", "get_complaint"], {}, b) == "get_complaint"
    assert await model.sample({}, "decline", b) == "review"
    assert b.tokens == 24 and b.calls == 2
    assert vectors(["example"], "test-value") == [{"0": 0.6, "1": 0.8}]
    assert len(calls) == 3


async def test_unlisted_selection(monkeypatch):
    model = Live("test-value", "test-model")

    async def unauthorized(*args):
        return {"name": "unexpected", "arguments": "{}"}

    monkeypatch.setattr(model, "_invoke", unauthorized)
    with pytest.raises(ValueError):
        await model.choose(["get_order"], {}, Budget())
