# Zepto Data & AI Platform — Capstone Project

**Author:** Epparla Hruthik
**Course:** [iitp_aimlt_2601910](https://students.masaischool.com/new-courses/227)

An end-to-end AI/ML platform built as an incoming analytics-guild engineer at
Zepto, made of three internally-linked modules living in one repository:

| Module | Marks | What it does |
|---|---|---|
| [`/data_pipeline`](./data_pipeline) | 25 | Scrapes raw product data by category, cleans it, converts currency at a fixed rate, and loads it into a relational SQLite store, queried with SQL and pandas. |
| [`/analytics`](./analytics) | 50 | Titanic-based profiling, cleaning, data story, and a full predictive-modeling pipeline (3 classifiers, imbalance handling, hyperparameter tuning, regression side-task, saved/reloadable pipeline). |
| [`/support_assistant`](./support_assistant) | 25 | A LangGraph-orchestrated RAG service over Zepto's own policy documents, wrapped in a FastAPI endpoint, with a fully offline deterministic mock mode as the graded baseline. |

Each module is graded independently against its own criteria (see each
module's README for its own design write-up), but they're submitted together
as one coherent project.

## Repository structure
```
zepto-ai-platform/
├── README.md                 <- you are here
├── data_pipeline/
│   ├── requirements.txt
│   ├── scrape.py
│   ├── clean.py
│   ├── load_db.py
│   ├── run_pipeline.py
│   ├── queries.ipynb
│   └── README.md
├── analytics/
│   ├── requirements.txt
│   ├── 01_eda.ipynb
│   ├── 02_modeling.ipynb
│   ├── titanic.csv
│   ├── best_pipeline.joblib
│   ├── plots/
│   └── README.md
└── support_assistant/
    ├── requirements.txt
    ├── docs/                  <- the 8 required Zepto policy .txt files
    ├── ingest.py               <- embeds docs into ChromaDB
    ├── graph.py                <- LangGraph StateGraph (3 nodes + conditional edge)
    ├── prompt_template.py      <- structured prompt templates (optional real-LLM path)
    ├── main.py                 <- FastAPI app (POST /ask)
    ├── Dockerfile
    ├── .env.example
    └── README.md
```

## Setup
Each module has its **own `requirements.txt`**, since the three modules have
different, non-overlapping dependency sets (web scraping vs. data
science/ML vs. LangGraph/ChromaDB/FastAPI). Install per-module as you work
on it:
```bash
pip install -r data_pipeline/requirements.txt
pip install -r analytics/requirements.txt
pip install -r support_assistant/requirements.txt
```

## How to run each module end to end

**Data pipeline**
```bash
cd data_pipeline
python run_pipeline.py
jupyter nbconvert --to notebook --execute --inplace queries.ipynb
```

**Analytics**
```bash
cd analytics
jupyter nbconvert --to notebook --execute --inplace 01_eda.ipynb
jupyter nbconvert --to notebook --execute --inplace 02_modeling.ipynb
```

**Support assistant**
```bash
cd support_assistant
pip install -r requirements.txt
python ingest.py                                    # embeds the 8 docs into ChromaDB
uvicorn main:app --host 0.0.0.0 --port 7860          # MOCK_LLM left at default (graded baseline)
```
Or via Docker (the required, graded containerization baseline):
```bash
cd support_assistant
docker build -t zepto-support-assistant .
docker run -p 7860:7860 zepto-support-assistant
```

## Design summary
- **`/data_pipeline`** scrapes by category (so category is captured
  directly), turns the raw listings into a normalized two-table SQLite
  schema with explicit, testable cleaning steps (price/rating/availability
  parsing, dedup, median-imputation for numeric fields), applies the
  assignment's required fixed-rate GBP→INR conversion, and demonstrates 5
  SQL queries plus a SQL-vs-`pd.merge` equivalence check for the join.
- **`/analytics`** follows the Titanic dataset's story end to end: EDA
  surfaces missing-data thresholds, skew, and the strongest correlations,
  which directly shape the modeling notebook's preprocessing, the choice to
  address class imbalance with SMOTE, hyperparameter tuning, and a final
  recommendation grounded in specific metric values (not just "the best
  model").
- **`/support_assistant`** is a LangGraph-orchestrated RAG service: a
  `classify_intent` node routes each query, `retrieve_and_answer` embeds
  the query and pulls the top-3 matching chunks from ChromaDB, and
  `direct_answer` handles anything unrelated to Zepto's policies — with
  every LLM-generation step gated behind `MOCK_LLM` so the graded baseline
  runs fully offline and deterministically, and a real-LLM path (Groq free
  tier) layered on top as an optional, ungraded extension.

## No paid services
Every external dependency used across all three modules has a free path:
books.toscrape.com (open scraping sandbox), Seaborn's built-in Titanic
dataset (cached locally after first load, with a committed CSV fallback),
SQLite (serverless), sentence-transformers (local embeddings), ChromaDB
(local vector store), and — only for the optional, ungraded real-LLM
extension in `/support_assistant` — Groq's free tier (free signup, no
payment ever required). The graded baseline for every module needs no paid
service and, for `/support_assistant` specifically, no LLM API access at
all. See each module's README for its specific fallback note.

## Git workflow
This repository's history includes a feature branch created off `main`,
committed to at least twice, and merged back into `main` — visible via:
```bash
git log --graph --all --oneline
```

## Academic integrity
All code, analysis, and written interpretation in this repository are
original work, developed with reference to standard library/framework
documentation only.
