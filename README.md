# AI Freelancing Assistant

A DEPI Agentic AI and LLMs capstone that helps freelancers understand opportunities,
compare requirements with their reviewed experience, plan delivery, and prepare
editable English technical and financial proposals. It assists the freelancer;
the freelancer chooses what to offer and approves the final documents.

## Delivery scope

The submission runs on **localhost** with Streamlit, PostgreSQL/pgvector and an
API-first model service with automatic Ollama fallback. Multiple accounts have
separate profiles, evidence indexes and saved opportunities. Users do not select
models or demo/connected modes. No application is submitted to an external platform.

Implemented workflow:

1. **Profile:** upload a text-based PDF/TXT CV, review extracted fields/projects,
   approve saving, and build the evidence index. Manual edits are also supported.
2. **Analysis Agent:** extract source-linked requirements, deliverables, exclusions,
   open questions and suggested files. Assess provisional project complexity and
   internal requirement importance; these are scope judgments, not ability scores.
3. **RAG + Matching Agent:** retrieve owned, current profile excerpts and assess
   direct, partial, transferable or undocumented evidence with checked citations.
4. **Estimation Agent:** produce editable delivery tasks, dependencies, effort
   ranges, assumptions and exclusions. Code calculates contingency, duration and
   optional project pricing; missing profile evidence does not add learning time.
5. **Proposal Agent:** draft an editable English technical proposal using reviewed
   client scope. Financial amounts and milestone totals are calculated and validated
   by code. Private matching gaps and scores are excluded from the client context.
6. **Reviewer Agent:** check saved client copy against its approved scope, selected
   experience facts and commercial terms. Return requirement coverage and quoted
   concerns with suggested edits. It neither rewrites nor approves automatically.
7. **Human approval:** save edits, rerun review when needed, and explicitly approve
   the current version before downloading separate Word/PDF proposals.

Navigation reuses accepted outputs. A new estimate makes an older proposal stale.
A review is tied to a hash of its proposal text, context, price and terms; editing
those invalidates the displayed review. Approval alone does not invalidate it.
Reviewer failure preserves the draft and allows retry or manual human review.
New inferred revision terms explicitly include correction of drafting errors at
no extra cost without consuming client feedback rounds. Explicit user terms are
preserved. Reviewer instructions distinguish milestones within the total from
additional charges; a separate revision line alone is not double billing.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the graph, contracts, persistence and
failure behavior. The master LangGraph in `assistant_core/pipeline.py` connects
all stages with explicit human input boundaries. Existing analysis/estimation
subgraphs retain their bounded correction loops. PostgreSQL stores stage versions;
this is application-level persistence, not a LangGraph checkpointer service.

## Local Windows setup

Prerequisites: Python, Git, Docker Desktop and Ollama for local fallback.
Run these commands from the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_database.py
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Edit `.streamlit/secrets.toml` locally with the primary API configuration.
Do not overwrite an existing secrets file. Never commit keys, `.env`, private CVs
or `data/`. The example uses an OpenAI-compatible Groq endpoint; `API_MODEL` can
be configured by the application owner. User-facing settings do not expose this.

```powershell
ollama pull qwen3.5:4b-q4_K_M
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504 --browser.gatherUsageStats false
```

