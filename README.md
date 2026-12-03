# AI Freelancing Assistant

DEPI Agentic AI and LLMs project. One developer, 15 days, 4 hours per day.
English UI and proposals; multiple freelance domains with a technical focus.

## Current milestone

The opportunity workspace now shows one stage at a time: Analyze job opens
Analysis; Check my fit runs retrieval/matching and opens Matching; Estimate this
project opens Estimation. Completed-stage navigation reuses accepted session
results without new model calls. Failed matching/save attempts retain analysis;
a successful replacement analysis starts a fresh workflow. Estimation shows a
compact delivery table with editing and regeneration in collapsible sections.
Proposal is visibly planned and disabled. Stage navigation reuses session results;
Saved opportunities restores completed matching runs and their latest estimates.
Local account registration and sign-in now bind each freelancer to an owned workspace.
See `AUTH_AR.md` for setup, legacy-owner assignment, session behavior and limitations.

Analysis includes Expected deliverables with verified source quotes, plus an
optional Suggested delivery structure. File names are explicitly implementation
suggestions and never become extra matching requirements. Older analyses fall
back to their requested-task list until reanalyzed; no model runs on navigation.

Time/cost estimation now continues from the saved analysis and matching run.
See `ESTIMATION_AR.md`. Model task-hour ranges are editable; deterministic tools
calculate explicit contingency, duration from project availability and optional
USD pricing from a project-specific rate. Versioned estimates persist in
PostgreSQL and reject stale source revisions. No hourly rate is stored in profiles.

Evidence retrieval and matching now extend the connected LangGraph workflow.
See `RAG_AR.md` for indexing, privacy, scoring, versioning and evaluation limits.
Apply migrations (setup_database.py) after updating. Reviewed CV text/projects
are embedded locally with FastEmbed; pgvector retrieves evidence per capability.
The model service assesses coverage with validated citations; completed stage outputs
persist in PostgreSQL. All user-facing analysis uses live inference.

PostgreSQL + pgvector infrastructure and a versioned schema are prepared in
`compose.yaml` and `migrations/`. See `DATABASE_AR.md`. Run `setup_database.py`
with Docker Desktop running to migrate existing local profiles, then
`check_database.py` for rollback-only integration checks. Until setup succeeds,
legacy administration tools retain SQLite storage; the authenticated web app requires
PostgreSQL and migration 003_accounts. Local PostgreSQL integration checks passed:
vector distance, profile round trip, normalized project rows, revision history
and stale-write rejection. Two legacy profile payloads matched their SQLite
source after migration. Agent/vector tables remain schema preparation, not
full agent workflow persistence. Retrieval/matching stage persistence is now implemented.

My Profile now supports editable details, skills, education, experience, weekly availability,
project creation/editing, per-project review and JSON export. Select My profile
from Open page. The UI uses the signed-in account's owned profile. Synthetic fixtures remain
isolated in development and evaluation tools.

Authenticated profiles, approved CV text, projects, workflow results and account
sessions persist in PostgreSQL. The old Git-ignored SQLite profile file is retained
for recovery and offline legacy tools. Set `FREELANCE_DATA_DIR` only for isolated
legacy tests; the account UI fails closed without PostgreSQL. New registrations
never inherit the existing personal workspace: its owner links it with the local
`manage_accounts.py --claim-legacy USERNAME` command after registering.
Upload CV is the default profile tab. It supports UTF-8 TXT and text-based PDF
(5 MB, 20 pages, 30,000 extracted characters maximum). Scanned, encrypted or
unreadable PDFs are rejected with an explanation; OCR is not included.
Common email/phone patterns are redacted before a user-editable text preview;
this is not comprehensive anonymization. Only clicking Extract profile sends the
preview text to the configured provider. The user reviews and can edit every
extracted field and project, then explicitly approves saving. The raw upload is
not persisted. Approved source text and project quotes are saved locally for
future retrieval. Removing private details in the preview also removes them from
that retained source text. Empty imported fields preserve existing values;
nonempty fields replace them. Availability is preserved. Exact-source reimports
update matching project IDs rather than duplicating them. Changed source files
can create additional projects and should be reviewed before approval.

Hourly rate has been removed from profiles and old saved records are migrated.
Pricing belongs to a future per-job estimate. RAG retrieval and matching are available through the evidence index.
Synthetic CV fixtures are for isolated development and evaluation only.

Streamlit job intake and a LangGraph workflow:
`START -> prepare -> analyze -> verify -> END`.
Failed JSON/schema/evidence validation routes back to analyze once, then stops.
Pydantic validates structured output. Every requirement must quote the original job.
Quote presence does not prove semantic correctness: human review is still required.

The service automatically tries the configured API first, then Ollama on a service
failure. Users do not select a provider or analysis mode. If both services fail,
they see a generic request to try again in a few minutes. Provider failures are
logged without request text or credentials. A temporary API cooldown avoids
repeated calls during an outage; later requests retry the primary automatically.
No model or API key is included. No model quality claims have been established.

## Run on Windows

From this project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If `venv` fails during ensurepip, install pip into that environment with:

```powershell
python -m pip --python .\.venv\Scripts\python.exe install -r requirements.txt
```

The application owner configures `.streamlit/secrets.toml` using the example file.
API_BASE_URL, API_MODEL and API_KEY configure the primary service; legacy
compatible-api LLM_* settings remain supported. OLLAMA_BASE_URL and OLLAMA_MODEL
configure the fallback (defaults: http://127.0.0.1:11434 and qwen3.5:4b-q4_K_M).
Environment variables also work. Legacy local LLM_* environment settings cannot
replace the primary API. `.env` files are NOT loaded automatically. Users simply
paste a job and click Analyze job; no model settings appear in the UI.

Ollama must already be running with the chosen model installed. Do not expect a
cloud app's localhost to reach your laptop. Use a reachable HTTPS model endpoint
for cloud deployment. Remote job text is transmitted to the configured provider.

## Project map

- `app.py`: English UI, session-local results and JSON export.
- `assistant_core/schemas.py`: data contract and source-quote validation.
- `assistant_core/providers.py`: model adapters and safe connection errors.
- `assistant_core/workflow.py`: LangGraph nodes and bounded repair loop.
- `assistant_core/sample.py`: fixed demonstration data.
- `tests/`: graph, validation, provider and UI checks without paid model calls.

## Verify

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Deployment preparation

Deploy this directory as the repository root; select `app.py` as the Streamlit
entrypoint. Configure credentials through deployment secrets, never source code.
Use durable PostgreSQL, apply migrations and review `AUTH_AR.md` before hosting.
Completed matching runs and estimates persist per account; analysis-only runs
and unsaved drafts still live in the Streamlit session. HTTPS, deployment-specific
registration/usage controls and a password-recovery flow remain deployment work.
Local registration, session validation and ownership checks are implemented;
this change does not publish the app or constitute an independent security audit.

## Remaining milestones

1. Durable original-CV file management, broader retrieval evaluations and ranking improvements.
2. Calibration of matching scores, critical gaps and real-world effort estimates.
3. Proposal and reviewer agents, bounded revision and human approval.
4. Durable graph checkpoints, application tracking and PostgreSQL/pgvector.
5. Labeled evaluations, deployment hardening and final demonstration.

RAG retrieval and cited matching run after analysis, followed by optional estimation.
Technical and financial proposal generation, reviewer loops and durable LangGraph
checkpoints remain pending.

## References

- https://docs.langchain.com/oss/python/langgraph/graph-api
- https://docs.ollama.com/api/chat
- https://docs.streamlit.io/develop/api-reference/app-testing
