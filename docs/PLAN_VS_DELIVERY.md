# Initial plan versus delivered implementation

Reviewed on 2026-12-11. The [original concept](archive/README.md) explicitly states
that its contents are targets, not claims of completion. It should remain an
initial baseline; the [final documentation](FINAL_DOCUMENTATION.md) describes
what the submitted code actually does.

## Recorded scope changes

| Initial concept | Delivered state | Decision |
| --- | --- | --- |
| React/Next.js frontend and FastAPI REST backend | Streamlit UI calling modular Python services | Changed to fit the local demonstration scope; no REST endpoints are claimed |
| One active user, later multi-user expansion | Accounts with separate owned workspaces, profiles and saved results | Expanded and implemented |
| CV/portfolio upload | Text PDF/TXT CV extraction, approval and manually reviewed projects | Implemented with boundaries; OCR and retaining original files are deferred |
| Manual intake plus optional URL/API imports | User-pasted job descriptions | Manual entry delivered; platform/URL connectors deferred |
| PostgreSQL and semantic retrieval | PostgreSQL/pgvector, actual FastEmbed embeddings and filtered retrieval | Implemented |
| Analysis, matching, estimation, proposal and validation roles | Five connected logical agents, with Reviewer as the validation role | Implemented with explicit human boundaries |
| Human approval before external submission | Human approval before export | Implemented for export; no external application submission exists |
| Tracking application states | Saved opportunity/stage history, without an application-tracking feature | Tracking deferred; reserved schema is not a shipped product feature |
| LangGraph durable checkpointing | Master LangGraph plus application-level PostgreSQL stage/session recovery | Alternative persistence implemented; durable graph checkpointing not claimed |
| Metrics for latency, tokens and cost | Stage timing/trace and declared local evaluations | Partial; no comprehensive token/cost observability dashboard |
| Broad labeled evaluation | Controlled regression fixtures, limited synthetic live probes and manual cross-domain review | Partial; independent labeled generalization benchmark remains future work |
| Docker application deployment, CI and hosting | Docker Compose for the database; local Streamlit process | Localhost delivery; no app container, remote CI result or online deployment is claimed |
| Telegram and approved job-provider integration | No connector in the submitted workflow | Deferred |
| Multiple quotation/payment modes | Milestone-based UI with editable quote and terms | Additional pricing workflows deferred |
| Six-week proposed delivery schedule | Incremental development and validation history | Original estimate retained as a plan, not represented as a measured completion schedule |

## How to maintain the initial document

Keep the supplied DOCX under the planning archive without rewriting it to pretend
these choices were known from the start. If a revised planning document is needed,
give it a new revision/date and describe the changes. For submission, lead reviewers
to the final documentation, architecture and evaluation record. The archive is
supporting history, not a second competing current specification.

Do not copy the draft `/api/...` endpoint list into final API documentation: those
endpoints are not implemented. Source functions and typed agent contracts are the
current integration surface. Do not describe application tracking as delivered
merely because `application_events` exists in a migration.
