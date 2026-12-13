"""Allow only reviewed, scoped correction codes. Never store free-form observations."""

import time

from .rag import VERSION

LESSON = "Check DEF and EVD for defective returns, including days 31–60."


class Memory:
    def __init__(self, db, seller):
        self.db = db
        self.seller = seller

    def entries(self, task="refund", version=VERSION):
        return [
            dict(r)
            for r in self.db.execute(
                """SELECT task,version,lesson,expires FROM lessons
          WHERE seller=? AND task=? AND version=? AND expires>? AND lesson=?""",
                (self.seller, task, version, time.time(), LESSON),
            )
        ]

    def verified_exception(self):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO lessons VALUES(?,?,?,?,?)",
                (self.seller, "refund", VERSION, LESSON, time.time() + 30 * 86400),
            )

    def clear(self):
        with self.db:
            self.db.execute("DELETE FROM lessons WHERE seller=?", (self.seller,))
