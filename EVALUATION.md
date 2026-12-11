# Submission validation record

## Current audit: 2026-12-11

This records executed checks and separates software correctness from model quality.
The [testing guide](docs/TESTING.md) contains commands and case descriptions; the
[machine-readable record](docs/testing/submission-checks-2026-12-11.json) contains
all 231 test identifiers and the source revision at audit time.

| Layer | Current result | Scope |
| --- | --- | --- |
| Unit/UI suite | 231 passed, 0 failures, 0 errors, 26 modules, 19.974 seconds | Controlled fixtures, Streamlit AppTest and mocked services; isolated data directory |
| PostgreSQL basic checks | Passed | Real pgvector distance, profiles, projects, versions and stale writes |
| Account/isolation checks | 29 passed | Real PostgreSQL and fixed test vectors; session/owner boundaries; rolled-back writes |
| Estimate persistence | Passed | Revisions, source coverage, tampered totals, concurrent/stale/foreign saves |
| Reviewer persistence | Passed | Saved reports, current fingerprint, quotation and ownership checks |
| RAG integration | Passed | Real cached FastEmbed vectors, exact pgvector retrieval, filters, idempotence and stale-index rejection |
| Local full delivery cycle | Passed through save/edit/review/approval/restore and four exports | Synthetic CSV case, real Ollama + embeddings + PostgreSQL, no primary API requests |

These commands were rerun during this audit. All listed database checks passed
against the local service and test writes were rolled back. No user profile was
modified to obtain these outcomes.

## Live-model case observations

Local model: `qwen3.5:4b-q4_K_M`. An included revision milestone within a USD 400
fixture total produced no issues (15.63 seconds). Adding an explicit USD 50 charge
for that same included revision produced a quoted consistency warning (9.61 seconds).
The reviewer also suggested clarifying generic payment-after-delivery wording;
this extra advice is not counted as a proven defect in the original offer.

The full-cycle case asked for a Python/pandas sales CSV summary, category totals,
a reproducible script, setup guide, basic tests and one feedback revision, with
no dashboard, ML or live-database connection in the client deliverable. The profile
and job were synthetic, separate from real user profiles. Actual FastEmbed/pgvector
retrieval was used. The job's prohibition on a live database concerns the client
project, not the assistant's own persistence.

The current run saved matching, created an estimate, saved proposal/review, saved
a user-style edit, reviewed again, explicitly approved the synthetic offer,
restored saved state and exported technical/financial DOCX and PDF. The calculated
effort was **2.42–4.31 hours including 15% contingency**. This is a generated fixture
estimate, not measured delivery time or evidence that other projects take that long.
Reports and exports remain under ignored `data/evaluation/delivery_cycle_v1/`.

## Historical development evidence

The [preserved previous record](docs/archive/development-notes/EVALUATION.md) covers
the 2026-12-10 suite, reviewer normal/contradictory probes, milestone regression
and an earlier full-cycle run. Earlier RAG notes describe six development jobs;
their preliminary agreement is not a current-policy accuracy score. The four
[manual prompts](docs/testing/MANUAL_CASES.md) were used in interactive review, not
held-out scoring. No fresh primary API quality comparison was performed in this audit.

## Limits and pending human verification

- Software passes and valid quotations do not establish semantic correctness,
  general retrieval quality, acceptance probability or practical freelancer skill.
- These are development fixtures, not an independently labeled real-world benchmark.
- Effort estimates need actual delivery records for calibration. Matching can still
  under-credit transferable experience; reviewer feedback can miss or overstate issues.
- The suite is not a security audit. Workspace SQL/application checks are not a
  claim of PostgreSQL RLS, tenant penetration testing or production hosting readiness.
- A fresh clone/install on another machine and an external user study were not
  performed. No remote CI run is claimed.
- The live cycle created all four files; file creation does not prove Word layout
  or PDF pagination. The earlier run's PDF pages were visually reviewed. Open the
  latest exported files in the intended viewers before sharing them with a client.
- Current dashboard acceptance has prior interactive reviews plus automated UI
  tests; no new full browser walkthrough is claimed by the documentation audit.

Before the discussion, rehearse [DEMO_AR.md](DEMO_AR.md) with approved data and a
saved fallback opportunity. Do not describe a saved result as fresh inference.
