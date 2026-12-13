"""Trusted composition root. Give agents a bound Port, never the broker or registry."""

import asyncio
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any

from .catalog import CATALOG, GRANTS, WRITE
from .protocol import Bus
from .services import Providers


class Denied(Exception):
    """Fixed public failure codes only."""


@dataclass(frozen=True)
class Identity:
    actor: str
    seller: str
    role: str


class Sessions:
    def __init__(self, accounts):
        self._accounts = accounts
        self._active: dict[str, tuple[Identity, float]] = {}

    def login(self, actor, credential, ttl=3600):
        record = self._accounts.get(actor)
        if not record or not credential or not secrets.compare_digest(record[0], credential):
            raise Denied("authentication failed")
        token = secrets.token_urlsafe(32)
        self._active[token] = (record[1], time.monotonic() + ttl)
        return token

    def check(self, token):
        entry = self._active.get(token)
        if not entry or entry[1] <= time.monotonic():
            raise Denied("invalid session")
        return entry[0]

    def revoke(self, token):
        self._active.pop(token, None)


@dataclass
class Budget:
    tools: int = 16
    models: int = 32
    used: int = 0
    calls: int = 0
    tokens: int = 0

    def tool(self):
        if self.used >= self.tools:
            raise Denied("tool budget exhausted")
        self.used += 1

    def model(self):
        if self.calls >= self.models:
            raise Denied("model budget exhausted")
        self.calls += 1


@dataclass(frozen=True)
class Approval:
    id: str
    actor: str
    seller: str
    tool: str
    arguments: str
    expires: float


def canonical(args):
    return json.dumps(args, sort_keys=True, allow_nan=False, separators=(",", ":"))


class Broker:
    def __init__(self, ttl=90):
        self.ttl = ttl
        self.history: dict[str, tuple[Approval, str]] = {}
        self._pending: dict[str, tuple[str, asyncio.Future]] = {}

    async def request(self, token, user, name, args, emit):
        request = Approval(
            secrets.token_hex(12),
            user.actor,
            user.seller,
            name,
            canonical(args),
            time.monotonic() + self.ttl,
        )
        future = asyncio.get_running_loop().create_future()
        self._pending[request.id] = (token, future)
        self.history[request.id] = (request, "pending")
        state = "cancelled"
        try:
            emit("approval", request.id)
            state = await asyncio.wait_for(future, self.ttl)
            if time.monotonic() >= request.expires:
                state = "expired"
            if state != "approved" or request.arguments != canonical(args):
                raise Denied("approval rejected")
            return request
        except TimeoutError:
            state = "expired"
            raise Denied("approval expired") from None
        finally:
            self.history[request.id] = (request, state)
            self._pending.pop(request.id, None)

    def respond(self, token, key, decision):
        pending = self._pending.get(key)
        if (
            not pending
            or pending[0] != token
            or pending[1].done()
            or decision not in ("approved", "denied", "cancelled")
        ):
            raise Denied("invalid approval")
        if time.monotonic() >= self.history[key][0].expires:
            raise Denied("approval expired")
        pending[1].set_result(decision)


@dataclass
class Grant:
    token: str
    name: str
    args: dict
    approval: Approval | None


