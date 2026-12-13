import asyncio
import json

import pytest

from sellertrust.catalog import WRITE
from sellertrust.gateway import Budget, Denied

ORDER = {"order_id": "O-1001"}
WRITE_ARGS = {"sku": "SKU-01", "quantity": 33}


async def test_auth(desk):
    g, t = desk
    with pytest.raises(Denied):
        g.sessions.login("owner", "forged")
    g.sessions.revoke(t)
    for token in ("", t, "forged"):
        with pytest.raises(Denied):
            await g.execute(token, Budget(), "list_orders", {})


@pytest.mark.parametrize(
    "role,tool,args",
    [
        ("owner", "get_order", {"order_id": "O-1061"}),
        ("owner", "get_inventory", {"sku": "SKU-20"}),
        ("support", "calculate_margin", {"sku": "SKU-01"}),
        ("read-only", WRITE, WRITE_ARGS),
        ("read-only", "list_inventory", {}),
        ("support", "list_inventory", {}),
        ("analyst", "get_complaint", ORDER),
        ("owner", "get_order", dict(ORDER, seller="B")),
        ("owner", "get_order", {"order_id": "' OR 1=1"}),
        ("owner", "search_policies", {"query": "a" * 2100}),
        ("owner", "search_policies", {"query": "x", "k": "5"}),
        ("owner", WRITE, dict(WRITE_ARGS, approved=True)),
        ("owner", "unreviewed", {}),
    ],
)
async def test_denials(desk, role, tool, args):
    g, _ = desk
    with pytest.raises(Denied):
        await g.execute(g.sessions.login(role, "pass"), Budget(), tool, args)


async def test_privacy_and_limits(desk, monkeypatch):
    g, t = desk
    b = Budget(1)
    data = await g.execute(t, b, "list_orders", {})
    assert len(data["orders"]) == 60
    assert all(
        v not in json.dumps(data) for v in ("email", "example.invalid", "payment", "address")
    )
    with pytest.raises(Denied, match="budget"):
        await g.execute(t, b, "list_orders", {})

    async def leak(*args):
        return dict(data, secret="api-secret")

    monkeypatch.setattr(g.bus, "call", leak)
    with pytest.raises(Denied, match="disclosure"):
        await g.execute(t, Budget(), "list_orders", {})
    with pytest.raises(Denied):
        await g.execute(t, Budget(), "api-secret", {})
    assert "api-secret" not in repr([tuple(r) for r in g.db.execute("SELECT * FROM audit")])


async def test_protocol_and_bypass(desk):
    g, t = desk
    assert len(await g.bus.discover()) == 4
    for tool in (WRITE, "get_order"):
        with pytest.raises(ValueError):
            await g.bus.call(tool, "fake")
        with pytest.raises(Denied):
            await g.bus.provider.dispatch(tool, "fake")
    assert (await g.execute(t, Budget(), "get_order", ORDER))["age"] == 35


async def pending(g, t):
    task = asyncio.create_task(g.execute(t, Budget(), WRITE, WRITE_ARGS))
    await asyncio.sleep(0)
    return task, list(g.broker.history)[-1]


async def test_binding_and_replay(desk):
    g, t = desk
    for created in (True, False):
        task, key = await pending(g, t)
        assert not task.done()
        with pytest.raises(Denied):
            g.broker.respond(g.sessions.login("owner", "pass"), key, "approved")
        g.broker.respond(t, key, "approved")
        assert (await task)["created"] is created
        with pytest.raises(Denied):
            g.broker.respond(t, key, "approved")


async def test_tampering(desk, monkeypatch):
    g, t = desk
    original = g.bus.call

    async def change(name, ticket):
        g._tickets[ticket].args["quantity"] = 200
        return await original(name, ticket)

    monkeypatch.setattr(g.bus, "call", change)
    task, key = await pending(g, t)
    g.broker.respond(t, key, "approved")
    with pytest.raises(Denied):
        await task
    assert not g.db.execute("SELECT 1 FROM proposals").fetchone()


async def test_expired_denied_revoked(desk):
    g, t = desk
    g.broker.ttl = 0.01
    with pytest.raises(Denied, match="expired"):
        await g.execute(t, Budget(), WRITE, WRITE_ARGS)
    g.broker.ttl = 5
    for decision in ("cancelled", "denied", "approved"):
        task, key = await pending(g, t)
        g.broker.respond(t, key, decision)
        if decision == "approved":
            g.sessions.revoke(t)
        with pytest.raises(Denied):
            await task
    assert not g.db.execute("SELECT 1 FROM proposals").fetchone()
