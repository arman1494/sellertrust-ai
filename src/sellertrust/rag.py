"""Persistent per-seller passage index. Custom uploads stay in the local viewer."""

import json
import math
import re
from collections import Counter
from pathlib import Path

import httpx
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

VERSION = "2026.1"
BUILTIN = Path(__file__).with_name("policies")
EMBED = "text-embedding-3-small"


def read_document(path: Path):
    if path.stat().st_size > 4_000_000:
        raise ValueError("File too large")
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(path)
        if len(reader.pages) > 80:
            raise ValueError("Too many pages")
        content = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif path.suffix.lower() == ".md":
        content = path.read_text(encoding="utf-8-sig")
    else:
        raise ValueError("Use Markdown or PDF")
    if not content.strip() or len(content) > 250_000:
        raise ValueError("Expected 1–250000 extracted characters")
    return content.strip()


def normalize(v):
    norm = math.sqrt(sum(x * x for x in v.values()))
    if not norm or not math.isfinite(norm):
        raise ValueError("Invalid vector")
    return {k: x / norm for k, x in v.items()}


def local(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    aliases = {
        "faulty": "defect",
        "defective": "defect",
        "broken": "defect",
        "refund": "return",
        "parcel": "shipping",
        "shipment": "shipping",
        "proof": "evidence",
    }
    return normalize(
        Counter(
            aliases.get(w, w.rstrip("s"))
            for w in words
            if len(w) > 2 and w not in {"for", "the", "and", "are", "what", "how"}
        )
        or {"_": 1}
    )


def vectors(texts, key=None):
    if not key:
        return [local(t) for t in texts]
    with httpx.Client(timeout=20, trust_env=False) as client:
        response = client.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": "Bearer " + key},
            json={"model": EMBED, "input": texts},
        )
        response.raise_for_status()
        rows = sorted(response.json()["data"], key=lambda x: x["index"])
        if [r["index"] for r in rows] != list(range(len(texts))):
            raise ValueError("Incomplete embedding batch")
        return [normalize({str(i): x for i, x in enumerate(r["embedding"])}) for r in rows]


class Index:
    def __init__(self, db, seller):
        self.db = db
        self.seller = seller
        self.key = None
        db.executescript("""
        CREATE TABLE IF NOT EXISTS passages(seller TEXT,id TEXT,version TEXT,source TEXT,
          part INTEGER,body TEXT,vector TEXT,space TEXT,PRIMARY KEY(seller,id,part,space));
        CREATE TABLE IF NOT EXISTS uploads(seller TEXT,id TEXT,source TEXT,body TEXT,PRIMARY KEY(seller,id));
        """)
        if not db.execute(
            "SELECT 1 FROM passages WHERE seller=? AND version=? AND space='local'",
            (seller, VERSION),
        ).fetchone():
            self.rebuild()

    def add(self, path):
        import hashlib

        body = read_document(path)
        doc = "LOCAL-" + hashlib.sha256(body.encode()).hexdigest()[:10]
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO uploads VALUES(?,?,?,?)",
                (self.seller, doc, path.name, body),
            )
        return doc

    def remove(self, doc):
        with self.db:
            self.db.execute("DELETE FROM uploads WHERE seller=? AND id=?", (self.seller, doc))
            self.db.execute(
                "DELETE FROM passages WHERE seller=? AND id=? AND version='local'",
                (self.seller, doc),
            )

    def rebuild(self, size=1000, overlap=200, key=None):
        if not 100 <= size <= 4000 or not 0 <= overlap <= size // 2:
            raise ValueError("Overlap must be at most half the chunk size")
        split = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap)
        docs = [(p.stem, VERSION, p.name, read_document(p)) for p in sorted(BUILTIN.glob("*.md"))]
        docs.extend(
            (r["id"], "local", r["source"], r["body"])
            for r in self.db.execute("SELECT * FROM uploads WHERE seller=?", (self.seller,))
        )
        rows = []
        for doc, version, source, body in docs:
            chunks = split.split_text(body)
            # Never transmit custom documents to the embedding provider.
            token = key if version == VERSION else None
            for i, (piece, v) in enumerate(zip(chunks, vectors(chunks, token), strict=True)):
                rows.append(
                    (
                        self.seller,
                        doc,
                        version,
                        source,
                        i,
                        piece,
                        json.dumps(v),
                        EMBED if token else "local",
                    )
                )
        with self.db:
            self.db.execute(
                "DELETE FROM passages WHERE seller=? AND (space=? OR version='local')",
                (self.seller, EMBED if key else "local"),
            )
            self.db.executemany("INSERT INTO passages VALUES(?,?,?,?,?,?,?,?)", rows)
        self.key = key
        return len(rows)

    def search(self, query, k=3, *, viewer=False, doc=None, vector=None):
        if not 1 <= k <= 10:
            raise ValueError("Invalid top k")
        space = EMBED if self.key and not viewer else "local"
        q = (
            vector
            if vector is not None
            else vectors([query], self.key if not viewer and not doc else None)[0]
        )
        hits = []
        for r in self.db.execute(
            "SELECT * FROM passages WHERE seller=? AND space=? ORDER BY id,part",
            (self.seller, space),
        ):
            if (not viewer and r["version"] != VERSION) or (doc and doc != r["id"]):
                continue
            score = sum(q.get(w, 0) * x for w, x in json.loads(r["vector"]).items())
            hits.append(
                dict(
                    id=r["id"],
                    version=r["version"],
                    source=r["source"],
                    part=r["part"],
                    complete=not viewer and r["body"] == read_document(BUILTIN / r["source"]),
                    text=r["body"],
                    score=round(score, 5),
                )
            )
        if doc:
            if not hits:
                return []
            # Canonical document avoids repeating overlap in a displayed policy.
            return [
                {
                    **hits[0],
                    "text": read_document(BUILTIN / hits[0]["source"]),
                    "score": 1.0,
                    "complete": True,
                }
            ]
        return sorted(hits, key=lambda h: -h["score"])[:k]
