"""Session and turn lifecycle, independent of the inference provider."""

import asyncio
import secrets
import time
from dataclasses import dataclass
from typing import Any, Protocol

from .gateway import Budget, Denied
from .graph import execute
from .models import Offline
from .reasoning import Settings, parse


@dataclass
class Event:
    kind: str
    value: Any


class Harness(Protocol):
    def create(self) -> str: ...
    def resume(self, sid: str) -> list[Event]: ...
    def start(self, sid: str, question: str) -> asyncio.Task: ...
    def events(self, sid: str) -> Any: ...
    def cancel(self, sid: str) -> None: ...
    def terminate(self, sid: str) -> None: ...
    def capabilities(self) -> list[str]: ...
    def respond(self, key: str, decision: str) -> None: ...


class NativeLangGraphHarness:
    def __init__(self, coordinator, token, memory, settings=None, model=None):
        self.gateway = coordinator
        self.token = token
        self.memory = memory
        self.settings = settings or Settings()
        self.model = model or Offline()
        self.history: dict[str, list[Event]] = {}
        self._owners: dict[str, str] = {}
        self.queues: dict[str, asyncio.Queue] = {}
        self.active: dict[str, asyncio.Task] = {}

    def capabilities(self):
        return self.gateway.capabilities(self.token)

    def create(self):
        self.capabilities()
        sid = secrets.token_hex(16)
        self.history[sid] = []
        self._owners[sid] = self.token
        return sid

    def resume(self, sid):
        self.capabilities()
        if sid not in self.history or self._owners.get(sid) != self.token:
            raise Denied("invalid conversation")
        return list(self.history[sid])

    def start(self, sid, question):
        self.resume(sid)
        if sid in self.active and not self.active[sid].done():
            raise Denied("turn active")
        queue: asyncio.Queue = asyncio.Queue()
        self.queues[sid] = queue

        def emit(kind, value):
            event = Event(kind, value)
            queue.put_nowait(event)
            if sid in self.history:
                self.history[sid].append(event)

        async def run():
            begin = time.perf_counter()
            budget = Budget(self.settings.tools, self.settings.models)
            try:
                emit("start", self.model.label)
                task = parse(question)
                state = await execute(
                    task,
                    self.gateway.bind(self.token, budget, emit),
                    self.model,
                    self.memory,
                    budget,
                    self.settings,
                    emit,
                )
                a = state["answer"]
                for line in [*a.facts, a.justification, *a.next_actions, *a.missing]:
                    emit("answer", line)
                    await asyncio.sleep(0)
                if a.citations:
                    emit("sources", " · ".join(a.citations))
                return state
            except asyncio.CancelledError:
                emit("cancelled", "Turn cancelled")
                raise
            except Denied as exc:
                emit("error", str(exc))
            except Exception:
                emit(
                    "error",
                    "Unable to complete turn. Check the ID, policy topic and provider settings.",
                )
            finally:
                emit(
                    "usage",
                    dict(
                        tools=budget.used,
                        models=budget.calls,
                        tokens=budget.tokens,
                        ms=round(1000 * (time.perf_counter() - begin)),
                    ),
                )

        work = asyncio.create_task(run())
        self.active[sid] = work
        work.add_done_callback(lambda _: queue.put_nowait(None))
        return work

    async def events(self, sid):
        self.resume(sid)
        queue = self.queues[sid]
        while (item := await queue.get()) is not None:
            yield item

    def respond(self, key, decision):
        self.capabilities()
        self.gateway.broker.respond(self.token, key, decision)

    def cancel(self, sid):
        if sid in self.active:
            self.active[sid].cancel()

    def terminate(self, sid):
        self.cancel(sid)
        self.active.pop(sid, None)
        self.history.pop(sid, None)
        self._owners.pop(sid, None)
        self.queues.pop(sid, None)
