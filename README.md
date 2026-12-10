# AI Freelancing Assistant

DEPI Agentic AI and LLMs project. One developer, 15 days, 4 hours per day.
English UI and proposals; multiple freelance domains with a technical focus.

## Current milestone

Estimation now requires a concrete explanation for each task's lower and upper
effort bounds, using proficient-developer delivery with minimal scope and no hidden
contingency or learning time. Fractional-hour tasks are supported. Exact duplicate
deliverables are rejected in fresh plans; final verification must be explicit in
the planned work. Per-task assumptions and range explanations make scope and time
judgments reviewable; structural checks do not certify productivity or semantic completeness.
Task-title prerequisites are resolved to canonical dependency indices by code.
Saved legacy estimates remain readable, with an updated-rules
notice. This is planning guidance, not measured productivity calibration.

New matching results separate direct evidence from transferable knowledge/work,
show both disclosed coverage calculations, and apply analysis importance automatically
(1×/2×/3× internally). Analysis assigns source-linked importance after normalizing requirements,
labels client-stated versus inferred importance, and separates explicit client
gates from weights. No weight selectors or priority review step are exposed to users;
the automatic decision and its source are retained for diagnosis. Missing gate evidence
warns independently of the score. Unavailable analysis falls back to equal weights
with an incomplete-scope notice. Analysis also shows provisional Simple/Moderate/Complex
project complexity with source-linked factors and unknowns, separate from personal fit.
Scope assessment selects numbered original source references instead of regenerating
quotations; the server attaches the text and distinguishes inferred importance.
An unavailable scope assessment can be retried without rerunning job analysis.
A focused review checks unverified requirements for related
evidence without upgrading direct proof. Conservative requirement normalization
stabilizes supported English templates and audits recognized source sentences for omitted
capabilities, including the opening Python/FastAPI requirement. Qualifications and unknown wording stay
intact. Older saved runs retain their original units and scores. See `RAG_AR.md`.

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

## Cross-domain validation update (2026-12-10)

New analyses require an explicit capability/constraint category from either
provider and select original job-clause references instead of rewriting quotes. Saved legacy analyses remain readable. Clear standalone English
statements explicitly marking work as excluded/not required/out of scope are preserved from their original source clauses and excluded from
experience scoring. Conditional/mixed wording and imperative negations still need semantic review;
negative acceptance criteria are not automatically excluded.

Matching and its evidence reviewer select IDs of supplied CV excerpts. Code
resolves those IDs to original source text, then validates that each citation
belongs to that requirement. Transfer review sends each source chunk once in a
shared catalog, preserving per-requirement allow-lists and avoiding repeated CV
text that can overflow local context. Existing canonical citations are still validated.
Traceability does not establish that a claim follows from its citation.

Effort instructions apply across freelance domains, require distinct task
contributions and keep scope exclusions out of standalone billable work.
Coverage repairs identify missing indices and ask for consolidation rather than
extra tasks that duplicate existing work. Hours remain uncalibrated suggestions.

Local development comparisons use frozen jobs/CV snapshots in temporary
PostgreSQL tables with rollback. Their acceptance counts are not general model
accuracy. API quality and independently reserved dashboard cases are separate
checks. Raw CV snapshots and outputs stay under ignored data/evaluation/.

Local generation keeps an 8k context for analysis/drafts and reserves a bounded
16k context for evidence review and estimates. Local estimates may generate up
to 8k output tokens to reduce incomplete structured replies. These settings
consume more local memory; development verification uses Qwen3.5 4B Q4_K_M.
Source-based semantic checks distinguish workflow automation from manual data
analysis and require each part of compound claims to be evidenced. These checks
are model instructions and reviews, not a guarantee of correct interpretation.

## Source binding and requirement roles

New scope factors select opaque requirement references. Code displays the
selected requirement description and its original quote as one pair; model
explanations cannot be attached to a different source index. Explicit importance
and gate references use a separate source-reference namespace.

New analyses distinguish actual work from handover, delivery conditions and scope
constraints. Matching/RAG assess work only, with stable capability indices. Plans
still cover substantive outputs, file delivery and revision/format obligations.
Legacy results retain their previous interpretation until analyzed again.

Clear English source clauses and omitted output clauses have conservative
source-preserving recovery. Not-required scope lists keep their original wording;
they are not rewritten into prohibitions. These checks do not establish general
semantic accuracy, calibrated match percentages or accurate real-world hours.

## Client proposals

After saving an estimate, open Proposal. Review the client task copy, optionally
select already-cited profile excerpts for the background, and review the suggested
payment milestones. Milestones are the only current pricing workflow; there is no
pricing-mode selector. Before a quote is set, stage names remain visible with
amounts unset, and an unpriced technical draft can still be prepared. Matching
scores never block this stage. No score, gap, CV dump or private estimate notes
are sent to the proposal generator. Client copy is explicitly reviewed separately.

