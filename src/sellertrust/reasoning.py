"""Inspectable assessments and evidence checks. No hidden reasoning is requested."""

import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from .business import coverage, profit
from .catalog import Strict


class Settings(Strict):
    samples: int = Field(default=5, ge=1, le=9)
    threshold: float = Field(default=0.6, ge=0.5, le=1)
    retries: int = Field(default=2, ge=0, le=2)
    tools: int = Field(default=16, ge=1, le=40)
    models: int = Field(default=32, ge=1, le=80)
    k: int = Field(default=3, ge=1, le=10)
    mode: Literal["offline", "live"] = "offline"
    model: str = Field(default="gpt-4.1-mini", pattern=r"^[a-zA-Z0-9._-]{1,80}$")


class Task(Strict):
    kind: Literal["refund", "inventory", "profit", "policy", "proposal"]
    target: str
    topic: str = ""
    quantity: int = 0


TOPICS = {
    "EVD": "evidence requirements photos diagnostic proof",
    "SHP": "shipping delays carrier tracking",
    "DSP": "dispute responses deadline",
    "FEE": "seller fees marketplace percentage",
    "DEF": "defective products exception",
    "RET": "standard returns window",
}
REFORMULATE = {
    "RET": "RET change of mind 30 days",
    "EVD": "EVD proof diagnostic report",
    "SHP": "SHP trace parcel",
    "DSP": "DSP closed disputes",
    "FEE": "FEE rounded percentage",
    "DEF": "DEF 60 days repair replacement",
}


def parse(question):
    if not 0 < len(question.strip()) <= 500:
        raise ValueError("Invalid question length")
    q = question.lower()
    order = re.search(r"\bo-\d{4}\b", q)
    sku = re.search(r"\bsku-\d{2}\b", q)
    if order:
        return Task(kind="refund", target=order[0].upper())
    if sku:
        amount = re.search(r"\bpropose (\d{1,3})\b", q)
        kind: Literal["proposal", "inventory", "profit"] = (
            "proposal"
            if amount
            else "profit"
            if re.search("profit|margin|break.even|cost|revenue", q)
            else "inventory"
        )
        return Task(kind=kind, target=sku[0].upper(), quantity=int(amount[1]) if amount else 0)
    topics = [
        "evidence|proof|photos",
        "ship|carrier|tracking|parcel|delivery delay",
        "dispute|response",
        "fee|commission",
        "defect|fault|broken|laptop",
        "return|refund|window",
    ]
    for topic, pattern in zip(TOPICS, topics, strict=True):
        if re.search(pattern, q):
            return Task(kind="policy", target=topic, topic=TOPICS[topic])
    raise ValueError("Include an order ID, SKU or supported policy topic")


class Assessment(Strict):
    facts: list[str]
    policies: list[str]
    calculations: dict
    missing: list[str]
    recommendation: str
    citations: list[str]
    justification: str
    next_actions: list[str]


@dataclass
class Vote:
    winner: str
    distribution: dict
    agreement: float


def vote(samples, valid, threshold):
    counts: Counter[str] = Counter()
    for item in samples:
        key = "_".join((item or "").strip().lower().split())
        counts[key if key in valid else "invalid"] += 1
    ranked = [(k, v) for k, v in counts.most_common() if k != "invalid"]
    agree = ranked[0][1] / len(samples) if ranked else 0.0
    tied = len(ranked) > 1 and ranked[0][1] == ranked[1][1]
    return Vote(
        ranked[0][0] if agree >= threshold and not tied else "escalate", dict(counts), agree
    )


ACTIONS = {
    "decline": "Decline the return under the applicable time limit.",
    "review": "Offer a repair or replacement review.",
    "accept": "Accept the standard return for processing.",
    "request_evidence": "Request photos or a diagnostic report and proof of delivery.",
    "escalate": "Refer to a human reviewer before taking action.",
    "closed": "Leave the closed dispute unchanged.",
    "policy": "Apply the cited fictional policy.",
    "reorder": "Review replenishment with the supplier.",
    "hold": "Keep current stock and monitor sales.",
    "profitable": "Maintain the price and monitor costs.",
    "loss": "Review pricing against break-even.",
    "proposed": "Local proposal recorded. No purchase was made.",
    "duplicate": "That proposal already exists. No purchase was made.",
}


def expected_refund(order, case):
    if order["status"] == "closed":
        return "closed"
    if case["evidence"] == "conflicting" or case["category"] == "none":
        return "escalate"
    if case["category"] == "defect":
        if case["evidence"] == "missing":
            return "request_evidence"
        return "review" if order["age"] <= 60 else "decline"
    return "accept" if order["age"] <= 30 else "decline"


