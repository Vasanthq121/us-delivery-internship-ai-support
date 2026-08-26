# US Delivery Internship — Production-grade AI for Technical Support & TAM Teams

This repository implements all four required tasks using **only the supplied synthetic tickets, account summaries, and knowledge base**.

## Architecture

- **Task 1:** FastAPI/CLI ticket triage with structured output, KB retrieval, responder-team routing, and first-response drafting.
- **Task 2:** Account health brief using account metadata plus the last 90 days of tickets, with ticket-level risk flags backed by direct quotes.
- **Task 3:** 5 acceptance-based tests per task, including one adversarial case per task, with pass/fail and 0–1 quality scores.
- **Task 4:** `DESIGN_NOTE.md`.
- **Bonus:** Streamlit UI and prompt-versioned code; a GitHub Actions CI file can run the offline eval harness.

## Setup

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

The application runs without an API key using a deterministic local classifier/retriever. If `OPENAI_API_KEY` is supplied and `LLM_ENABLED=true`, Task 1 attempts an LLM JSON response and falls back to the local deterministic implementation on failure.

## Task 1 — CLI

```bash
python main.py triage --subject "CloudSync is timing out" --body "File Sync operations are timing out for 19 production users. Please help urgently."
```

## Task 2 — CLI

```bash
python main.py account --account-id ACC-3336
```

The schema intentionally warns that many ticket account IDs do not have a matching account record. The implementation handles that gap instead of crashing.

## Task 3 — evaluation

```bash
python evals/run_evals.py
```

This writes `eval_report.json` and prints task-level pass rates and mean quality scores.

## Bonus UI

```bash
streamlit run app.py
```

## API

```bash
uvicorn api:app --reload
```

See `api.py` for `/triage` and `/account/{account_id}`.

## Prompt/versioning

The LLM prompt is versioned in code through `llm_triage` and the repository can track prompt changes in Git. The local fallback is deterministic, which makes the evaluation harness reproducible even without an API key.

## Data handling

No external dataset, scraping, or live customer data is used. The only inputs are the supplied `data/` and `knowledge-base/` files.

## Submission checklist

- [ ] Public/shared GitHub repository
- [ ] README with setup and sample runs
- [ ] `requirements.txt`
- [ ] `.env.example` with no real credentials
- [ ] `eval_report.json`
- [ ] `DESIGN_NOTE.md`
- [ ] Loom walkthrough 3–6 minutes
- [ ] Verify a clean clone runs from `pip install -r requirements.txt`
