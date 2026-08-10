"""
test_smoke.py — Quick manual smoke test for the support assistant pipeline.

Not a formal test suite — just a convenience script to sanity-check that
ingestion + the LangGraph pipeline + FastAPI wiring all work end to end
after cloning the repo, with MOCK_LLM left at its default.

Run:
    python ingest.py     # first, if you haven't already
    python test_smoke.py
"""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

CASES = [
    ("How long do I have to return a damaged item?", True),   # should trigger retrieval
    ("What's your favorite color?", False),                    # should not trigger retrieval
    ("How much is delivery on a small order?", True),
    ("Tell me a joke", False),
]

if __name__ == "__main__":
    for query, should_retrieve in CASES:
        resp = client.post("/ask", json={"query": query})
        data = resp.json()
        retrieved = len(data["sources"]) > 0
        status = "OK" if retrieved == should_retrieve else "MISMATCH"
        print(f"[{status}] query={query!r} -> sources={data['sources']} answer={data['answer'][:60]!r}")
