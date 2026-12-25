# HR/IT helpdesk agent

A take-home project: a helpdesk agent that answers HR and IT questions. Parts:

- A LangGraph agent with RAG over `data/policies/` (stored in Chroma), citing sources
- A small MCP server of our own over Postgres
- Guardrails, voice input and output, a mock support ticket
- A Streamlit UI and docker-compose
- 10 evaluation questions in `eval/questions.yaml`

## Status

Done:
1. Project layout and dependencies
2. Sample policies and evaluation questions
3. Guardrails with tests: authorization, PII redaction, injection checks
4. RAG: policy search with tests; threshold limits are in `README.md`
5. Database and MCP server with tests
6. LangGraph agent with tests; run with the real model and live database (`eval/results.md`)
7. Streamlit chat (`streamlit_app.py`) with typed and spoken questions (`app/voice/`)
8. Docker Compose for the whole app, and the README with run steps, answers and decisions

## Layout

- `app/guardrails/`: `authz.py`, `pii.py`, `injection.py`
- `app/rag/`: `ingest.py` (builds the index), `retrieve.py` (searches it)
- `mcp_server/`: `server.py`, our MCP server with four tools
- `db/`: schema, seed data, limited login
- `Dockerfile`, `docker-compose.yml`: database, MCP server and chat page
- `app/agent/`: `graph.py` (`run_turn`), `llm.py`, `tools.py`, `prompts.py`
- `app/voice/`: `speech.py` (speech to text and back), `spoken_ids.py`
- `streamlit_app.py`: chat page; settings in `.streamlit/`
- `scripts/`: `run_eval.py` runs the 10 questions and writes `eval/results.md`
- `data/policies/`: six policy documents
- `eval/questions.yaml`: questions with expected behaviour
- `tests/`: pytest tests
- `.env.example`: names of the settings; real values go in `.env`

## Commands (Windows)

    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m app.rag.ingest
    docker compose up --build              (the whole app, on http://localhost:8501)
    docker compose up -d --wait db         (database only, for the commands below)
    .venv\Scripts\python -m pytest
    .venv\Scripts\python -m mcp_server.server
    .venv\Scripts\python -m scripts.run_eval
    .venv\Scripts\python -m streamlit run streamlit_app.py

## Working rules

- Build one step at a time and explain it. Do not build ahead.
- Write tests first. Run the tests after every change.
- Record each engineering decision in `README.md` as part of the step where it is made.
- Never weaken or delete a test to make it pass.
- Commit and push at the end of each finished step.
- Never commit `.env` or any secret.
- Keep the code simple and readable.

## Design rules

- The LLM never writes SQL.
- The LLM never decides who the caller is.
- Text and voice go through one shared, guarded entry point.
- All data is fictional.
