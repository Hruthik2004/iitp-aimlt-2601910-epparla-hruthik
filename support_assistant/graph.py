"""
graph.py — The core RAG pipeline, built as a LangGraph StateGraph.

Pipeline: classify_intent -> (conditional edge) -> retrieve_and_answer | direct_answer

MOCK_LLM controls only the *generation* step inside each node — the
classification keyword heuristic and the retrieval step both always run for
real, in both modes, since neither needs an LLM call:

  - MOCK_LLM unset or "1" (default, REQUIRED GRADED BASELINE): every
    generation step is fully deterministic, rule-based code — no signup,
    no API key, no network call to any LLM provider.
  - MOCK_LLM="0" (OPTIONAL, UNGRADED extension): generation steps call a
    real LLM (Groq's free tier by default) instead.
"""

import os
from typing import List, Optional, TypedDict

import chromadb
from pydantic import BaseModel, Field, ValidationError
from sentence_transformers import SentenceTransformer
from langgraph.graph import StateGraph, END

from prompt_template import RAG_ANSWER_PROMPT_TEMPLATE, CLASSIFY_INTENT_PROMPT_TEMPLATE

CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "zepto_policies"
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"
TOP_K = 3

POLICY_KEYWORDS = [
    "delivery", "return", "refund", "membership",
    "tracking", "cancel", "gift card", "support hours",
]


def mock_llm_enabled() -> bool:
    """MOCK_LLM unset or '1' -> mock (default, graded). Only '0' -> real LLM."""
    return os.environ.get("MOCK_LLM", "1") != "0"


# ---------------------------------------------------------------------------
# Response schema (Task 4)
# ---------------------------------------------------------------------------

class AskResponse(BaseModel):
    answer: str
    sources: List[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Graph state
# ---------------------------------------------------------------------------

class GraphState(TypedDict, total=False):
    query: str
    intent: str
    retrieved_ids: List[str]
    retrieved_texts: List[str]
    answer: str
    sources: List[str]
    confidence: float


# ---------------------------------------------------------------------------
# Shared resources (loaded once)
# ---------------------------------------------------------------------------

_embed_model: Optional[SentenceTransformer] = None
_collection = None


def get_embed_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    return _embed_model


def get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        _collection = client.get_collection(COLLECTION_NAME)
    return _collection


# ---------------------------------------------------------------------------
# Optional real-LLM helper (Groq free tier, OpenAI-compatible endpoint)
# ---------------------------------------------------------------------------

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.1-8b-instant"


def call_llm(prompt: str) -> str:
    """Only invoked when MOCK_LLM=0. Requires GROQ_API_KEY to be set."""
    import requests

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "MOCK_LLM=0 was set but GROQ_API_KEY is missing. "
            "Set it in your environment, or leave MOCK_LLM at its default (mock mode)."
        )
    resp = requests.post(
        GROQ_API_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 300,
        },
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def generate_structured_with_llm(question: str, base_prompt: str, sources: List[str]) -> AskResponse:
    """
    MOCK_LLM=0 path only: ask the LLM for a JSON object matching AskResponse,
    validate it, and retry up to 2 additional times (3 attempts total) with a
    corrective instruction before giving up and returning a clearly marked
    error response.
    """
    json_instruction = (
        "\n\nRespond with ONLY a valid JSON object (no markdown, no extra text) "
        'matching exactly this schema: {"answer": "<string>", '
        f'"sources": {sources}, "confidence": <float between 0 and 1>}}'
    )
    prompt = base_prompt + json_instruction

    last_error = None
    for attempt in range(3):
        try:
            raw = call_llm(prompt)
            import json
            parsed = json.loads(raw)
            return AskResponse(**parsed)
        except (ValidationError, ValueError, KeyError) as e:
            last_error = e
            prompt = (
                base_prompt + json_instruction +
                f"\n\nYour previous response was invalid ({e}). "
                "Respond with ONLY the valid JSON object described above, nothing else."
            )

    return AskResponse(
        answer=f"Error: failed to generate a valid structured response after 3 attempts ({last_error}).",
        sources=[],
        confidence=0.0,
    )


# ---------------------------------------------------------------------------
# Node 1 — classify_intent
# ---------------------------------------------------------------------------

