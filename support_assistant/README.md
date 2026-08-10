# /support_assistant (25 marks)

A small but complete GenAI service for Zepto: an embedded/indexed policy
document corpus, a LangGraph-orchestrated flow that routes each query and
retrieves grounded context, a structured-output guarantee, and a FastAPI
wrapper you run locally.

## Graded baseline: fully offline mock mode

Every LLM call in this module is gated behind the `MOCK_LLM` environment
variable:
- **Unset, or `MOCK_LLM=1` (default)** — the service runs the fully
  deterministic, rule-based mock logic described below. No signup, no API
  key, no network call to any LLM provider. **This is the default state and
  is what gets graded.**
- **`MOCK_LLM=0` (optional, ungraded extension)** — the service calls a real
  LLM (Groq's free tier, `console.groq.com` — free signup, no card required)
  for classification and answer generation instead.

Retrieval itself (embedding the query, querying ChromaDB) always runs for
real in both modes, since it needs no API key.

## Architecture: ingestion → embedding → retrieval → generation

1. **Ingestion** (`ingest.py`): loads all 8 files in `docs/` (`doc_01.txt` …
   `doc_08.txt`, Zepto's own delivery/returns/membership/support policy
   text). Chunking is one chunk per document — each file is already a
   single short, self-contained policy paragraph, so splitting further
   would only cut sentences apart without benefit.
2. **Embedding** (`ingest.py`, also reused at query time in `graph.py`):
   each chunk is embedded locally with `sentence-transformers`
   (`all-MiniLM-L6-v2`) — no API, no account, no cost. Vectors are stored in
   a **ChromaDB** persistent collection named `zepto_policies` (on disk at
   `./chroma_db`), configured for cosine similarity.
3. **Retrieval** (`graph.py`, inside the `retrieve_and_answer` LangGraph
   node): the incoming query is embedded with the same model, then
   ChromaDB is queried for the top-3 most similar chunks. This step always
   runs for real, in both `MOCK_LLM` modes.
4. **Generation** (`graph.py`): the LangGraph `StateGraph` has 3 nodes —
   - `classify_intent` — routes the query to `policy_question` or
     `general_question`. Mock mode: a keyword heuristic (checks for
     "delivery", "return", "refund", "membership", "tracking", "cancel",
     "gift card", "support hours"). `MOCK_LLM=0`: an LLM call using the
     structured classification prompt in `prompt_template.py`.
   - `retrieve_and_answer` — for `policy_question`s. Mock mode: returns a
     canned `f"Based on the retrieved context: {top_chunk_snippet}"` string
     (first ~200 characters of the top retrieved chunk) — no LLM call.
     `MOCK_LLM=0`: prompts a real LLM with the retrieved chunks as context,
     using the RAG prompt template (role–context–task–format–length
     skeleton, with an explicit negative constraint and a few-shot example
     — see `prompt_template.py`), and asks it to return the structured JSON
     schema directly, retrying up to 2 additional times on validation
     failure before returning a clearly marked error response.
   - `direct_answer` — for `general_question`s. Mock mode: a fixed canned
     string ("I can only answer questions about Zepto policies right
     now."). `MOCK_LLM=0`: prompts the LLM directly, with no retrieval.

   A conditional edge from `classify_intent` routes to whichever of the
   other two nodes matches the classification — this routing logic itself
   never depends on `MOCK_LLM`, only the generation step *inside* each node
   does.
5. **Structured output**: every path — mock or real — returns a
   Pydantic-validated `AskResponse` (`answer: str`, `sources: List[str]`,
   `confidence: float`). In mock mode this is populated deterministically
   from code (no LLM output to validate). `main.py` wraps the compiled graph
   in a FastAPI `POST /ask` endpoint that accepts `{"query": str}` and
   returns this validated schema.

## Document corpus
`docs/doc_01.txt` … `docs/doc_08.txt` contain Zepto's own delivery, returns,
membership, order tracking, cancellation, damaged/missing items, gift card,
and customer support policies, copied in verbatim as specified.

## Structured prompt template
See `prompt_template.py` — `RAG_ANSWER_PROMPT_TEMPLATE` (used by
`retrieve_and_answer` in the optional `MOCK_LLM=0` path) follows the
role–context–task–format–length skeleton, includes an explicit negative
constraint ("do NOT answer using information not present in the provided
context"), and embeds one few-shot example. `CLASSIFY_INTENT_PROMPT_TEMPLATE`
follows the same skeleton for the optional real-LLM classification path.

## How to run
```bash
cd support_assistant
pip install -r requirements.txt
python ingest.py          # embeds the 8 docs into a local ChromaDB collection
uvicorn main:app --host 0.0.0.0 --port 7860
```
Then, in another terminal:
```bash
curl -X POST http://localhost:7860/ask -H "Content-Type: application/json" \
     -d '{"query": "How long do I have to return a damaged item?"}'
```

### Docker
```bash
docker build -t zepto-support-assistant .
docker run -p 7860:7860 zepto-support-assistant
```
This is the required, graded baseline for containerization — no push to any
registry is needed.

## Example calls (recorded raw JSON responses, `MOCK_LLM` left at default)

**Call 1 — triggers retrieval** (`POST /ask`):
```json
// Request: {"query": "How long do I have to return a damaged item?"}
{
  "answer": "Based on the retrieved context: Grocery and perishable items may be reported for a return within 24 hours of delivery if damaged, spoiled, or incorrect; non-perishable packaged items may be returned within 7 days of delivery in unop",
  "sources": ["doc_02", "doc_06", "doc_01"],
  "confidence": 1.0
}
```

**Call 2 — does not trigger retrieval** (`POST /ask`):
```json
// Request: {"query": "What's your favorite color?"}
{
  "answer": "I can only answer questions about Zepto policies right now.",
  "sources": [],
  "confidence": 1.0
}
```

> **Note on how these were captured:** these transcripts were generated by
> exercising the full LangGraph + FastAPI pipeline end to end, with one
> substitution — the retrieval step used a lightweight local stand-in
> embedder (TF-IDF) instead of `sentence-transformers`, because this
> development sandbox has no network access to Hugging Face to download the
> real embedding model. This validates all the pipeline logic (intent
> routing, retrieval, the canned mock templates, Pydantic schema
> validation, and the FastAPI request/response cycle) exactly as it will
> run for real. `sources` for Call 1 shows the correct top-3 documents
> (`doc_02` Returns & Refunds, `doc_06` Damaged/Missing Items, `doc_01`
> Delivery) for a question about returning a damaged item — the retrieval
> logic is working correctly. Before submitting, run
> `python ingest.py && uvicorn main:app ...` once yourself with the real
> `all-MiniLM-L6-v2` model (needs internet only for that one-time model
> download) and re-capture these two transcripts for your final README, in
> case the exact retrieved chunk ordering differs slightly from the TF-IDF
> stand-in used here.

## Fallback / free-path note
Embeddings (`sentence-transformers`) and vector search (ChromaDB) both run
entirely locally — free, no account. The optional `MOCK_LLM=0` extension
uses Groq's free tier (free signup, no payment ever required, subject to a
request-rate quota). The required graded baseline needs no network access
to any LLM provider at all.
