"""Async application service. All SQLite and SDK objects live on the worker thread."""

import asyncio
import json
import threading
from contextlib import closing, suppress
from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .business import connect
from .external import register, test_peer
from .gateway import Budget, Denied
from .models import Live, Offline
from .rag import Index
from .reasoning import Settings
from .runtime import credential, home, workspace


def reindex(base, seller, action, path, size, overlap, key):
    with closing(connect(base / "seller.db")) as db:
        idx = Index(db, seller)
        if action == "add":
            idx.add(Path(path))
        if action == "remove":
            idx.remove(path)
        return idx.rebuild(size, overlap, key)


class Studio(QObject):
    changed = Signal(str, object)

    def __init__(self, path=None):
        super().__init__()
        self.base = path or home()
        self.loop = asyncio.new_event_loop()
        self.worker_thread = threading.Thread(target=self.worker, daemon=True)
        self.ready = False

    def worker(self):
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self.run())
        except Exception:
            self.changed.emit("error", "Workspace unavailable. Check storage and restart.")
        finally:
            self.loop.close()

    async def run(self):
        self.done = asyncio.Event()
        self.maintenance = asyncio.Lock()
        async with workspace(self.base) as self.h:
            self.sid = self.h.create()
            self.ready = True
            await self.dispatch("refresh", None)
            await self.done.wait()
            self.ready = False
            self.h.terminate(self.sid)
            tasks = list(self.jobs)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    def start(self):
        self.jobs: set[asyncio.Task] = set()
        self.worker_thread.start()

    def stop(self):
        if self.worker_thread.is_alive():

            def shutdown():
                self.done.set()

            with suppress(RuntimeError):
                self.loop.call_soon_threadsafe(shutdown)
            self.worker_thread.join(3)

    def send(self, op, value=None):
        def schedule():
            if self.ready:
                task = asyncio.create_task(self.dispatch(op, value))
                self.jobs.add(task)
                task.add_done_callback(self.jobs.discard)

        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(schedule)

    def approvals(self):
        self.changed.emit(
            "approvals",
            [
                (asdict(a), status)
                for a, status in reversed(list(self.h.gateway.broker.history.values()))
            ],
        )

    async def dispatch(self, op, value):
        h = self.h
        g = h.gateway
        signal = self.changed.emit
        try:
            h.capabilities()
            if g.sessions.check(h.token).role != "owner":
                raise Denied("local workspace owner required")
            port = g.bind(h.token, Budget())
            if op == "refresh":
                orders = (await port.call("list_orders"))["orders"]
                inventory = (await port.call("list_inventory"))["items"]
                signal("snapshot", (orders, inventory, await g.bus.discover()))
                self.approvals()
                signal("memory", h.memory.entries())
                path = self.base / "peers.json"
                signal("peers", json.loads(path.read_text()) if path.exists() else [])
                signal(
                    "uploads",
                    [
                        r[0]
                        for r in g.db.execute(
                            "SELECT id FROM uploads WHERE seller=?", (g.index.seller,)
                        )
                    ],
                )
            elif op == "detail":
                signal("detail", (value, await port.call("get_complaint", order_id=value)))
            elif op == "ask":
                turn = h.start(self.sid, value)
                async for event in h.events(self.sid):
                    signal("event", event)
                    if event.kind == "approval":
                        self.approvals()
                with suppress(asyncio.CancelledError):
                    await turn
                self.approvals()
                signal("memory", h.memory.entries())
            elif op == "cancel":
                h.cancel(self.sid)
            elif op == "respond":
                h.respond(*value)
            elif op == "clear":
                h.memory.clear()
                signal("memory", [])
            elif op == "configure":
                values, key = value
                settings = Settings(**values)
                if self.sid in h.active and not h.active[self.sid].done():
                    raise Denied("wait for the active turn")
                if key:
                    await asyncio.to_thread(credential, key)
                model = (
                    Live(await asyncio.to_thread(credential), settings.model)
                    if settings.mode == "live"
                    else Offline()
                )
                h.model = model
                h.settings = settings
                if settings.mode == "offline":
                    g.index.key = None
                signal("mode", model.label)
            elif op == "search":
                signal("documents", g.index.search(value, h.settings.k, viewer=True))
            elif op == "index":
                action, path, size, overlap, hosted = value
                if hosted and h.settings.mode != "live":
                    raise Denied("enable live mode first")
                async with self.maintenance:
                    provider = h.model
                    token = provider.key if hosted else None
                    count = await asyncio.to_thread(
                        reindex, self.base, g.index.seller, action, path, size, overlap, token
                    )
                    if h.model is provider:
                        g.index.key = token
                    await self.dispatch("refresh", None)
                    signal("notice", f"Indexed {count} passages")
            elif op == "register":
                register(self.base, value)
                await self.dispatch("refresh", None)
            elif op == "test":
                signal("test", await test_peer(h, self.base, *value))
            elif op == "disconnect":
                g.set_mirror(h.token, None)
                signal("test", "Local policies only")
        except Denied as exc:
            signal("error", str(exc))
        except Exception:
            signal("error", "Operation failed. Check configuration, credentials or file format.")
        finally:
            if op == "ask":
                signal("idle", None)
