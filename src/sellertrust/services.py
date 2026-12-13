"""Private provider implementation. Only reachable by consuming a coordinator grant."""

import asyncio

from .business import coverage, profit
from .rag import vectors

ORDER = """SELECT order_id,sku,product,price,delivered,age,coalesce(status,'none') status FROM orders
 JOIN products USING(seller,sku) LEFT JOIN disputes USING(order_id) WHERE seller=?"""
STOCK = """SELECT sku,product,stock,name supplier,lead_days,
 (SELECT SUM(units) FROM (SELECT units FROM sales WHERE sales.sku=products.sku ORDER BY day DESC LIMIT 30)) units
 FROM products JOIN suppliers ON suppliers.id=products.supplier_id WHERE seller=?"""


class Providers:
    def __init__(self, db, index, consume):
        self.db = db
        self.index = index
        self.consume = consume

    async def dispatch(self, tool, ticket):
        seller, args = self.consume(tool, ticket)
        db = self.db

        def row(sql, *values):
            return dict(db.execute(sql, (seller, *values)).fetchone())

        if tool == "list_orders":
            return {
                "orders": [dict(r) for r in db.execute(ORDER + " ORDER BY order_id", (seller,))]
            }
        if tool == "get_order":
            return row(ORDER + " AND order_id=?", args["order_id"])
        if tool in ("get_complaint", "get_dispute_status"):
            r = db.execute(
                """SELECT category,evidence,status FROM disputes JOIN orders USING(order_id)
            WHERE seller=? AND order_id=?""",
                (seller, args["order_id"]),
            ).fetchone()
            if tool == "get_dispute_status":
                return {"status": r["status"] if r else "none"}
            return dict(
                category=r["category"] if r else "none", evidence=r["evidence"] if r else "missing"
            )
        if tool == "search_policies":
            vector = None
            if self.index.key:
                vector = (await asyncio.to_thread(vectors, [args["query"]], self.index.key))[0]
            return {"hits": self.index.search(args["query"], args["k"], vector=vector)}
        if tool == "get_policy":
            return {"hits": self.index.search("", doc=args["id"])}
        if tool == "list_inventory":
            items = []
            for record in db.execute(STOCK + " ORDER BY sku", (seller,)):
                item = dict(record)
                item.update(coverage(item["stock"], item["units"], 30, item["lead_days"]))
                items.append(item)
            return {"items": items}
        sku = args["sku"]
        if tool == "propose_replenishment":
            with db:
                cur = db.execute(
                    "INSERT OR IGNORE INTO proposals VALUES(?,?,?)", (seller, sku, args["quantity"])
                )
            return {"created": bool(cur.rowcount)}
        if tool in ("get_product_costs", "calculate_profit", "calculate_margin"):
            costs = row(
                "SELECT price,cost,shipping,ads,fee_pct FROM products WHERE seller=? AND sku=?", sku
            )
            if tool == "get_product_costs":
                return costs
            result = profit(costs)
            if tool == "calculate_margin":
                return {"margin": result["margin"]}
            return result
        data = row(STOCK + " AND sku=?", sku)
        if tool == "get_inventory":
            return {k: data[k] for k in ("sku", "product", "stock")}
        if tool == "get_sales_history":
            return dict(units=data["units"], days=30)
        if tool == "get_supplier_lead_time":
            return {k: data[k] for k in ("supplier", "lead_days")}
        if tool == "calculate_stock_coverage":
            return coverage(data["stock"], data["units"], 30, data["lead_days"])
        raise ValueError("Unsupported capability")
