import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .gateway import Budget, Denied
from .runtime import workspace

EXAMPLES = [
    "Investigate O-1001",
    "Stock coverage SKU-01",
    "Profit margin SKU-01",
    "What is the shipping delay policy?",
    "Propose 40 units for SKU-01",
]


async def demo():
    with TemporaryDirectory() as temp:
        async with workspace(Path(temp)) as h:
            print("SellerTrust AI | simulated inference | fictional Northstar Market")
            print("MCP", await h.gateway.bus.discover())
            try:
                await h.gateway.execute(h.token, Budget(), "get_order", {"order_id": "O-1061"})
            except Denied as exc:
                if str(exc) != "resource unavailable":
                    raise
                print("Cross-seller order blocked")
            else:
                raise RuntimeError("Unexpected cross-seller access")
            sid = h.create()
            for q in [EXAMPLES[0], *EXAMPLES]:
                print("\n>", q)
                task = h.start(sid, q)
                async for e in h.events(sid):
                    if e.kind == "approval":
                        # Unattended demos never grant a write.
                        h.respond(e.value, "denied")
                    elif e.kind not in ("observation", "security"):
                        print(e.kind, json.dumps(e.value, ensure_ascii=True))
                result = await task
                if q == EXAMPLES[-1]:
                    if result is not None or not any(
                        status == "denied" for _, status in h.gateway.broker.history.values()
                    ):
                        raise RuntimeError("Expected a denied simulation")
                elif not result or not result["validated"]:
                    raise RuntimeError("Demo failed")
            h.terminate(sid)


def main():
    parser = argparse.ArgumentParser(description="SellerTrust AI")
    parser.add_argument(
        "command", nargs="?", default="desktop", choices=["desktop", "demo", "serve", "provision"]
    )
    args = parser.parse_args()
    if args.command == "demo":
        asyncio.run(demo())
    elif args.command == "desktop":
        from .desktop import launch

        launch()
    else:
        from .external import provision, serve

        if args.command == "provision":
            provision()
        else:
            asyncio.run(serve())


if __name__ == "__main__":
    main()
