# Supply Chain AI Agent

![CI](https://github.com/karim55-yasser/supply-chain-agent/actions/workflows/ci.yml/badge.svg)

An AI assistant for supply chain teams. It answers questions over company policy documents (RAG) and calls tools against a mock ERP API modeled on Odoo's data model (check stock, look up suppliers, draft purchase orders). Sensitive actions require approval from a human with a sufficient role.

> Portfolio project. ERP data and policies are fictional. Roles are simulated (there is no real login).

## Architecture

```
User -> Streamlit UI -> Agent API (FastAPI) -> LangGraph agent -> LLM (NVIDIA NIM, OpenAI-compatible)
                                                    |
                          +-------------------------+-------------------------+
                          v                                                   v
              Tools -> Mock ERP API (FastAPI)                    search_policies -> RAG (Qdrant + embeddings)
                          |                                                   |
                    data/erp/*.json                                  data/policies/*.md
```

## Key design decisions

- **The LLM decides, code enforces.** Prices are set by the ERP API, never by the model. Orders are always created as drafts. Business rules (supplier sells the product, minimum quantity) are checked in the API.
- **Least privilege.** A `viewer` role only receives read tools. A `buyer` also gets draft and confirmation tools.
- **Human approval.** Confirming an order pauses the agent (LangGraph `interrupt`). A person approves or rejects, and the approver's role must meet the limit for the order amount.
- **Safe retries.** Read requests are retried with backoff. Write requests are never retried, to avoid duplicate orders.
- **Optional tracing** with Langfuse (enabled only when keys are set).

## Tech stack

Python, FastAPI, LangGraph, LangChain (OpenAI-compatible client), NVIDIA NIM (Nemotron), Qdrant, sentence-transformers, Streamlit, Docker Compose, GitHub Actions, Langfuse, pytest.

## Evaluation

A 24-question development set (stock, suppliers, policies, multi-tool reasoning, safety) checks tool selection and answer content with simple regex rules.

| Run | Result |
|---|---|
| Baseline | 20/24 |
| After a bulk-stock tool and stricter prompts | 24/24 |
| Separate 6-question holdout set | 5/6 |

Notes:
- Prompts were tuned on the development set, so 24/24 is optimistic. The holdout set is the fairer number.
- Three baseline failures were false failures of the check (the agent used a new tool), so those checks were updated.
- Checks are regex-based and the sets are small. Results vary between runs (non-deterministic model).
- Results are in `eval/results_*.json`.

## Run with Docker

Create a `.env` file with your key (never commit it):

```
NVIDIA_API_KEY=your-key
```

```
docker compose up --build
```

Open http://localhost:8501. The first policy question is slow (it downloads the embedding model and builds the index).

## Run locally

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

In three terminals:

```
uvicorn app.api.main:app --reload
uvicorn app.api.agent_api:app --port 8001
streamlit run app/ui/streamlit_app.py
```

## Tests

```
pytest
```

22 automated tests cover the ERP API and the agent API. They run in CI without calling the LLM. Evaluation: `python -m eval.run_eval` and `python -m eval.run_eval eval/holdout.json`.

## Project structure

```
app/api/      mock ERP API and agent API
app/agent/    LangGraph agent, tools, LLM client, tracing
app/rag/      chunking, embeddings, Qdrant index, search
app/ui/       Streamlit app
data/         mock ERP data and policy documents
eval/         evaluation questions and runner
tests/        pytest suite
```

## Limitations

- Roles are chosen from a dropdown. A real deployment would take them from a login system.
- Pending approvals live in memory and are lost when the agent API restarts.
- The ERP is mock data stored in JSON files.
- A free-tier hosted model can be slow or rate limited.