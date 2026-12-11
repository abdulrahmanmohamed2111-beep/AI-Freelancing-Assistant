# Repository and file guide

Start with the [README](../README.md), then the
[documentation index](README.md). This repository is a modular Streamlit application.
It does not contain an unimplemented FastAPI server or React frontend disguised as
delivered components.

## Layout

```text
ai-freelancing-assistant/
  app.py                    Streamlit entry point and opportunity stages
  *_ui.py, *_page.py         UI rendering, forms and navigation
  ui.py                     Shared styles and suggested-file tree renderer
  assistant_core/           Domain logic, agents, contracts and storage adapters
  migrations/               Numbered PostgreSQL schema migrations
  tests/                    Unit and Streamlit AppTest regression tests
  fixtures/synthetic/       Invented examples and evaluation references
  docs/                     Final references, test records and planning archive
  .streamlit/               Theme and example owner-only configuration
  compose.yaml              Local PostgreSQL/pgvector service
  requirements.txt          Pinned Python dependencies
  run.ps1                   Local application launcher
  setup_*.py                Owner setup commands
  check_*.py                Explicit integration/live smoke entry points
  evaluate_*.py             Narrow development evaluation commands
  README.md                 Installation and product entry point
  ARCHITECTURE.md            Graph, contracts and persistence design
  EVALUATION.md              Dated validation results and their limitations
  *_AR.md                   Arabic operating/reference guides
```

UI and command entry points intentionally stay at root so existing launch commands,
imports and operator instructions remain valid. Logical separation is in the core,
test, fixture and documentation directories. Renaming or moving all files into new
packages immediately before delivery would create import/setup risk without changing
the product behavior.

## Implementation lookup

| Area | Files |
| --- | --- |
| Navigation and analysis | [app.py](../app.py), [ui.py](../ui.py) |
| Profile display/editor | [profile_page.py](../profile_page.py), [cv_page.py](../cv_page.py) |
| Account/session UI | [auth_ui.py](../auth_ui.py), [resume_ui.py](../resume_ui.py), [browser_session.py](../browser_session.py) |
| Matching, estimation, proposals | [rag_ui.py](../rag_ui.py), [estimate_ui.py](../estimate_ui.py), [proposal_ui.py](../proposal_ui.py) |
| Master pipeline | [pipeline.py](../assistant_core/pipeline.py) |
| Analysis and scope | [workflow.py](../assistant_core/workflow.py), [schemas.py](../assistant_core/schemas.py), [analysis_sources.py](../assistant_core/analysis_sources.py), [scope.py](../assistant_core/scope.py), [requirement_units.py](../assistant_core/requirement_units.py), [priorities.py](../assistant_core/priorities.py) |
| Profile and evidence | [profile.py](../assistant_core/profile.py), [cv.py](../assistant_core/cv.py), [evidence.py](../assistant_core/evidence.py) |
| RAG and matching | [rag.py](../assistant_core/rag.py), [embeddings.py](../assistant_core/embeddings.py), [matching.py](../assistant_core/matching.py), [citations.py](../assistant_core/citations.py), [related_knowledge.py](../assistant_core/related_knowledge.py) |
| Delivery planning | [estimation.py](../assistant_core/estimation.py) |
| Proposals and review | [proposal.py](../assistant_core/proposal.py), [proposal_contracts.py](../assistant_core/proposal_contracts.py), [proposal_pricing.py](../assistant_core/proposal_pricing.py), [proposal_store.py](../assistant_core/proposal_store.py), [reviewer.py](../assistant_core/reviewer.py), [proposal_export.py](../assistant_core/proposal_export.py) |
| Data and identity | [database.py](../assistant_core/database.py), [access.py](../assistant_core/access.py), [auth.py](../assistant_core/auth.py), [runs.py](../assistant_core/runs.py), [resume.py](../assistant_core/resume.py) |
| Provider routing | [providers.py](../assistant_core/providers.py), [configuration example](../.streamlit/secrets.toml.example) |

`assistant_core/sample.py` and `fixtures/synthetic/` support development tests.
Their presence does not enable a sample mode in the product UI. Legacy SQLite
read/migration support is not the authenticated application's production datastore.
`application_events` is a reserved schema table, not a delivered tracking dashboard.

## Configuration and private runtime files

Tracked: theme, example secrets, migrations, synthetic fixtures, requirements and
source. Ignored: real `.streamlit/secrets.toml`, `.env`, `data/`, uploads, caches,
SQLite files, virtual environments and raw logs. Do not add real CVs or raw user
evaluation outputs to the repository to make the documentation look more complete.

## Updating this repository

When an agent contract or prompt changes, update [AGENTS.md](AGENTS.md), the relevant
regression tests and affected guides. When behavior or tests change, update
[EVALUATION.md](../EVALUATION.md) with the new run's date and scope. Keep the initial
plan archived and record scope decisions in [PLAN_VS_DELIVERY.md](PLAN_VS_DELIVERY.md).
