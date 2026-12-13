"""MCP SDK servers. Private services have no standalone entry point."""

import asyncio
from contextlib import AsyncExitStack

from mcp import types
from mcp.server import Server
from mcp.shared.memory import create_connected_server_and_client_session

from .catalog import CATALOG


def private_server(group, provider):
    server = Server("sellertrust-" + group.lower())
    names = {n for n, s in CATALOG.items() if s[0] == group}

    @server.list_tools()
    async def discover():
        return [
            types.Tool(
                name=n,
                inputSchema={
                    "type": "object",
                    "properties": {"ticket": {"type": "string"}},
                    "required": ["ticket"],
                    "additionalProperties": False,
                },
            )
            for n in sorted(names)
        ]

    @server.call_tool(validate_input=False)
    async def invoke(name, arguments):
        try:
            if name in names and set(arguments) == {"ticket"}:
                return await provider.dispatch(name, arguments["ticket"])
        except Exception:
            pass
        raise ValueError("Request rejected")

    return server


class Bus:
    def __init__(self, provider):
        self.provider = provider
        self.stack = AsyncExitStack()
        self.sessions = {}

    async def __aenter__(self):
        self.stop = asyncio.Event()
        ready = asyncio.get_running_loop().create_future()
        self.worker = asyncio.create_task(self._run(ready))
        try:
            await ready
        except BaseException:
            self.stop.set()
            await self.worker
            raise
        return self

    async def _run(self, ready):
        # AnyIO requires opening and closing all four contexts in the same task.
        try:
            for group in sorted({s[0] for s in CATALOG.values()}):
                client = await self.stack.enter_async_context(
                    create_connected_server_and_client_session(private_server(group, self.provider))
                )
                self.sessions[group] = client
            await self.discover()
            ready.set_result(True)
            await self.stop.wait()
        except BaseException as exc:
            if not ready.done():
                ready.set_exception(exc)
            else:
                raise
        finally:
            await self.stack.aclose()

    async def __aexit__(self, *exc):
        self.stop.set()
        await self.worker

    async def discover(self):
        names = {}
        for group, client in self.sessions.items():
            tools = await client.list_tools()
            names[group] = [t.name for t in tools.tools]
            if set(names[group]) != {n for n, s in CATALOG.items() if s[0] == group}:
                raise ValueError("Unexpected catalog")
        return names

    async def call(self, name, ticket):
        result = await self.sessions[CATALOG[name][0]].call_tool(name, {"ticket": ticket})
        if result.isError or result.structuredContent is None:
            raise ValueError("Service unavailable")
        return result.structuredContent
