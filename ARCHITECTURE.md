# Architecture and agent contracts

## Connected workflow

```mermaid
flowchart TD
    CV[CV upload and reviewed profile] --> Index[FastEmbed index / pgvector]
    Job[User-pasted job description] --> Analysis[Analysis Agent and source validation]
    Analysis --> Scope[Complexity and automatic importance]
    Scope --> Retrieval[Account-scoped evidence retrieval]
    Index --> Retrieval
    Retrieval --> Match[Matching Agent and citation review]
    Match --> Estimate[Estimation Agent]
    Analysis --> Estimate
    Estimate --> Tools[Deterministic effort / duration / pricing]
    Tools --> Client[Human reviews client scope and terms]
    Client --> Proposal[Proposal Agent]
    Proposal --> Reviewer[Reviewer Agent]
    Reviewer --> Human[Human edits and approves]
    Human -->|save edits and request new review| Reviewer
    Human -->|approve current saved version| Export[Technical and financial Word / PDF]
```

`assistant_core/pipeline.py` is the master LangGraph. Actions resume from accepted
stage outputs: `analyze`, `match`, `estimate`, `propose`, `review`, `approve`.
It reuses upstream snapshots instead of invoking every model again. UI input
boundaries are deliberate: the user supplies availability/pricing, reviews client
scope, and makes the final approval. A zero matching score does not block proposing.
Retrieval/matching use owner-scoped adapters; database saves independently validate
ownership, source revisions and concurrent edits. The graph is not an authentication
boundary and must not be exposed directly as an unprotected API.

## Stage data

| Stage | Main output | Consumer |
| --- | --- | --- |
| CV review | Approved fields, project/source quotes, profile revision | Evidence indexing |
| Analysis | Title, summary, requirements with source evidence and roles, deliverables, scope decisions | Retrieval, matching, estimation |
| Retrieval | Per-requirement allowed candidate excerpts with chunk IDs | Matching and citation validation |
| Matching | Evidence statuses, source citations, gaps, declared weighted coverage | Private review and delivery planning |
| Estimation | Versioned delivery task plan, dependencies, hour ranges, inputs and recalculated amounts | Human client-scope selection |
| Proposal context | Allowlisted client tasks, requirements, exact hours/pricing, selected source facts, stage references | Proposal and reviewer |
| Proposal | Technical text, deterministic financial content, details, approval status | Reviewer, human editing, exporters |
| Reviewer | Per-requirement document coverage, quoted issues/suggested edits, source references and content fingerprint | Human review only |

Pydantic contracts constrain structure. Source-span checks restore original text
for accepted quotations. Neither schema validation nor matching quotations prove
semantic correctness. Model-generated importance and complexity remain provisional.

## Reviewer behavior

The reviewer checks client scope, historical claims against selected facts,
contradictory commitments, schedule and commercial terms. It sees no full CV,
private matching score/gaps or private estimation notes. Standard name/date header
lines and signature-only name lines are omitted from its request; free text can
still contain personal information deliberately entered by the user.

An initial response and at most one correction are allowed. Every supplied
requirement index must appear exactly once. Covered/unclear items and issues must
cite real proposal text; absent coverage uses an empty quote. Code adds revision
references and a SHA-256 fingerprint. This checks traceability, not model judgment.
There is no automatic rewrite loop, automatic approval or reviewer ability score.

Reports are saved under `stage_results.stage='review'`. Changing text, price,
terms or source context makes the previous report out of date; toggling approval
without changing content does not. A review-save failure preserves the proposal.
An unavailable reviewer permits manual review and explicit human approval.

## Persistence and accounts

PostgreSQL stores accounts, workspaces, approved profiles/projects, evidence
chunks/vectors, jobs, workflow runs, versioned stage results, proposals and sessions.
`workspace_id` scopes each record. Application ownership checks supplement SQL
filters. Profile/job changes invalidate dependent results; estimate revisions
invalidate older proposals. Concurrent proposal writes use expected revisions.

Refresh recovery uses an allowlisted account-session checkpoint and reloads saved
stage versions. It is application persistence, not LangGraph durable execution
checkpointing. Unsaved forms are not restored. Raw uploaded CV files are not stored.

## Models and failure paths

The owner configures the primary compatible API and local Ollama fallback. One
failed service route can fall back automatically; a cooldown avoids repeatedly
calling an unavailable primary. If both fail, the UI shows a generic retry message.
Validation failures have bounded correction loops; they never accept arbitrary
unvalidated model text. Previously accepted stages remain available after failure.

Financial totals, milestone sums, contingency and availability arithmetic are
deterministic code. Generated technical text can still contradict them; the
Reviewer Agent and human review address those semantic concerns. Exports require
the latest approved proposal and current source revisions.

## Current boundaries

Localhost submission only. No external job submission, Telegram, platform API,
tracking dashboard or extra pricing workflows are required for the demo. No
production-security certification, measured acceptance probability, general model
accuracy percentage or empirical effort calibration is claimed.