The generator drafts the summary, approach, resources, specifications and next
step. Code inserts the approved scope, time ranges, selected background excerpts,
prices and user-defined terms. Edit the technical text, quoted amounts and payment
terms in Review & export. Approve and save to download separate technical and
financial Word/PDF documents. Financial export requires a positive project price;
milestone amounts must sum exactly to it. No deposit or revision count is assumed.

For a new priced estimate, setup suggests payment milestones from the delivery
tasks and uses the midpoint of the recomputed cost range as an editable initial
quote, clearly labeled in the UI. An unpriced estimate leaves the quote unset.
Entering a quote distributes it in proportion to midpoint task effort, with exact
cent rounding and a minimum cent per stage. These are editable payment suggestions,
not agreed client terms. Changing the quote refreshes the suggested split; normal
reruns retain table edits. An existing saved schedule takes precedence at its saved
total. There is no additional model call or inferred deposit/payment date.

Proposal versions are stored under the authenticated workspace/run and tied to
source revisions. Upstream changes require a refreshed proposal, and export checks
the latest saved approval and source revisions. Human approval is a review action,
not proof that generated prose is accurate; the separate semantic Reviewer Agent
is still pending. The current checks validate structure, citations, ownership,
numeric consistency and known private-assessment phrases, not every possible claim.

Deployment installs `python-docx` and `reportlab` from requirements.txt. An owner
can optionally set `DOCUMENT_EXPORT_PYTHON` or ignored `data/document-runtime.json`
with a trusted Python interpreter containing both packages. Only approved client
text is sent to that isolated worker; no API credentials or raw profile data.
This desktop uses the bundled document runtime because PyPI DNS was unavailable.

Proposal exports keep the Timeline block together and render milestone amounts
in native Word/PDF tables. PDF typography substitutes supported hyphens for
Unicode nonbreaking hyphens unsupported by the bundled font; stored copy and
Word retain the original text. Word layout still requires visual review in Word.

New proposal specifications are inserted from approved requirements rather than
generated as new commitments. Optional task outputs are highlighted before
generation for explicit scope review. Generation instructions require future
tense and client-supplied resources, not the freelancer's own tools; remaining
free prose still needs review. Previously saved copy is not silently rewritten.
For short schedules, new drafts show estimated effort and leave delivery dates
to agreement unless a client-facing schedule is entered. Method-only payment
terms such as PayPal explicitly leave payment timing pending; the application
does not choose deposits, due dates or acceptance conditions for the user.

New drafts choose a bounded specifications heading suited to the deliverable:
Technical Specifications or Scope and Delivery Requirements. The heading is model
selected; requirement text remains source-derived. Plain standalone revision
allowances are routed to Revision Terms in both offers, preserving the stated
count and distinguishing client feedback from correction of drafting errors.
Explicitly entered revision terms take precedence. Ambiguous or compound clauses
are retained rather than dropping work based on a keyword. Legacy saved copy is
unchanged until a new draft is generated.

## Future work: quotation and payment options

Extend the current milestone workflow with separate controls for quotation status
and payment structure: an explicit technical-only offer, a single project quote,
and one payment or staged payments. A fixed total and milestone payments can
coexist; the interface should represent them as separate decisions. These options
are deferred for the current version. Existing fixed-price records remain readable;
new priced proposals from the current interface use milestones.

## Refresh and session recovery

Apply database migrations (`database.migrate()` / the normal setup command) before
running this version: migration 004 adds an allowlisted progress checkpoint to
each revocable account session. An opaque session cookie restores authentication
after browser reload within the existing 12-hour server expiry. Passwords are
never stored in the browser, and cookies are never accepted without database
validation of expiry, account status and ownership. Logout revokes the session
and removes the cookie.

Checkpoints restore the page, saved workflow and stage, or the accepted analysis
before matching has created a saved run. Saved stages are read from PostgreSQL;
refresh does not call agents again. The proposal's selected tab is tracked with
Streamlit's native query-parameter binding (only its display label, no credential).
Unsaved form edits and CV-upload drafts are not autosaved: explicitly save proposal,
profile and estimate changes before reloading.

The cookie bridge uses trusted static Streamlit v2 component JavaScript and opaque
data, with SameSite=Strict and Secure on HTTPS. This is a JavaScript-managed cookie,
not HttpOnly. Production hardening should move session issuance to an HttpOnly
server endpoint or supported identity-provider flow. The current server-side
session revocation/expiry and workspace checks remain mandatory.
