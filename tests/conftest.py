import pytest

from sellertrust.business import connect
from sellertrust.gateway import Broker, Coordinator, Identity, Sessions
from sellertrust.rag import Index


@pytest.fixture
async def desk(tmp_path):
    db = connect(tmp_path / "shop.db")
    users = Sessions(
        {
            role: ("pass", Identity(role, "A", role))
            for role in ["owner", "support", "analyst", "read-only"]
        }
    )
    coord = Coordinator(db, Index(db, "A"), users, Broker())
    async with coord.bus:
        yield coord, users.login("owner", "pass")
    db.close()
