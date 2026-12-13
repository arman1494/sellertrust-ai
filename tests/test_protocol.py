import hashlib
import secrets

import pytest
from mcp.shared.exceptions import McpError
from mcp.shared.memory import create_connected_server_and_client_session

from sellertrust import external
from sellertrust.gateway import Denied
from sellertrust.runtime import workspace


async def test_public_facade(tmp_path):
    async with workspace(tmp_path, reader=True) as h:
        active = True

        def verify():
            if not active:
                raise Denied("invalid client")

        async with create_connected_server_and_client_session(external.facade(h, verify)) as client:
            assert {t.name for t in (await client.list_tools()).tools} == set(h.capabilities())
            assert (await client.call_tool("get_order", {"order_id": "O-1001"})).isError
            assert (await client.call_tool("get_policy", {"id": "RET"})).structuredContent["hits"]
            assert (await client.call_tool("get_inventory", {"sku": "SKU-20"})).isError
            active = False
            assert (await client.call_tool("get_policy", {"id": "RET"})).isError
            with pytest.raises(McpError):
                await client.list_tools()


async def test_stdio(tmp_path, monkeypatch):
    monkeypatch.setenv("SELLERTRUST_HOME", str(tmp_path))
    token = secrets.token_urlsafe(32)
    monkeypatch.setattr(external.getpass, "getpass", lambda _: token)
    external.provision()
    assert (tmp_path / "client.sha256").read_text() == hashlib.sha256(token.encode()).hexdigest()
    with pytest.raises(Denied):
        external.authenticate("wrong")
    with pytest.raises(Denied):
        external.register(tmp_path, "http://example.invalid/")
    external.register(tmp_path, "stdio")
    async with workspace(tmp_path) as h:
        assert "verified" in await external.test_peer(h, tmp_path, "stdio", token)


def test_secret_rotation(tmp_path, monkeypatch):
    monkeypatch.setenv("SELLERTRUST_HOME", str(tmp_path))
    first, second = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    supplied = iter(["short", first, second])
    monkeypatch.setattr(external.getpass, "getpass", lambda _: next(supplied))
    with pytest.raises(SystemExit):
        external.provision()
    assert not (tmp_path / "client.sha256").exists()
    external.provision()
    external.authenticate(first)
    external.provision()
    with pytest.raises(Denied):
        external.authenticate(first)
    external.authenticate(second)


async def test_stdio_requires_auth_before_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("SELLERTRUST_HOME", str(tmp_path))
    monkeypatch.delenv("SELLERTRUST_MCP_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="Authentication required"):
        await external.serve()
    assert not (tmp_path / "seller.db").exists()
