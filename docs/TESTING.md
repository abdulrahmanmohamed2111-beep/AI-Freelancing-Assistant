# Testing and evaluation guide

The audit on **2026-12-11** separated deterministic software tests, real database
integration, local-model smoke checks and human review. Passing one layer does not
prove the others. Results are in [EVALUATION.md](../EVALUATION.md); the
[machine-readable record](testing/submission-checks-2026-12-11.json) lists all test
method identifiers, counts, the audited code revision and execution boundaries.

## 1. Unit and Streamlit UI regression suite

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run from repository root. The audit used Python 3.14.6, an isolated
`FREELANCE_DATA_DIR`, controlled fixtures and mocked network/persistence where
appropriate. It ran **231 tests in 26 modules**, with no failures/errors. A module's
count below is the number of test methods, not parameter subcases or a coverage
percentage. Streamlit AppTest exercises widget interactions and state, not a
full-browser rendering/accessibility audit.

| Test module | Methods |
| --- | ---: |
| [test_analysis_deliverables](../tests/test_analysis_deliverables.py) | 4 |
| [test_analysis_scope](../tests/test_analysis_scope.py) | 5 |
| [test_app](../tests/test_app.py) | 5 |
| [test_auth](../tests/test_auth.py) | 11 |
| [test_cross_domain_contracts](../tests/test_cross_domain_contracts.py) | 12 |
| [test_cv](../tests/test_cv.py) | 10 |
| [test_estimate_ui](../tests/test_estimate_ui.py) | 3 |
| [test_estimation](../tests/test_estimation.py) | 25 |
| [test_evidence](../tests/test_evidence.py) | 4 |
| [test_matching_grounding](../tests/test_matching_grounding.py) | 11 |
| [test_matching_policy](../tests/test_matching_policy.py) | 11 |
| [test_matching_ui](../tests/test_matching_ui.py) | 6 |
| [test_opportunity_navigation](../tests/test_opportunity_navigation.py) | 9 |
| [test_priorities](../tests/test_priorities.py) | 12 |
| [test_profile](../tests/test_profile.py) | 4 |
| [test_proposal_agent](../tests/test_proposal_agent.py) | 16 |
| [test_proposal_contracts](../tests/test_proposal_contracts.py) | 9 |
| [test_proposal_pricing](../tests/test_proposal_pricing.py) | 5 |
| [test_proposal_ui](../tests/test_proposal_ui.py) | 9 |
| [test_rag](../tests/test_rag.py) | 6 |
| [test_related_knowledge](../tests/test_related_knowledge.py) | 4 |
| [test_reviewer](../tests/test_reviewer.py) | 8 |
| [test_scope_roles](../tests/test_scope_roles.py) | 11 |
| [test_service_routing](../tests/test_service_routing.py) | 8 |
| [test_session_resume](../tests/test_session_resume.py) | 7 |
| [test_workflow](../tests/test_workflow.py) | 16 |
| **Total** | **231** |

### Representative regression cases

| Area | Scenario | Expected check |
| --- | --- | --- |
| Job sources | Unknown source reference, omitted category or excluded deployment | Reject/repair invalid references; exclusions do not become experience requirements |
| Cross-domain scope | Writing outputs, negative quality criteria and delivery conditions | Preserve actual work and keep delivery obligations separate from experience scoring |
| Matching | Cross-requirement citation or unsupported positive claim | Reject unavailable evidence and preserve source negation |
| Scoring | Grouped/split known requirements and related SQL knowledge | Stable normalized units and deterministic declared coverage credits |
| Estimation | Reversed ranges, missing scope, bad dependencies or tampered totals | Reject invalid plan/calculation; preserve upstream accepted results |
| Proposal | Private assessment, unsupported biography or mismatched milestone totals | Exclude private fields and reject inconsistent pricing/export state |
| Reviewer | Omitted/duplicate coverage or invented quote | Require complete unique coverage and actual reviewed-text references |
| Review freshness | Edit proposal text/terms after review | Old fingerprint becomes invalid; approval-only change can retain freshness |
| Graph | Reopen a completed stage; reviewer unavailable; missing prerequisites | Reuse snapshots, preserve drafts and require explicit human approval |
| Accounts/session | Foreign workspace, revoked/expired token or browser reload | Deny cross-owner access and restore only valid saved session context |
| UI/file tree | Profile edit mode, navigation and unsafe/inappropriate file paths | Correct visible flow, escaped labels and no filesystem creation |