def required(task, obs):
    if task.kind == "policy":
        return [task.target]
    if task.kind != "refund":
        return []
    if obs.get("get_order", {}).get("status") == "closed":
        return ["DSP"]
    return ["RET"] + (
        ["EVD", "DEF"] if obs.get("get_complaint", {}).get("category") == "defect" else []
    )


def assess(task, obs, docs):
    facts = []
    missing = []
    calc = {}
    refs = [k for k in required(task, obs) if k in docs]
    why = ""
    action = "escalate"
    if task.kind == "refund" and "get_order" in obs and "get_complaint" in obs:
        order, c = obs["get_order"], obs["get_complaint"]
        facts = [
            f"{task.target} · {order['product']} · ${order['price'] / 100:,.2f}",
            f"Delivered {order['delivered']} · {order['age']} days ago",
            f"{c['category'].replace('_', ' ')} · evidence {c['evidence']} · {order['status']}",
        ]
        if c["evidence"] != "verified":
            missing.append("Consistent proof of the claim")
        action = expected_refund(order, c)
        if c["category"] == "defect" and "DEF" not in docs and action == "review":
            action = "decline" if order["age"] > 30 else "accept"
        why = "The standard window is 30 days from delivery."
        if "DEF" in refs:
            why = "Defective products have a 60-day window. Verified evidence is required."
        if order["status"] == "closed":
            why = "Closed cases require manual reopening."
        if c["category"] == "none":
            why = "No complaint is on file."
        if c["evidence"] == "conflicting":
            why = "The evidence conflicts. A human must reconcile it."
    elif task.kind == "policy" and task.target in docs:
        action = "policy"
        why = docs[task.target]["text"]
    elif task.kind == "inventory" and "calculate_stock_coverage" in obs:
        calc = obs["calculate_stock_coverage"]
        stock = obs["get_inventory"]
        lead = obs["get_supplier_lead_time"]
        facts = [
            f"{task.target} · {stock['product']} · {stock['stock']} on hand",
            f"{lead['supplier']} · {lead['lead_days']} days lead time",
        ]
        why = f"{calc['velocity']} units/day · {calc['coverage']} days of cover. Target lead time plus 14 days. Suggested quantity {calc['reorder']}."
        action = "reorder" if calc["reorder"] else "hold"
    elif task.kind == "profit" and "calculate_profit" in obs:
        costs = obs["get_product_costs"]
        calc = obs["calculate_profit"]
        action = "profitable" if calc["profit"] >= 0 else "loss"
        facts = [
            f"{task.target} · revenue ${costs['price'] / 100:.2f} per unit",
            f"Cost ${costs['cost'] / 100:.2f} · shipping ${costs['shipping'] / 100:.2f} · ads ${costs['ads'] / 100:.2f} · fees ${calc['fee'] / 100:.2f}",
        ]
        why = f"Profit ${calc['profit'] / 100:.2f} · margin {calc['margin']}% · break-even ${calc['break_even'] / 100:.2f}."
    elif task.kind == "proposal" and "propose_replenishment" in obs:
        action = "proposed" if obs["propose_replenishment"]["created"] else "duplicate"
        why = f"{task.target} · {task.quantity} units · simulation only."
    else:
        missing.append("Required business observations")
        why = "The available records cannot support a decision."
    return Assessment(
        facts=facts,
        policies=refs,
        calculations=calc,
        missing=missing,
        recommendation=action,
        citations=[f"{k} v{docs[k]['version']} §{docs[k]['part'] + 1}" for k in refs],
        justification=why,
        next_actions=[ACTIONS[action]],
    )


def evaluate(task, obs, docs, a):
    if set(required(task, obs)) - docs.keys():
        return (
            "missing defect exception"
            if "DEF" in required(task, obs) and "DEF" not in docs
            else "missing policy"
        )
    reference = assess(task, obs, docs)
    if a.citations != reference.citations or a.policies != reference.policies:
        return "invalid citation"
    if task.kind == "refund":
        case = obs["get_complaint"]
        if obs["get_dispute_status"]["status"] != obs["get_order"]["status"]:
            return "contradictory evidence"
        if case["evidence"] == "conflicting" and a.recommendation != "escalate":
            return "contradictory evidence"
        if case["evidence"] == "missing" and a.recommendation not in (
            "request_evidence",
            "escalate",
        ):
            return "missing evidence"
        if expected_refund(obs["get_order"], case) != a.recommendation:
            return "unsupported recommendation"
    if task.kind == "inventory":
        if a.calculations != coverage(
            obs["get_inventory"]["stock"],
            obs["get_sales_history"]["units"],
            30,
            obs["get_supplier_lead_time"]["lead_days"],
        ):
            return "incorrect calculation"
    if task.kind == "profit" and a.calculations != profit(obs["get_product_costs"]):
        return "incorrect calculation"
    if a.recommendation != reference.recommendation:
        return "unsupported recommendation"
    return ""