Open [localhost:8504](http://localhost:8504). Keep Docker and Ollama running.
On this development machine, `../../work/venv/Scripts/python.exe` is an existing
interpreter alternative; this path is not portable to a fresh clone.
`setup_database.py` starts Compose, applies migrations and retains any original
legacy SQLite data. The authenticated application requires PostgreSQL.
FastEmbed may download its embedding model on the first evidence-index build;
prepare the index before the demonstration.

Register/sign in, then import and approve a profile. Rebuild the evidence index
after profile changes. A new account starts empty; only the local owner can link
an existing legacy workspace using `manage_accounts.py --claim-legacy USERNAME`.

## Using the application

See [START_HERE_AR.md](START_HERE_AR.md) for the Arabic walkthrough and
[DEMO_AR.md](DEMO_AR.md) for a discussion/demo script.

My profile opens with saved profile details. Select **Update profile** to access
CV upload, manual profile editing and Project evidence. **Back to profile** returns
to the details view; save edits before leaving the editor.

Milestones are the current financial workflow. A priced estimate suggests an
editable quote from the midpoint of its calculated range. An unpriced estimate
requires a quote to enable financial export. Suggested stage amounts sum exactly
to that quote; no deposit, payment date or hourly rate is assumed for the profile.
A technical draft can be prepared before a price is set.

In Review & export, review the agent feedback, edit the copy and save it. After
content changes, request another review of the saved version if desired. Only an
explicitly approved, current saved version can be exported. Reviewer suggestions
are private and do not appear in the downloaded proposals.

Refresh restores a valid session and its saved workflow/stage for up to the
server's 12-hour session expiry. Unsaved form edits and unapproved CV drafts are
not autosaved. Logout revokes the session. See [AUTH_AR.md](AUTH_AR.md).

## Validation and limits

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe check_database.py
.\.venv\Scripts\python.exe check_accounts.py
.\.venv\Scripts\python.exe check_reviewer.py
```

Unit/UI tests use controlled fixtures and mocked services. Database checks use
rollback transactions. Live-model smoke checks are a separate evaluation; see
[EVALUATION.md](EVALUATION.md). Passing structural checks is not a general model
accuracy percentage. Matching scores are weighted **evidence coverage**, not
acceptance probability or a measured skills test. Real-world effort is not
calibrated against actual delivery records. Broad or transferable experience can
still be interpreted too conservatively, and generated claims need human review.

For an optional live local-model delivery-cycle check, run
`python check_delivery_cycle.py` with PostgreSQL, the cached embedding model and
Ollama `qwen3.5:4b-q4_K_M` available. This takes several minutes, uses synthetic
profile/job data, rolls back database writes, and saves reports and sample exports
under ignored `data/evaluation/delivery_cycle_v1/`. It does not call the primary API.

Source-quote checks establish traceability, not entailment. The Reviewer Agent is
another model-based opinion, not an independent guarantee. It reviews bounded
client copy, not full CVs or private matching notes, and does not create a quality
score for the freelancer. Draft correction is manual, avoiding unbounded loops.

The uploaded raw CV file is not retained: approved extracted source text and
reviewed fields are stored. Scanned PDFs/OCR and original-file management are not
implemented. The session cookie is JavaScript-managed, not HttpOnly. Current
account isolation is enforced by application ownership checks and workspace-filtered
SQL, not PostgreSQL RLS or an independent security audit. Online hosting needs
additional deployment/authentication hardening and is outside this submission.

Word/PDF export uses `python-docx` and `reportlab`. An optional trusted
`DOCUMENT_EXPORT_PYTHON` or ignored `data/document-runtime.json` can select an
interpreter with these libraries. Word layout should be inspected in Word;
programmatic file checks do not replace visual review.

## Project map

| Area | Main files |
| --- | --- |
| UI and stage navigation | `app.py`, `profile_page.py`, `estimate_ui.py`, `proposal_ui.py` |
| Master orchestration | `assistant_core/pipeline.py` |
| Analysis and scope | `workflow.py`, `schemas.py`, `priorities.py`, `requirement_units.py` in `assistant_core/` |
| Evidence retrieval and matching | `assistant_core/rag.py`, `assistant_core/matching.py`, `RAG_AR.md` |
| Delivery estimation | `assistant_core/estimation.py`, `ESTIMATION_AR.md` |
| Proposals and review | `assistant_core/proposal.py`, `proposal_contracts.py`, `proposal_store.py`, `reviewer.py`, `proposal_export.py` |
| Database and sessions | `migrations/`, `assistant_core/database.py`, `runs.py`, `auth.py`, `resume.py`, `DATABASE_AR.md`, `AUTH_AR.md` |
| Provider routing | `assistant_core/providers.py`, `.streamlit/secrets.toml.example` |
| Tests | `tests/`, `check_database.py`, `check_accounts.py` |

## Future work

Deferred beyond the local submission: application tracking; freelance-platform
job APIs and submission integrations; Telegram delivery; extra quotation/payment
modes; online hosting and production authentication; original CV file management;
broader labeled RAG/matching evaluations and effort calibration.

These are not required to run the submitted analysis-to-reviewed-proposal workflow.
