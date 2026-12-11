# Agent contracts and implementation reference

The five agents are logical responsibilities in one Python application, not five
separately deployed services. [The master graph](../assistant_core/pipeline.py)
coordinates their accepted outputs and human input boundaries. Prompts are stored
with their implementation modules; there is no separately maintained prompt copy
that can silently diverge from runtime behavior.

## Workflow contracts

| Stage | Inputs | Main output | Next consumer |
| --- | --- | --- | --- |
| CV extraction and human approval | Reviewed text from a PDF/TXT CV | `CVExtraction`, then approved `Profile` and projects | Evidence indexing |
| Analysis Agent | Raw job description | `JobAnalysis`: requirements, deliverables, tasks, questions, suggested paths | Scope assessment, matching and estimation |
| Scope assessment, supporting analysis | Approved analysis and job source references | Automatic importance, explicit client gates and provisional complexity | Score calculation and planning context |
| Retrieval tool | Current profile revision and work requirements | Per-requirement allowed candidate chunks and metadata | Matching Agent |
| Matching Agent | Requirements and allowed evidence excerpts | Cited status per requirement, private gaps and code-calculated coverage | Private fit review and estimation |
| Estimation Agent | Analysis, matching and project-specific inputs | `EstimatePlan`, validated task dependencies and derived calculations | Client-scope selection and proposal context |
| Proposal Agent | Reviewed scope, task plan, selected approved facts and terms | Technical draft plus deterministic financial content | Reviewer and human editor |
| Reviewer Agent | Saved proposal and restricted reference context | `ReviewReport`: coverage, quoted issues and suggested edits | Human review |
| Human approval | Current saved version and an explicit boolean decision | Approved or draft state | Export tools |

Supporting extraction, scope, retrieval, arithmetic and export steps are not
presented as extra independent top-level agents.

## Analysis Agent

Implementation: [providers](../assistant_core/providers.py),
[analysis graph](../assistant_core/workflow.py),
[schemas](../assistant_core/schemas.py),
[source binding](../assistant_core/analysis_sources.py),
[scope rules](../assistant_core/scope.py) and
[normalization](../assistant_core/requirement_units.py).

`SYSTEM_PROMPT` handles arbitrary job domains. New output must distinguish explicit
requirements from inferred suggestions and separate work from exclusions. Generated
source references resolve to original job text; Pydantic and source checks reject
invalid structures or unavailable quotations. One correction is allowed after the
initial failed attempt.

Requirement roles are `work`, `handover`, `delivery_term` and `scope_constraint`.
Only work is experience-scored; positive handover/format/revision obligations remain
in planning. `scope_effect` distinguishes not-required work from explicit prohibitions.
Conservative normalization handles known English wording, not unrestricted semantic
parsing of every language or project type.

### Suggested delivery structure

`JobAnalysis.suggested_files` is generated for the supplied job; it is not a fixed
FastAPI project template. Writing/design jobs may have different paths or no tree.
[The UI renderer](../ui.py) sorts folders/files, escapes labels, rejects unsafe
relative paths and adds conventional descriptions for recognized filenames. Those
role hints are deterministic presentation text. The tree neither creates files on
disk nor adds client requirements.

## Scope importance and Matching Agent

Implementation: [priorities](../assistant_core/priorities.py),
[retrieval](../assistant_core/rag.py), [embeddings](../assistant_core/embeddings.py),
[matching](../assistant_core/matching.py), [citations](../assistant_core/citations.py)
and [related knowledge](../assistant_core/related_knowledge.py).

Scope importance uses standard/important/essential weights of 1/2/3 independently
of the freelancer's profile. Client-stated mandatory gates are separate from
inferred importance. If valid importance is unavailable, scoring can use equal
weights; complexity is not fabricated. Users do not edit weight selectors in the
current UI.

The matching output has exactly one result for each experience-scored requirement:

| Status | Meaning | Direct credit | Related credit |
| --- | --- | --- | --- |
| `supported` | Requested capabilities directly evidenced | 1 | 1 |
| `partial` | Some requested capabilities directly evidenced; others remain unverified | 0.5 | 0.5 |
| `transferable` | Specific related work/knowledge evidenced, requested work unverified | 0 | 0.5 |
| `missing` | No qualifying evidence found in retrieved excerpts | 0 | 0 |

