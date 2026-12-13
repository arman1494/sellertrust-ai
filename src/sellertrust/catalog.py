"""Reviewed contracts. Permissions never come from upstream annotations."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


class OrderKey(Strict):
    order_id: str = Field(pattern=r"^O-[0-9]{4}$")


class ProductKey(Strict):
    sku: str = Field(pattern=r"^SKU-[0-9]{2}$")


class Proposal(ProductKey):
    quantity: int = Field(ge=1, le=500)


class Search(Strict):
    query: str = Field(min_length=1, max_length=250)
    k: int = Field(default=3, ge=1, le=10)


PolicyId = Literal["RET", "EVD", "DEF", "SHP", "DSP", "FEE"]


class Document(Strict):
    id: PolicyId


class Passage(Document):
    complete: bool
    version: Literal["2026.1"]
    source: str = Field(pattern=r"^(RET|EVD|DEF|SHP|DSP|FEE)\.md$")
    part: int = Field(ge=0)
    text: str = Field(max_length=4000)
    score: float = Field(ge=-1, le=1)


class Results(Strict):
    hits: list[Passage] = Field(max_length=10)


class Status(Strict):
    status: Literal["open", "closed", "none"]


class Order(OrderKey, ProductKey, Status):
    product: str = Field(max_length=80)
    price: int
    delivered: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    age: int = Field(ge=0)


class Orders(Strict):
    orders: list[Order] = Field(max_length=100)


class Complaint(Strict):
    category: Literal["defect", "changed_mind", "none"]
    evidence: Literal["verified", "conflicting", "missing"]


Count = Annotated[int, Field(ge=0)]


class Stock(ProductKey):
    product: str = Field(max_length=80)
    stock: Count


class Lead(Strict):
    supplier: str = Field(max_length=60)
    lead_days: Count


class History(Strict):
    units: Count
    days: Literal[30]


class Coverage(Strict):
    velocity: float
    coverage: float | None
    reorder: Count


class Item(Stock, Lead, Coverage):
    units: Count


class Items(Strict):
    items: list[Item] = Field(max_length=30)


class Costs(Strict):
    price: Count
    cost: Count
    shipping: Count
    ads: Count
    fee_pct: Count


class Margin(Strict):
    margin: float


class Profit(Margin):
    profit: int
    fee: Count
    break_even: Count


class Receipt(Strict):
    created: bool


WRITE = "propose_replenishment"
CATALOG: dict[str, tuple[str, type[Strict], type[Strict]]] = {
    "get_order": ("Orders", OrderKey, Order),
    "list_orders": ("Orders", Strict, Orders),
    "get_complaint": ("Orders", OrderKey, Complaint),
    "get_dispute_status": ("Orders", OrderKey, Status),
    "get_inventory": ("Inventory", ProductKey, Stock),
    "list_inventory": ("Inventory", Strict, Items),
    "get_supplier_lead_time": ("Inventory", ProductKey, Lead),
    "get_sales_history": ("Inventory", ProductKey, History),
    "calculate_stock_coverage": ("Inventory", ProductKey, Coverage),
    WRITE: ("Inventory", Proposal, Receipt),
    "get_product_costs": ("Finance", ProductKey, Costs),
    "calculate_profit": ("Finance", ProductKey, Profit),
    "calculate_margin": ("Finance", ProductKey, Margin),
    "get_policy": ("Knowledge", Document, Results),
    "search_policies": ("Knowledge", Search, Results),
}
# Explicit sets so adding a tool never grants an existing role access by default.
PUBLIC = {"search_policies", "get_policy"}
BASIC = PUBLIC | {"get_inventory"}
SUPPORT = BASIC | {"get_order", "list_orders", "get_complaint", "get_dispute_status"}
ANALYST = BASIC | {
    "list_inventory",
    "get_sales_history",
    "get_supplier_lead_time",
    "calculate_stock_coverage",
    "get_product_costs",
    "calculate_profit",
    "calculate_margin",
}
GRANTS = {
    "owner": SUPPORT | ANALYST | {WRITE},
    "support": SUPPORT,
    "analyst": ANALYST,
    "read-only": BASIC,
}
