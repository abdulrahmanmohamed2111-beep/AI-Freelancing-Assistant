# AI Freelancing Assistant

A DEPI Agentic AI and LLMs capstone that helps freelancers understand a job,
compare it with reviewed experience, plan delivery and prepare editable English
technical and financial proposals. The freelancer reviews, edits and approves
the final offer.

**Submission:** localhost application. **Verification:** 231 unit/UI tests across
26 modules passed on 2026-12-11, plus separate PostgreSQL/RAG and local-model checks.
These are software/evaluation results, not a general AI accuracy percentage.

## Start reviewing here

| Resource | What it explains |
| --- | --- |
| [Documentation index](docs/README.md) | Reading order and all current guides |
| [Final project documentation](docs/FINAL_DOCUMENTATION.md) | Delivered requirements, product boundaries and team |
| [Architecture](ARCHITECTURE.md) | LangGraph pipeline, data flow and persistence |
| [Agent reference](docs/AGENTS.md) | Prompts, inputs/outputs, validators and suggested-file behavior |
| [Testing guide](docs/TESTING.md) and [evaluation record](EVALUATION.md) | Test cases, commands, dated outcomes and limitations |
| [Repository guide](docs/FILE_GUIDE.md) | Source, UI, configuration and test locations |
| [Plan versus delivery](docs/PLAN_VS_DELIVERY.md) | Changes from the preserved initial concept |

## Implemented workflow

1. **Profile:** upload a text-based PDF/TXT CV, review extracted fields/projects,
   save approved evidence and prepare the index. Manual editing is supported.
2. **Analysis:** extract source-linked requirements, deliverables, exclusions,
   questions and suggested files, with provisional complexity and internal importance.
3. **RAG + Matching:** retrieve current, owned evidence and assess direct, partial,
   transferable or undocumented coverage with checked citations.
4. **Estimation:** create editable tasks, dependencies and effort ranges. Python
   calculates contingency, duration and optional project-specific USD pricing.
5. **Proposal:** prepare reviewed client-facing scope, generate technical copy and
   compose validated milestone financial content. Private matching gaps stay private.
6. **Reviewer:** provide private coverage feedback and quoted concerns about the
   saved proposal. It does not rewrite or approve the offer automatically.
7. **Human approval:** save edits, rerun review if needed and explicitly approve
   the current proposal before separate technical/financial Word/PDF exports.

Multiple accounts have separate profiles, indexes and saved opportunities. Users
do not select providers or sample modes. API-first routing falls back to local
Ollama automatically. No external platform application is submitted.

## Local Windows setup

Prerequisites: Python, Git, Docker Desktop with Linux containers, and Ollama for
local fallback. Python **3.14.6** was used for the current unit/integration audit.
Install the pinned requirements in a fresh project environment; a fresh installation
on another machine is not claimed to have been tested by this audit.

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_database.py
if (-not (Test-Path .streamlit/secrets.toml)) {
    Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
}
```

Edit `.streamlit/secrets.toml` locally with the primary API configuration. Keep
keys out of Git and screenshots. See the [owner configuration guide](CONNECT_MODEL_AR.md).
Existing secrets must not be overwritten. The application owner can change the
compatible endpoint/model; the UI does not expose these settings.

```powershell
ollama pull qwen3.5:4b-q4_K_M
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504 --browser.gatherUsageStats false
```

Open [localhost:8504](http://localhost:8504). Alternatively, `./run.ps1` uses the
project environment, with a development-machine fallback when present. Keep Docker,
Ollama and Streamlit running. Later database starts use `docker compose up -d --wait`.
Do not remove the database volume to troubleshoot an ordinary connection issue.

The first evidence-index build may download its FastEmbed model. Prepare the model
and index before the discussion. New accounts start with empty profiles. An owner
can explicitly link a legacy workspace using the administrative command documented
in [AUTH_AR.md](AUTH_AR.md).

## User and demonstration guides

- [Current UI walkthrough](docs/UI_GUIDE.md)
- [Arabic quick start](START_HERE_AR.md)
- [Discussion demo](DEMO_AR.md)
- [Database](DATABASE_AR.md), [RAG/matching](RAG_AR.md), [estimation](ESTIMATION_AR.md)

My profile opens on saved details; **Update profile** opens CV/manual/project editing.
Refresh recovers a valid session and saved stage for up to the absolute 12-hour
session expiry. Unsaved forms and unapproved CV drafts are not autosaved.

Milestones are the current financial workflow. A priced estimate suggests an
editable quote; otherwise enter a quote before financial export. No hourly rate
is stored in the profile and no deposit/payment timing is assumed.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe check_database.py
.\.venv\Scripts\python.exe check_accounts.py
.\.venv\Scripts\python.exe check_estimation.py
.\.venv\Scripts\python.exe check_reviewer.py
.\.venv\Scripts\python.exe check_rag.py
.\.venv\Scripts\python.exe scripts/check_submission_docs.py
```

The unit/UI suite uses controlled fixtures and mocked services. Integration checks
use PostgreSQL with rolled-back synthetic writes. `check_rag.py` uses actual cached
embeddings. Optional `check_delivery_cycle.py` uses local Ollama, actual retrieval
and four exports, taking several minutes. It makes no primary API requests.
See [TESTING.md](docs/TESTING.md) before running live evaluation commands.

## Known boundaries

Evidence coverage is not acceptance probability or a skill test. Source checks do
not prove every semantic judgment; a reviewer model can over-warn or miss issues.
Effort ranges need calibration against real delivery records. The application uses
inference/RAG, not fine-tuning. Scanned CVs/OCR and storing original CV uploads are
not implemented; approved extracted text and reviewed fields are persisted.

Current ownership checks operate in the application and SQL, not PostgreSQL RLS.
The cookie is JavaScript-managed, not HttpOnly. This is not a production-security
certification. Online hosting requires additional deployment and authentication work.

Word/PDF export requires `python-docx`/`reportlab`. An owner-only
`DOCUMENT_EXPORT_PYTHON` or ignored `data/document-runtime.json` may select a trusted
interpreter with these libraries. On the audited development machine, document
exports use a separate Python runtime. The ordinary fresh setup installs both
libraries from `requirements.txt`.

## Team and future work

Abdulrahman Mohamed, Ebrahem Mohamed, Mohamed Hesham, Omar Mahmoud and Salma Mehrez.
Individual roles are not assigned in this documentation version.

Deferred: application tracking, freelance-platform APIs/submission integrations,
Telegram, extra pricing workflows, online hosting, OCR/original-file management,
broader labeled evaluation and effort calibration. The initial planning DOCX is
preserved under [docs/archive](docs/archive/README.md); it does not replace the
current implementation reference.