Coverage is `100 × sum(weight × credit) / sum(weight)`. Code calculates the
scores; the model does not invent skill percentages. No applicable work requirements
is handled explicitly rather than treated as a perfect fit. A score is evidence
coverage, not acceptance probability or a practical competence test.

Allowed excerpt identifiers resolve to `chunk_id` and original quotations. Initial
assessment, grounding review and targeted transferable review have bounded repair;
these are steps inside matching, not independent guarantees. Source/allow-list
checks prove traceability, not that the model's interpretation is correct.

## Estimation Agent

Implementation: [estimation](../assistant_core/estimation.py),
[estimate UI](../estimate_ui.py) and [run persistence](../assistant_core/runs.py).

`EstimatePlan` contains task titles/scopes, requirement indices, min/max hours,
the reason for each bound, assumptions, deliverables, dependencies, risks, questions,
exclusions and suggested tools. Generation uses dependency titles; code validates
and maps them to saved zero-based indices. Unknown/self/invalid dependencies and
missing required scope are rejected. One correction is allowed; prior accepted
analysis and matching survive a failed estimate.

`EstimateInputs` contains weekly hours, contingency and optional project-specific
USD/hour. Code sums base effort, applies contingency once, derives weeks from
availability and prices from the selected rate. Missing evidence does not add
learning hours. There is no manual-versus-AI acceleration coefficient, universal
target project duration or hourly rate stored in the freelancer profile.

## Proposal Agent and financial tools

Implementation: [copy generation](../assistant_core/proposal.py),
[contracts](../assistant_core/proposal_contracts.py),
[pricing](../assistant_core/proposal_pricing.py),
[storage](../assistant_core/proposal_store.py) and
[export](../assistant_core/proposal_export.py).

`ProposalContext` is an allow-listed client context. Private fit percentages, skill
gaps and learning notes are excluded. Selected experience is inserted from approved
facts; generated copy must not invent credentials or achievements. Specifications
are composed from reviewed requirements. Document headings adapt to technical or
nontechnical deliverables.

The UI currently uses milestone pricing. A priced estimate can suggest an editable
quote and task-linked milestones. Financial totals are validated by code; milestone
amounts must equal the quote. Payment timing is not assumed. Without a positive
quote, technical drafting remains possible but financial export is unavailable.

## Reviewer Agent

Implementation: [reviewer](../assistant_core/reviewer.py),
[proposal UI](../proposal_ui.py) and [persistence](../assistant_core/proposal_store.py).

`ReviewDraft`/`ReviewReport` contain a summary, unique coverage for approved
requirements and issues with category, severity, target, quote, explanation and
suggested edit. The reviewer sees bounded client copy, scope, selected experience
facts and terms, not the full CV or private matching notes. It checks coverage,
scope consistency, historical claims and commercial contradictions.

Quoted issues must reference actual proposal text. Code adds source revision
references and a content fingerprint. Editing content/price/terms invalidates the
old review; approval-only changes do not. The reviewer does not rewrite the offer,
decide freelancer eligibility or approve export. Failure preserves the draft and
permits retry or explicit human review. This advisory review can still miss issues
or raise unnecessary warnings.

## Policy versions at the submission audit

| Policy | Version |
| --- | --- |
| Requirement units | `requirement-units-2026-12-10.3` |
| Scope importance | `priorities-2026-12-10.4` |
| Matching rubric | `matching-2026-12-10.4` |
| Evidence scoring | `weighted-evidence-2026-12-06.1` |
| Related knowledge | `related-knowledge-2026-12-07.1` |
| Estimation | `estimation-2026-12-10.2` |
| Proposal copy | `proposal-2026-12-10.4` |
| Reviewer | `reviewer-2026-12-10.2` |

Saved results retain their historical versions; opening them does not silently
reinterpret the source or change the score. Reanalysis/regeneration is needed to
apply new policies. Source constants remain the authoritative version definitions.
