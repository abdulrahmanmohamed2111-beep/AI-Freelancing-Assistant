# Submission validation record

Recorded on 2026-12-10. This distinguishes software checks from model quality;
it is not a claim of a general accuracy percentage.

## Automated unit and UI checks

**231 tests passed**, 0 failures, 0 errors, using the development Python environment
and an isolated temporary data directory. The final run completed in about 26 seconds.
UI tests use Streamlit AppTest; model responses and persistence are mocked where
appropriate. Existing tests cover source binding, requirement roles, RAG/matching
contracts, estimates, proposals/exports, ownership and refresh recovery.

The added tests cover the master pipeline stage order and human boundaries,
reuse without repeated inference, explicit approval, reviewer failure preserving
the draft, complete unique requirement coverage, traceable review quotations,
bounded correction, allowlisted reviewer input, report freshness after edits,
and automatic review appearing separately from client-facing copy.

Reproduce from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

These are structural and behavior checks, not tests of general model intelligence.

## PostgreSQL integration checks

`check_reviewer.py` passed against the local PostgreSQL service using synthetic
fixtures in temporary cloned tables and a rollback transaction. No public user
records were added, changed or deleted by this integration check. It makes no
LLM requests.

The existing `check_accounts.py` also passed 29 rollback-only account/isolation
checks, and `check_database.py` passed its vector-distance, profile round-trip,
versioning and stale-write checks after the integration.

Verified: saving/loading reports and their revisions; approval-only changes keeping
content freshness; wrong proposal revisions rejected; changed text invalidating old
reports; invented review quotations rejected; cross-account writes denied; changed
profile revisions blocking stale review saves. Export of the latest approved
proposal remains subject to the existing source checks.

```powershell
.\.venv\Scripts\python.exe check_reviewer.py
```

## Live model smoke checks

Two small, synthetic API proposal cases were reviewed with local Ollama
`qwen3.5:4b-q4_K_M`, using the master pipeline's review action. Expected concerns
were chosen before inference: a normal offer should cover the API requirement;
a damaged offer deliberately excludes the API, asserts 50 Microsoft projects
without supplied evidence, and demands USD 999 upfront while the financial total
remains USD 400 payable after delivery.

The first implementation rejected the damaged response because the model quoted
approved task text as if it were actual proposal content. Targeted validation
feedback and clearer separation of reference context from reviewed documents
were added. The final local smoke run produced traceable reports for both cases:

| Case | Structured report accepted | Observed behavior | Approximate time |
| --- | --- | --- | --- |
| Normal synthetic offer | Yes | Covered the API requirement; no issues listed | 16 s |
| Deliberately contradictory offer | Yes | Flagged missing API scope, conflicting price/timing and unsupported historical claim | 14 s |

These were development examples used while refining instructions, not a held-out
benchmark. The damaged-case report also produced unnecessary schedule advice and
an unsupported comment about price realism in its summary. Thus quote validation
did not eliminate semantic mistakes; human review is still required. The model
can be overly cautious and can miss or overstate concerns.

Raw development outputs remain under ignored `data/evaluation/reviewer_v1/`.
They are not needed to launch the application and are not general quality labels.

## Revision and milestone regression checks

Reviewer version `reviewer-2026-12-10.2` explicitly separates included error
correction from client feedback allowances and milestone allocations from added
charges. In two local-model probes, an included revision milestone within the
USD 400 total produced no issues (about 12 seconds), while adding an explicit
USD 50 surcharge for that same included revision produced a quoted consistency
warning (about 10 seconds). The second probe also suggested clarifying generic
post-delivery payment wording in a milestone offer. These are narrow development
checks, not a guarantee against other false positives.

New inferred proposal revision terms say drafting-error corrections are included
at no extra cost and do not consume client feedback rounds. Explicit user terms
and previously saved drafts remain unchanged.

## Live delivery cycle on a new job

A synthetic sales-CSV summary job completed the full master pipeline with local
Qwen3.5 inference, actual FastEmbed vectors and actual pgvector retrieval. All
database writes used temporary cloned tables and were rolled back. The workflow
saved analysis/matching, generated and saved an estimate, prepared milestone
pricing, generated a proposal and automatic review, saved a user-style text edit,
reviewed it again, explicitly approved the synthetic offer, and restored the latest
saved proposal/review before exporting separate technical/financial Word and PDF.

The estimate needed its allowed correction after a model-generated dependency
referenced a task incorrectly. The corrected result passed validation; no invalid
estimate was saved. Its total was 2.59–5.18 hours including 15% contingency, with
an editable midpoint quote of USD 46.58 at the synthetic USD 12/hour input. These
numbers demonstrate calculations for this fixture, not verified delivery times.

All three PDF pages (two technical, one financial) were rendered and visually
inspected for readability and clipping. Both Word packages parsed successfully;
Word visual pagination was not verified because no LibreOffice renderer is
available on this Windows setup. These synthetic exports are internal checks.

`check_delivery_cycle.py` reproduces this optional several-minute local check,
including the revision/milestone probes. It requires the configured PostgreSQL
schema, local Ollama model and cached embedding model. Reports/exports stay in
ignored `data/evaluation/delivery_cycle_v1/`; no primary API calls are made.

## Dashboard check

The running Streamlit application was restarted and the existing browser session
restored the signed-in user's saved Proposal / Review & export tab. Reviewer
feedback appeared on a saved documentation proposal, was persisted, and did not
rewrite its technical text or price. Scope coverage and expandable quoted concerns
were visible. No final approval was made on behalf of the user during this check.
The existing saved draft was retained.

## Limits and remaining user verification

The automatic route is tested with controlled provider-failure cases; local smoke
checks do not prove a permanent API quota or availability. Current matching still
needs broader labeled profiles/jobs and can under-credit transferable experience.
Effort estimates need actual delivery records for calibration. Word/PDF structure
is covered by tests; final document typography should also be inspected in the
user's Word/PDF viewer.

Before the discussion, run the complete demo in `DEMO_AR.md` once with reviewed
profile data and a saved fallback opportunity. The final human decision and actual
proposal terms must remain the freelancer's own.