Read the linked test code and exact method inventory for assertions; this summary
does not assert exhaustive branch or semantic coverage.

## 2. PostgreSQL integration

Requirements: configured PostgreSQL/pgvector and applied migrations. These checks
use synthetic fixtures and rolled-back transactions, not a disposable replacement
for the user's data. Run sequentially from repository root:

```powershell
.\.venv\Scripts\python.exe check_database.py
.\.venv\Scripts\python.exe check_accounts.py
.\.venv\Scripts\python.exe check_estimation.py
.\.venv\Scripts\python.exe check_reviewer.py
.\.venv\Scripts\python.exe check_rag.py
```

| Command | What it actually checks | LLM/embedding use |
| --- | --- | --- |
| check_database.py | Vector distance, profile/project round-trip, revisions and stale writer | No model |
| check_accounts.py | 29 checks: identity/session handling, ownership, retrieval isolation and unchanged real records after rollback | Fixed test vectors, no LLM |
| check_estimation.py | Same-run revisions, source scope, deterministic totals and concurrent/stale/foreign saves | No model |
| check_reviewer.py | Review save/load, fingerprint freshness, tampered quotations and ownership | No model |
| check_rag.py | Idempotent actual indexing, model/dimension/workspace filters, persisted links and stale-index rejection | Real FastEmbed, no LLM |

The first actual embedding run may download its model. These tests do not measure
retrieval relevance on a large corpus or certify production security.

## 3. Local-model delivery-cycle smoke check

```powershell
.\.venv\Scripts\python.exe check_delivery_cycle.py
```

Needs PostgreSQL, a cached embedding model, Ollama `qwen3.5:4b-q4_K_M` and working
Word/PDF export dependencies. It uses local inference only. It takes several
minutes and writes ignored reports/exports to `data/evaluation/delivery_cycle_v1/`.
Synthetic database writes are rolled back.

The sequence probes an included revision and a deliberately added surcharge, then
runs a synthetic sales-CSV job through analysis, actual retrieval/matching,
estimation, proposal, reviewer, a saved edit, a second review, explicit approval,
saved-state restoration and four exports. It tests executable integration, not
semantic perfection. A structurally accepted review can contain unnecessary advice.

## 4. Manual cross-domain review

The [manual case set](testing/MANUAL_CASES.md) preserves four prompts used during
interactive development and gives review criteria. It is not an independent
held-out benchmark and supplies no target fit percentages or guaranteed hours.
Use profiles with different documented capabilities. Do not fabricate CV facts
to force a desired score. New cases should include independently labeled relevant
evidence, no-overlap cases and tool/domain/scale differences.

## 5. Older development evaluation entry points

`evaluate_live.py` performs two analysis smoke cases and uses legacy `LLM_*`
configuration. `evaluate_rag.py` runs six synthetic fixtures using its explicit
legacy provider settings and may consume primary API quota. They do not inherit
the UI's automatic provider route merely because they call the same generation
function. Do not mistake them for the full submission suite or a fresh API/local
quality comparison. Gold labels in `fixtures/synthetic/evaluation.json` must stay
out of retrieval and model prompts.

## 6. Documentation and handover checks

```powershell
.\.venv\Scripts\python.exe scripts/check_submission_docs.py
```

Checks current documentation links, runtime policy-version references, the stored
test-method inventory and the presence of required handover documents. It excludes
historical notes from current-version requirements. It does not validate the truth
of every paragraph, external websites or visual design.

Use [the UI checklist](UI_GUIDE.md) and [demo guide](../DEMO_AR.md) for final human
acceptance. Open final Word/PDF exports in their intended viewers. Keep the source
code revision, model, fixtures and execution conditions with any new result.
