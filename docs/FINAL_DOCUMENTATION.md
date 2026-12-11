# AI Freelancing Assistant: final project documentation

Implementation reference reviewed on **2026-12-11** for the DEPI Agentic AI and
LLMs capstone. Delivery target: a working **localhost** application. This document
describes the submitted implementation, not every feature in the initial plan.

## Product purpose

The application helps a freelancer understand a job, compare its requirements
with approved CV/project evidence, plan the work and prepare client proposals.
It produces a reviewed starting point that the freelancer can edit and approve.
It does not replace the freelancer's decision to offer work, establish practical
competence, predict client acceptance or submit an application to a platform.

The interface and generated proposals are English. Workflows support technical
and nontechnical project descriptions. Development examples include APIs,
automation, data cleaning, static websites and software user documentation.

## Team

| Member |
| --- |
| Abdulrahman Mohamed |
| Ebrahem Mohamed |
| Mohamed Hesham |
| Omar Mahmoud |
| Salma Mehrez |

Individual role assignments are intentionally not specified in this version.

## Delivered functional scope

| ID | Capability | Implemented behavior |
| --- | --- | --- |
| D-01 | Separate user accounts | Sign-in, password hashing, account-owned workspaces and expiring sessions |
| D-02 | Reviewed freelancer profile | PDF/TXT text extraction, editable draft approval, skills and project evidence |
| D-03 | Evidence indexing | Approved text and reviewed projects chunked, embedded and stored in pgvector |
| D-04 | Job analysis | Source-linked requirements, requested deliverables, exclusions, questions and provisional complexity |
| D-05 | Evidence matching | Requirement-level cited judgments, direct and related coverage scores and private gaps |
| D-06 | Delivery estimation | Editable tasks, dependencies, hour ranges, assumptions, risks and optional project pricing |
| D-07 | Proposal preparation | Editable English technical copy and deterministic milestone financial content |
| D-08 | Proposal review | Private requirement coverage, quoted concerns and suggested edits from the Reviewer Agent |
| D-09 | Approval and export | Explicit approval of a current saved proposal, separate technical/financial Word and PDF downloads |
| D-10 | Saved workflow recovery | Versioned accepted results, saved opportunity reopening and valid-session refresh recovery |
| D-11 | Model routing | API-first operation, automatic local Ollama fallback and user-facing retry errors |

See [the UI walkthrough](UI_GUIDE.md) for the screen sequence and
[the testing guide](TESTING.md) for verification scope.

## End-to-end behavior

1. The user signs in and updates their profile. Extracted CV content is reviewed
   before it becomes approved evidence; the original uploaded file is not retained.
2. The user prepares the current profile for matching. A later profile edit makes
   the previous evidence index out of date.
3. A pasted job description becomes a source-bound analysis. Internal importance
   judgments are independent of the freelancer's evidence and desired score.
4. Matching retrieves only owned, current excerpts and assesses experience against
   actual work requirements. Delivery conditions remain planning obligations.
5. Estimation converts scope into tasks. Python computes totals, contingency,
   calendar duration from availability and optional USD pricing.
6. The user reviews the scope and commercial terms to offer. Proposal generation
   uses a restricted client-facing context without private matching gaps or scores.
7. The reviewer inspects saved proposal content. The user may edit and request a
   fresh review, then explicitly approve the current version before exporting.

Stages share accepted outputs through the master LangGraph. Human input boundaries
are deliberate. The application stores stage versions in PostgreSQL; it does not
operate a separate LangGraph durable checkpointer service. See
[the architecture](../ARCHITECTURE.md) and [agent contracts](AGENTS.md).

## Data, models and privacy

PostgreSQL stores accounts, profiles, reviewed projects, text chunks, vectors,
jobs, workflow runs, stage revisions, proposals and sessions. Records are scoped
by `workspace_id` and checked against the authenticated owner. Schema definitions
are in [migrations](../migrations/).

FastEmbed uses `BAAI/bge-small-en-v1.5`, with 384-dimensional vectors. Retrieval
uses exact cosine search with owner, revision and model/dimension filters. The
system uses inference and RAG, **not fine-tuning or model training**. English is
the intended embedding/evaluation language in this submission.

The owner configures model services. The example primary API is Groq-compatible;
local fallback uses Ollama `qwen3.5:4b-q4_K_M`. Users do not select providers.
Necessary job/profile excerpts may be sent to the configured API. Common phone
and email patterns are redacted during CV intake, but users must review remaining
private details; this is not guaranteed full anonymization.

Keys, database credentials, real CVs, caches and raw evaluation outputs remain in
Git-ignored locations. Passwords are not sent to model services. See
[account controls and limitations](../AUTH_AR.md).

## Validation and limitations

The current audit reran **231 unit/UI tests across 26 modules** and separate
PostgreSQL checks. Detailed commands and dated outcomes are in
[the testing guide](TESTING.md) and [evaluation record](../EVALUATION.md).

Source references, schema validation and deterministic arithmetic are useful
controls, but do not establish semantic accuracy, realistic delivery hours or
exhaustive reviewer coverage. Matching can under-credit transferable experience.
Effort estimates are not calibrated against actual completed-project records.
Scanned CVs require OCR outside this version. Account controls have not undergone
an independent security audit; the session cookie is JavaScript-managed rather
than HttpOnly. Online deployment requires additional operational and security work.

## Delivered artifacts and future work

The deliverable includes source code, migrations, pinned requirements, configuration
examples, synthetic fixtures, automated tests, operating guides, the architecture,
agent contracts and evaluation records. PowerPoint presentation files are separate
submission artifacts; they are not required to launch the application.

Deferred features: application tracking, platform job APIs/submission integrations,
Telegram, additional pricing workflows, online hosting, OCR/original-file management,
broader labeled evaluation and effort calibration. No feature is considered shipped
merely because a table or draft design exists for it.

The [plan-versus-delivery record](PLAN_VS_DELIVERY.md) explains changes from the
original concept. The [archived initial document](archive/README.md) remains intact.
