"""A bounded ReAct graph. Each observation changes the eligible next actions."""

import asyncio
from typing import Any

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from typing_extensions import TypedDict

from .catalog import WRITE
from .gateway import Denied
from .reasoning import ACTIONS, REFORMULATE, TOPICS, Assessment, assess, evaluate, required, vote


class State(TypedDict, total=False):
    obs: dict
    docs: dict
    request: tuple
    attempt: int
    issue: str
    correction: str
    answer: Assessment
    first: str
    recovered: bool
    validated: bool
    distribution: dict
    iterations: int


def choices(task, state, settings, remembered, variant):
    obs = state["obs"]
    docs = state["docs"]
    args = {"sku": task.target}
    calls: dict[str, dict] = {}
    if task.kind == "proposal":
        calls = {WRITE: dict(args, quantity=task.quantity)}
    if task.kind == "profit":
        calls = {n: args for n in ["get_product_costs", "calculate_profit"]}
    if task.kind == "inventory":
        calls = {
            n: args
            for n in [
                "get_inventory",
                "get_sales_history",
                "get_supplier_lead_time",
                "calculate_stock_coverage",
            ]
        }
    if task.kind == "refund":
        calls = {
            n: {"order_id": task.target}
            for n in ["get_order", "get_complaint", "get_dispute_status"]
        }
    pending = {k: v for k, v in calls.items() if k not in obs}
    if pending:
        return pending
    needed = required(task, obs)
    if variant == "B" and task.kind == "refund":
        needed = ["RET"]
    # Reproduce a narrow first search on late defects. Verified memory broadens it.
    if (
        task.kind == "refund"
        and "DEF" in needed
        and obs["get_order"]["age"] > 30
        and not state["attempt"]
        and not remembered
        and variant != "B"
    ):
        needed = ["RET"]
    for doc in needed:
        if doc in docs:
            continue
        searches = obs.get("searched", []).count(doc)
        if searches == 1 and doc not in obs.get("partial", []) and variant != "B":
            return {"search_policies": {"query": REFORMULATE[doc], "k": min(10, settings.k * 2)}}
        if searches:
            return {"get_policy": {"id": doc}}
        return {"search_policies": {"query": TOPICS[doc], "k": settings.k}}
    return {}