def classify_intent(state: GraphState) -> GraphState:
    query = state["query"]

    if mock_llm_enabled():
        # Deterministic keyword heuristic — no LLM call, graded baseline.
        lowered = query.lower()
        intent = "policy_question" if any(kw in lowered for kw in POLICY_KEYWORDS) else "general_question"
    else:
        # Optional MOCK_LLM=0 extension: classify with a real LLM call.
        prompt = CLASSIFY_INTENT_PROMPT_TEMPLATE.format(question=query)
        label = call_llm(prompt).strip().lower()
        intent = "policy_question" if "policy" in label else "general_question"

    return {**state, "intent": intent}


def route_after_classify(state: GraphState) -> str:
    """Routing itself never depends on MOCK_LLM — only each node's generation step does."""
    return "retrieve_and_answer" if state["intent"] == "policy_question" else "direct_answer"


# ---------------------------------------------------------------------------
# Node 2 — retrieve_and_answer
# ---------------------------------------------------------------------------

def retrieve_and_answer(state: GraphState) -> GraphState:
    query = state["query"]

    # Retrieval always runs for real, in both modes — no API key needed.
    model = get_embed_model()
    collection = get_collection()
    query_embedding = model.encode([query], normalize_embeddings=True).tolist()
    results = collection.query(query_embeddings=query_embedding, n_results=TOP_K)

    retrieved_ids = results["ids"][0]
    retrieved_texts = results["documents"][0]

    if mock_llm_enabled():
        # Mock mode (graded baseline): canned templated answer, no LLM call.
        top_chunk_snippet = retrieved_texts[0][:200]
        answer = f"Based on the retrieved context: {top_chunk_snippet}"
        response = AskResponse(answer=answer, sources=retrieved_ids, confidence=1.0)
    else:
        # Optional MOCK_LLM=0 extension: prompt the real LLM, grounded only in retrieved chunks.
        context = "\n\n".join(retrieved_texts)
        base_prompt = RAG_ANSWER_PROMPT_TEMPLATE.format(context=context, question=query)
        response = generate_structured_with_llm(query, base_prompt, retrieved_ids)

    return {
        **state,
        "retrieved_ids": retrieved_ids,
        "retrieved_texts": retrieved_texts,
        "answer": response.answer,
        "sources": response.sources,
        "confidence": response.confidence,
    }


# ---------------------------------------------------------------------------
# Node 3 — direct_answer
# ---------------------------------------------------------------------------

FALLBACK_ANSWER = "I can only answer questions about Zepto policies right now."


def direct_answer(state: GraphState) -> GraphState:
    query = state["query"]

    if mock_llm_enabled():
        # Mock mode (graded baseline): fixed canned string, no LLM call.
        response = AskResponse(answer=FALLBACK_ANSWER, sources=[], confidence=1.0)
    else:
        # Optional MOCK_LLM=0 extension: prompt the LLM directly, no retrieval.
        base_prompt = (
            "You are Zepto's customer support assistant. The customer asked something "
            f'unrelated to Zepto\'s policies: "{query}". Politely explain, in 1-2 sentences, '
            "that you can only help with questions about Zepto's delivery, returns, "
            "membership, order tracking, cancellation, damaged/missing items, gift card, "
            "and customer support policies."
        )
        response = generate_structured_with_llm(query, base_prompt, sources=[])

    return {**state, "answer": response.answer, "sources": response.sources, "confidence": response.confidence}


# ---------------------------------------------------------------------------
# Build the graph
# ---------------------------------------------------------------------------

def build_graph():
    workflow = StateGraph(GraphState)
    workflow.add_node("classify_intent", classify_intent)
    workflow.add_node("retrieve_and_answer", retrieve_and_answer)
    workflow.add_node("direct_answer", direct_answer)

    workflow.set_entry_point("classify_intent")
    workflow.add_conditional_edges(
        "classify_intent",
        route_after_classify,
        {"retrieve_and_answer": "retrieve_and_answer", "direct_answer": "direct_answer"},
    )
    workflow.add_edge("retrieve_and_answer", END)
    workflow.add_edge("direct_answer", END)

    return workflow.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run_query(query: str) -> AskResponse:
    graph = get_graph()
    result = graph.invoke({"query": query})
    return AskResponse(
        answer=result["answer"],
        sources=result.get("sources", []),
        confidence=result.get("confidence", 0.0),
    )
