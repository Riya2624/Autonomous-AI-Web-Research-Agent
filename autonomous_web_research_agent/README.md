# Autonomous AI Web Research Agent

A portfolio-grade research application that upgrades a simple LangGraph + Tavily prototype into a source-aware autonomous research workflow.

## Architecture

```text
User Query
   |
   v
Research Planner Agent
   |
   v
Search Tools (SerpAPI Google + optional Google News + arXiv)
   |
   v
Web Extraction (requests + BeautifulSoup)
   |
   v
Research Analyst & Verifier Agent
   |                         ^
   | sufficient?             | follow-up search loop
   v                         |
Report Generator Agent ------+
   |
   v
Markdown / PDF / DOCX + JSON research history
```

There are **three agents**. Search, extraction, arXiv, storage, report export, and RAG are tools/services, not additional agents.

## Features

- Groq LLM integration through `langchain-groq`.
- SerpAPI Google Search integration.
- Optional SerpAPI Google News search.
- Optional arXiv academic search (no key required).
- Query planning and bounded iterative research.
- Webpage extraction with BeautifulSoup.
- Evidence comparison and source-linked findings.
- Local JSON history and 24-hour cache (no SQL database).
- Local ChromaDB document knowledge base with Sentence Transformers embeddings.
- PDF, DOCX, TXT, and Markdown ingestion.
- Markdown, PDF, and DOCX report export.
- FastAPI endpoints and Streamlit UI.
- Docker and pytest setup.

## 1. Requirements

- Python 3.10 or 3.11 recommended.
- A Groq API key.
- A SerpAPI key.
- Internet access for web search and model calls.

Create keys from:
- Groq: https://console.groq.com/keys
- SerpAPI: https://serpapi.com/manage-api-key

Free-tier quotas and available Groq models can change. Check your Groq console and set `GROQ_MODEL` to a model currently available to your account.

## 2. Installation

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Copy the environment template:

```bash
# Windows
copy .env.example .env

# macOS/Linux
cp .env.example .env
```

Edit `.env`:

```env
GROQ_API_KEY=your_groq_api_key
SERPAPI_API_KEY=your_serpapi_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

Never commit `.env` or share API keys.

## 3. Run the CLI

```bash
python agent.py --query "Compare current open-source agentic AI frameworks"
```

Disable local cache:

```bash
python agent.py --query "Latest RAG evaluation techniques" --no-cache
```

## 4. Run the Streamlit UI

From the project root:

```bash
streamlit run ui/streamlit_app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`).

## 5. Run the FastAPI backend

```bash
uvicorn app.api.main:app --reload
```

API docs: `http://127.0.0.1:8000/docs`

### API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/research` | Run research |
| GET | `/history` | List research history |
| GET | `/history/{research_id}` | Get a saved research item |
| POST | `/documents/upload` | Upload and index PDF/DOCX/TXT/MD |
| POST | `/knowledge/search` | Search indexed documents |

Example request:

```bash
curl -X POST "http://127.0.0.1:8000/research" \
  -H "Content-Type: application/json" \
  -d '{"query":"Compare vector databases for RAG","use_cache":false}'
```

## 6. RAG / document knowledge base

In Streamlit, open the **Document Knowledge Base** tab, upload a PDF, DOCX, TXT, or MD file, and index it. Ask questions to retrieve relevant chunks.

The first ChromaDB use may download the Sentence Transformers embedding model. Embeddings are generated locally; they do not require a paid embedding API.

## 7. Docker

```bash
docker compose up --build
```

- API: `http://localhost:8000/docs`
- UI: `http://localhost:8501`

Make sure `.env` exists before starting Docker Compose.

## 8. Run tests

```bash
pytest -q
```

Tests cover core utilities and local JSON history. They do not call paid/free external APIs.

## 9. Folder structure

```text
autonomous_web_research_agent/
├── app/
│   ├── agents/
│   │   ├── planner.py
│   │   ├── analyst.py
│   │   └── reporter.py
│   ├── api/
│   │   └── main.py
│   ├── tools/
│   │   ├── search.py
│   │   ├── extraction.py
│   │   └── arxiv.py
│   ├── config.py
│   ├── graph.py
│   ├── llm.py
│   ├── rag.py
│   ├── reports.py
│   ├── schemas.py
│   ├── services.py
│   ├── storage.py
│   └── utils.py
├── ui/
│   └── streamlit_app.py
├── tests/
│   └── test_core.py
├── data/
├── agent.py
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 10. Important engineering notes

- The analyst can request another research pass. `MAX_RESEARCH_ITERATIONS` bounds the loop.
- The application does not claim that search snippets are independently verified. Verification is evidence comparison based on the sources retrieved.
- Web extraction can fail when a site blocks automated requests, requires JavaScript, or publishes non-HTML content. The search snippet is retained as a fallback.
- SerpAPI and Groq enforce their own quotas/rate limits. The application has retries for the LLM client, but you should monitor provider usage.
- JSON history/cache is appropriate for a local portfolio demo or single-user deployment. For concurrent multi-user production deployments, file locking and a more robust persistence layer would be needed. This project intentionally does not use SQL.
- Respect website terms, robots policies, copyright, and rate limits when extracting pages.
- Do not expose this service publicly without authentication, request limits, and additional upload/security controls.
