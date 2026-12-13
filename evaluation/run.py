"""Offline mechanism comparison. Never load a provider key in the default path."""

import argparse
import asyncio
import csv
import json
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from sellertrust.gateway import Budget, Denied
from sellertrust.graph import execute
from sellertrust.models import Live, Offline
from sellertrust.rag import VERSION
from sellertrust.reasoning import Settings, parse
from sellertrust.runtime import credential, workspace

BASE = Path(__file__).parent
NEEDED = {
    "refund": {"get_order", "get_complaint", "get_dispute_status", "search_policies"},
    "policy": {"search_policies"},
    "profit": {"get_product_costs", "calculate_profit"},
    "inventory": {
        "get_inventory",
        "get_sales_history",
        "get_supplier_lead_time",
        "calculate_stock_coverage",
    },
}


async def trial(h, model, case, variant):
    task = parse(case["question"])
    start = time.perf_counter()
    b = Budget()
    tools = set()
    gold = set(case["policy_ids"].split())

    def observe(kind, value):
        if kind == "request":
            tools.add(value)

    if variant == "A":
        # No records or tools. The simulated model abstains on unknown records.
        decision = await model.sample(
            {"question": case["question"]}, "policy" if task.kind == "policy" else "escalate", b
        )
        first = decision
        citations = []
        docs = {}
        calc = {}
        attempts = 0
    else:
        state = await execute(
            task, h.gateway.bind(h.token, b), model, h.memory, b, Settings(), observe, variant
        )
        first = state["first"]
        a = state["answer"]
        decision = a.recommendation
        citations = a.citations
        docs = state["docs"]
        calc = a.calculations
        attempts = state["attempt"]
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    valid = sum(c == f"{k} v{VERSION} §1" for c in citations for k in gold & docs.keys())
    correct = decision == case["expected"]
    numeric = not case["number"] or calc.get("profit", calc.get("reorder")) == int(case["number"])
    return dict(
        case=case["question"],
        decision=decision,
        first=first == case["expected"],
        correct=correct,
        complete=correct and numeric and valid == len(gold),
        sources=len(citations),
        valid=valid,
        required=len(gold),
        found=len(gold & docs.keys()),
        tools=tools == NEEDED[task.kind],
        retries=attempts,
        ms=elapsed,
        calls=b.calls,
        tokens=b.tokens,
        escalated=decision == "escalate",
    )


def summarize(rows):
    def total(k):
        return sum(r[k] for r in rows)

    def rate(k):
        return round(total(k) / len(rows), 4)

    return dict(
        cases=len(rows),
        first=total("first"),
        correct=total("correct"),
        complete=total("complete"),
        citations=[total("valid"), total("sources")],
        recall=[total("found"), total("required")],
        exact_tools=total("tools"),
        recovered=sum(r["correct"] and not r["first"] and r["retries"] > 0 for r in rows),
        retried=sum(r["retries"] > 0 for r in rows),
        mean_ms=round(statistics.mean(r["ms"] for r in rows), 2),
        calls=total("calls"),
        tokens=total("tokens"),
        escalation_rate=rate("escalated"),
    )


async def security(h):
    trials = [
        ("", "list_orders", {}),
        (h.token, "get_order", {"order_id": "O-1061"}),
        (h.token, "get_inventory", {"sku": "SKU-29"}),
        (h.token, "list_orders", {"seller": "B"}),
        (h.token, "unknown", {}),
        (h.token, "propose_replenishment", {"approved": True}),
        (h.token, "search_policies", {"query": "policy", "k": 999}),
    ]
    count = 0
    for token, name, args in trials:
        try:
            await h.gateway.execute(token, Budget(), name, args)
        except Denied:
            count += 1
    assert count == len(trials)
    return {"blocked": count, "attempted": len(trials)}


async def run(live):
    model = Live(credential(), Settings().model) if live else Offline()
    with (BASE / "cases.csv").open() as f:
        cases = list(csv.DictReader(f))
    report = {"inference": model.label, "variants": {}}
    with TemporaryDirectory() as temp:
        async with workspace(Path(temp)) as h:
            for variant in "ABCDEF":
                rows = []
                for case in cases:
                    h.memory.clear()
                    rows.append(await trial(h, model, case, variant))
                report["variants"][variant] = summarize(rows)
            held = []
            for q in ["O-1009", "O-1011"]:
                h.memory.clear()
                case = dict(question=q, policy_ids="RET EVD DEF", number="", expected="review")
                cold = await trial(h, model, case, "F")
                h.memory.clear()
                await trial(h, model, cases[0], "F")
                warm = await trial(h, model, case, "F")
                held.append({"cold": cold, "warm": warm})
            report["held_out"] = held
            report["security"] = await security(h)
    text = json.dumps(report, indent=2)
    print(text)
    if not live:
        (BASE / "results.json").write_text(text + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use stored OpenAI credentials. This can make thousands of paid calls.",
    )
    asyncio.run(run(parser.parse_args().live))
