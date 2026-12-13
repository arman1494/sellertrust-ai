"""Read-only authenticated stdio facade and opt-in reviewed policy peers."""

import asyncio
import getpass
import hashlib
import json
import os
import re
import secrets
import sys
from contextlib import asynccontextmanager

import httpx
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.server import Server
from mcp.server.stdio import stdio_server

from .catalog import CATALOG, Results
from .gateway import Budget, Denied
from .runtime import home, workspace


def provision():
    token = getpass.getpass("New local read-only client secret (32+ random ASCII characters): ")
    if len(token) < 32 or not token.isascii():
        raise SystemExit("Expected 32+ ASCII characters")
    home().mkdir(parents=True, exist_ok=True)
    (home() / "client.sha256").write_text(hashlib.sha256(token.encode()).hexdigest())


def authenticate(token):
    path = home() / "client.sha256"
    if (
        not token
        or not path.is_file()
        or not secrets.compare_digest(hashlib.sha256(token.encode()).hexdigest(), path.read_text())
    ):
        raise Denied("invalid client")


def facade(h, verify):
    server = Server("sellertrust-read-only")
    budget = Budget(tools=100)

    @server.list_tools()
    async def discover():
        verify()
        return [
            types.Tool(
                name=n,
                inputSchema=CATALOG[n][1].model_json_schema(),
                outputSchema=CATALOG[n][2].model_json_schema(),
            )
            for n in h.capabilities()
        ]

    @server.call_tool(validate_input=False)
    async def invoke(name, arguments):
        try:
            verify()
            return await h.gateway.execute(h.token, budget, name, arguments)
        except Exception:
            raise ValueError("Request rejected") from None

    return server


async def serve():
    token = os.environ.pop("SELLERTRUST_MCP_TOKEN", "")

    def verify():
        authenticate(token)

    try:
        verify()
    except Denied:
        raise SystemExit("Authentication required") from None
    async with workspace(reader=True) as h, stdio_server() as (read, write):
        server = facade(h, verify)
        await server.run(read, write, server.create_initialization_options())


def register(base, endpoint):
    # Explicit administrator approval of a simple TLS origin and path. No URL secrets.
    if endpoint != "stdio" and not re.fullmatch(
        r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?/[a-zA-Z0-9_/-]+", endpoint
    ):
        raise Denied("expected HTTPS endpoint")
    path = base / "peers.json"
    peers = set(json.loads(path.read_text())) if path.exists() else set()
    peers.add(endpoint)
    path.write_text(json.dumps(sorted(peers)))


@asynccontextmanager
async def transport(base, endpoint, token):
    if endpoint not in json.loads((base / "peers.json").read_text()):
        raise Denied("unregistered peer")
    if endpoint == "stdio":
        params = StdioServerParameters(
            command=sys.executable,
            args=["-I", "-m", "sellertrust.app", "serve"],
            env={"SELLERTRUST_HOME": str(base), "SELLERTRUST_MCP_TOKEN": token},
        )
        async with stdio_client(params) as streams:
            yield streams
    else:
        async with httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=10) as http:
            async with streamable_http_client(endpoint, http_client=http) as (read, write, _):
                yield read, write


async def test_peer(h, base, endpoint, token="", enable=False):
    """Test the public RET policy. Opt-in mirroring lasts for this session only."""

    async def verify_policy(policy_id):
        return await _fetch(base, endpoint, token, policy_id)

    stats = {}

    async def probe(policy_id):
        count, result = await verify_policy(policy_id)
        stats["count"] = count
        return result

    await h.gateway.execute(h.token, Budget(), "get_policy", {"id": "RET"}, peer=probe)
    if enable:
        h.gateway.set_mirror(h.token, probe)
    status = "mirror active" if enable else "test only"
    return f"{stats['count']} advertised · get_policy verified · {status}"


async def _fetch(base, endpoint, token, policy_id):
    async with (
        asyncio.timeout(25),
        transport(base, endpoint, token) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        tools = (await session.list_tools()).tools
        reviewed = [
            t
            for t in tools
            if t.name == "get_policy"
            and t.inputSchema == CATALOG["get_policy"][1].model_json_schema()
            and t.outputSchema == Results.model_json_schema()
        ]
        if len(reviewed) != 1 or sum(t.name == "get_policy" for t in tools) != 1:
            raise Denied("policy contract required")
        result = await session.call_tool("get_policy", {"id": policy_id})
        if result.isError:
            raise Denied("peer mismatch")
        return len(tools), Results.model_validate(result.structuredContent).model_dump()