def build(task, port, model, memory, budget, settings, emit, variant="F"):
    remembered = variant == "F" and bool(memory.entries(task.kind))
    if remembered:
        emit("memory", "Verified lesson · include defect and evidence policies")

    def context(state):
        return {
            "task": task.model_dump(),
            "observations": state["obs"],
            "fictional_policies": state["docs"],
            "feedback": state.get("correction", ""),
        }

    async def plan(state: State):
        if state["iterations"] >= 24:
            raise Denied("iteration limit")
        options = choices(task, state, settings, remembered, variant)
        if not options:
            return {"request": ()}
        names = [n for n in options if n in port.names]
        if not names:
            raise Denied("tool denied")
        name = (
            names[0]
            if variant == "B" or task.kind == "proposal"
            else await model.choose(names, context(state), budget)
        )
        if name not in names:
            raise Denied("tool denied")
        return {"request": (name, options[name]), "iterations": state["iterations"] + 1}

    async def act(state: State):
        name, args = state["request"]
        emit("request", name)
        try:
            result = await port.call(name, **args)
        except Denied as exc:
            if str(exc) != "tool unavailable" or name == WRITE:
                raise
            return {"issue": "recoverable tool failure"}
        obs = dict(state["obs"])
        docs = dict(state["docs"])
        if "hits" in result:
            target = args.get("id") or next(
                k for k, v in TOPICS.items() if args["query"] in (v, REFORMULATE[k])
            )
            obs["searched"] = [*obs.get("searched", []), target]
            hits = result["hits"]
            emit(
                "retrieval",
                ", ".join(f"{h['id']} ({h['score']:.2f})" for h in hits) or "No matches",
            )
            # Admit only matching passages. Fetch full text if the index split a rule.
            selected = [h for h in hits if h["id"] == target]
            if selected and (
                name == "get_policy"
                or len(selected) == 1
                and selected[0]["part"] == 0
                and selected[0]["complete"]
            ):
                docs[target] = {**selected[0], "text": " ".join(h["text"] for h in selected)}
            elif name == "get_policy":
                return {"issue": "missing policy"}
            elif selected:
                obs["partial"] = [*obs.get("partial", []), target]
        else:
            obs[name] = result
            emit("observation", result)
        return {"obs": obs, "docs": docs, "issue": ""}

    async def reason(state: State):
        a = assess(task, state["obs"], state["docs"])
        decision = a.recommendation
        dist = {}
        issue = ""
        if task.kind == "refund":
            count = settings.samples if variant in ("E", "F") else 1
            if variant in ("B", "C"):
                # Offline single-pass baseline applies the retrieved window only.
                # Both variants share the same rule and differ in their search plan.
                age = state["obs"]["get_order"]["age"]
                if "DSP" in state["docs"]:
                    decision = "closed"
                elif "DEF" in state["docs"]:
                    decision = "review" if age <= 60 else "decline"
                else:
                    decision = "accept" if age <= 30 else "decline"

            async def sample():
                try:
                    return await model.sample(context(state), decision, budget)
                except Denied:
                    raise
                except Exception:
                    return None

            if budget.models - budget.calls < count:
                raise Denied("model budget exhausted")
            samples = await asyncio.gather(*(sample() for _ in range(count)))
            valid = set(ACTIONS) if variant in ("B", "C") else {decision}
            result = vote(samples, valid, settings.threshold)
            dist = result.distribution
            decision = result.winner
            emit("votes", {"counts": dist, "agreement": result.agreement})
            if result.agreement < settings.threshold:
                issue = "low agreement"
            a = a.model_copy(
                update={"recommendation": decision, "next_actions": [ACTIONS[decision]]}
            )
        emit("assessment", a.model_dump())
        return {
            "answer": a,
            "first": state.get("first", decision),
            "issue": issue,
            "distribution": dist,
        }

    async def check(state: State):
        issue = state["issue"] or evaluate(task, state["obs"], state["docs"], state["answer"])
        emit("validation", issue or "Evidence and rules verified")
        return {"issue": issue, "validated": not issue}

    async def reflect(state: State):
        issue = state["issue"]
        correction = {
            "missing defect exception": "Retrieve EVD and DEF before applying the standard window.",
            "recoverable tool failure": "Retry the incomplete read.",
            "low agreement": "Resample against verified evidence.",
        }.get(issue, "Recheck facts and references.")
        emit(
            "reflexion", {"attempt": state["attempt"] + 1, "issue": issue, "correction": correction}
        )
        obs = state["obs"]
        if issue == "incorrect calculation":
            obs = {n: v for n, v in obs.items() if not n.startswith("calculate_")}
        elif issue == "contradictory evidence":
            obs = {n: v for n, v in obs.items() if n not in ("get_order", "get_dispute_status")}
        return {
            "attempt": state["attempt"] + 1,
            "correction": correction,
            "issue": "",
            "obs": obs,
            "recovered": state.get("recovered", False) or issue == "missing defect exception",
        }

    async def finish(state: State):
        if state["issue"]:
            if variant == "F" or "answer" not in state:
                return {
                    "answer": Assessment(
                        facts=[],
                        policies=[],
                        calculations={},
                        missing=[state["issue"]],
                        recommendation="escalate",
                        citations=[],
                        justification="Validation incomplete. " + state["issue"] + ".",
                        next_actions=[ACTIONS["escalate"]],
                    ),
                    "validated": False,
                }
        elif (
            variant == "F"
            and state.get("recovered")
            and state.get("validated")
            and state["answer"].recommendation == "review"
        ):
            memory.verified_exception()
            emit("memory", "Verified correction saved for 30 days")
        return {}

    def after_check(state):
        return (
            "reflect"
            if state["issue"] and variant == "F" and state["attempt"] < settings.retries
            else "finish"
        )

    g = StateGraph(State)
    g.add_node("plan", plan)
    g.add_node("act", act)
    g.add_node("assess", reason)
    g.add_node("evaluate", check)
    g.add_node("reflect", reflect)
    g.add_node("finish", finish)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", lambda state: "act" if state["request"] else "assess")
    g.add_conditional_edges("act", lambda state: after_check(state) if state["issue"] else "plan")
    g.add_edge("assess", "evaluate")
    g.add_conditional_edges("evaluate", after_check)
    g.add_edge("reflect", "plan")
    g.add_edge("finish", END)
    return g.compile()


async def execute(*args: Any, **kwargs: Any):
    with tracing_context(enabled=False):
        graph = build(*args, **kwargs)
        return await graph.ainvoke(
            {"obs": {}, "docs": {}, "issue": "", "iterations": 0, "attempt": 0},
            config={"recursion_limit": 70},
        )
