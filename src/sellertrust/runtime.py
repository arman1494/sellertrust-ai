import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from .business import connect
from .gateway import Broker, Coordinator, Identity, Sessions
from .harness import NativeLangGraphHarness
from .memory import Memory
from .rag import Index


def home():
    return Path(os.getenv("SELLERTRUST_HOME") or Path.home() / ".sellertrust")


def credential(value=None):
    import keyring

    backend = keyring.get_keyring()
    if type(backend).__module__ not in {
        "keyring.backends.Windows",
        "keyring.backends.macOS",
        "keyring.backends.SecretService",
    }:
        raise ValueError("An OS keyring is required")
    if value:
        backend.set_password("sellertrust-ai", "openai", value)
    return backend.get_password("sellertrust-ai", "openai")


@asynccontextmanager
async def workspace(path=None, *, reader=False):
    base = path or home()
    base.mkdir(parents=True, exist_ok=True)
    db = connect(base / "seller.db")
    secret = secrets.token_urlsafe(32)
    user = Identity("client" if reader else "studio", "A", "read-only" if reader else "owner")
    auth = Sessions({user.actor: (secret, user)})
    token = auth.login(user.actor, secret, ttl=8 * 3600)
    try:
        g = Coordinator(db, Index(db, user.seller), auth, Broker())
        async with g.bus:
            yield NativeLangGraphHarness(g, token, Memory(db, user.seller))
    finally:
        auth.revoke(token)
        db.close()