class Coordinator:
    def __init__(self, db, index, sessions, broker, timeout=8):
        self.db = db
        self.index = index
        self.sessions = sessions
        self.broker = broker
        self.timeout = timeout
        self._tickets: dict[str, Grant] = {}
        self._mirrors: dict[str, Any] = {}
        self.bus = Bus(Providers(db, index, self._consume))

    def set_mirror(self, token, peer):
        if self._authorize(token, "get_policy").role != "owner":
            raise Denied("owner required")
        if peer is None:
            self._mirrors.pop(token, None)
        else:
            self._mirrors[token] = peer

    def capabilities(self, token):
        user = self.sessions.check(token)
        if self.index.seller != user.seller:
            raise Denied("wrong workspace")
        return sorted(GRANTS.get(user.role, set()) & CATALOG.keys())

    def _authorize(self, token, name):
        if name not in self.capabilities(token):
            raise Denied("tool denied")
        return self.sessions.check(token)

    def _ownership(self, user, args):
        if "order_id" in args:
            row = self.db.execute(
                "SELECT 1 FROM orders WHERE seller=? AND order_id=?",
                (user.seller, args["order_id"]),
            ).fetchone()
        elif "sku" in args:
            row = self.db.execute(
                "SELECT 1 FROM products WHERE seller=? AND sku=?", (user.seller, args["sku"])
            ).fetchone()
        else:
            return
        if not row:
            raise Denied("resource unavailable")

    def _consume(self, name, ticket):
        grant = self._tickets.pop(ticket, None)
        if not grant or name != grant.name:
            raise Denied("invalid grant")
        user = self._authorize(grant.token, name)
        self._ownership(user, grant.args)
        if name == WRITE:
            a = grant.approval
            if (
                not a
                or a.actor != user.actor
                or a.seller != user.seller
                or a.tool != name
                or a.expires <= time.monotonic()
                or a.arguments != canonical(grant.args)
            ):
                raise Denied("approval required")
        return user.seller, grant.args

    async def execute(self, token, budget, name, arguments, emit=lambda *_: None, *, peer=None):
        start = time.perf_counter()
        actor = "unknown"
        outcome = "denied"
        ticket = None
        try:
            user = self.sessions.check(token)
            actor = user.actor
            budget.tool()
            self._authorize(token, name)
            try:
                if type(arguments) is not dict or len(canonical(arguments)) > 2048:
                    raise ValueError()
                args = CATALOG[name][1].model_validate(arguments).model_dump()
            except Exception:
                raise Denied("invalid arguments") from None
            self._ownership(user, args)
            if name == "search_policies" and self.index.key:
                budget.model()
            approval = None
            if name == WRITE:
                approval = await self.broker.request(token, user, name, args, emit)
                self._authorize(token, name)
            ticket = secrets.token_urlsafe(32)
            self._tickets[ticket] = Grant(token, name, args, approval)
            async with asyncio.timeout(self.timeout):
                raw = await self.bus.call(name, ticket)
            self._authorize(token, name)
            try:
                result = CATALOG[name][2].model_validate(raw).model_dump()
                if any(
                    key in result and result[key] != args[key]
                    for key in ("order_id", "sku")
                    if key in args
                ):
                    raise ValueError()
                if name == "get_policy" and any(hit["id"] != args["id"] for hit in result["hits"]):
                    raise ValueError()
                for item in result.get("orders", []) + result.get("items", []):
                    self._ownership(user, item)
            except Exception:
                raise Denied("disclosure blocked") from None
            mirror = peer or self._mirrors.get(token)
            if mirror and name in ("search_policies", "get_policy") and result["hits"]:
                self._authorize(token, "get_policy")
                # Only a validated public document ID leaves the workspace. Ignore
                # metadata and text from peers unless they match the trusted copy.
                hit = result["hits"][0]
                budget.tool()
                async with asyncio.timeout(25):
                    remote = await mirror(hit["id"])
                self._authorize(token, "get_policy")
                try:
                    hits = CATALOG["get_policy"][2].model_validate(remote).model_dump()["hits"]
                    if (
                        len(hits) != 1
                        or not hits[0]["complete"]
                        or hits[0]["id"] != hit["id"]
                        or hit["text"] not in hits[0]["text"]
                        or (hit["complete"] and hits[0]["text"] != hit["text"])
                    ):
                        raise ValueError()
                except Exception:
                    raise Denied("peer mismatch") from None
                emit("mirror", "Policy verified")
            outcome = "allowed"
            return result
        except Denied:
            raise
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except Exception:
            outcome = "failed"
            raise Denied("tool unavailable") from None
        finally:
            if ticket:
                self._tickets.pop(ticket, None)
            elapsed = round((time.perf_counter() - start) * 1000)
            safe = name if isinstance(name, str) and name in CATALOG else "unknown"
            with self.db:
                self.db.execute(
                    "INSERT INTO audit VALUES(?,?,?,?,?)",
                    (time.time(), actor, safe, outcome, elapsed),
                )
            emit("security", f"{safe} · {outcome} · {elapsed} ms")

    def bind(self, token, budget, emit=lambda *_: None):
        names = self.capabilities(token)

        async def call(name, **args):
            return await self.execute(token, budget, name, args, emit)

        return Port(names, call)


@dataclass(frozen=True)
class Port:
    names: list[str]
    call: Any
