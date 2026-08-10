"""
main.py — FastAPI wrapper around the LangGraph RAG pipeline.

Run locally:
    uvicorn main:app --host 0.0.0.0 --port 7860

Then:
    curl -X POST http://localhost:7860/ask -H "Content-Type: application/json" \
         -d '{"query": "How much does delivery cost?"}'
"""

from fastapi import FastAPI
from pydantic import BaseModel

from graph import run_query, AskResponse

app = FastAPI(title="Zepto Support Assistant")


class AskRequest(BaseModel):
    query: str


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    return run_query(request.query)


@app.get("/health")
def health():
    return {"status": "ok"}
