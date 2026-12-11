# Documentation index

This index describes the implemented localhost submission. The original concept
is retained separately; it is not the specification of the delivered application.

## Suggested reading order

| Read | Purpose |
| --- | --- |
| [Project README](../README.md) | Scope, installation, launch and repository entry points |
| [Final project documentation](FINAL_DOCUMENTATION.md) | Product requirements, delivered behavior, team and boundaries |
| [Architecture](../ARCHITECTURE.md) | Connected graph, data contracts, persistence and failure paths |
| [Agent reference](AGENTS.md) | Each agent's inputs, outputs, prompts, checks and consumers |
| [Repository guide](FILE_GUIDE.md) | Where to find implementation, UI, configuration and tests |
| [UI and acceptance walkthrough](UI_GUIDE.md) | Current screens, user decisions and expected behavior |
| [Testing guide](TESTING.md) | Commands, test inventory, evaluation methods and evidence limits |
| [Evaluation record](../EVALUATION.md) | Dated results; distinguishes historical and current checks |
| [Plan versus delivery](PLAN_VS_DELIVERY.md) | What changed from the initial proposal and why |
| [Original planning archive](archive/README.md) | Preserved concept document and its status |

## Arabic operating guides

| Guide | Audience |
| --- | --- |
| [Start here](../START_HERE_AR.md) | User and local demonstration operator |
| [Discussion demo](../DEMO_AR.md) | Presenter |
| [Database](../DATABASE_AR.md) | Local setup and maintenance |
| [Accounts](../AUTH_AR.md) | Authentication, isolation and refresh recovery |
| [RAG and matching](../RAG_AR.md) | Retrieval, evidence scores and limitations |
| [Estimation](../ESTIMATION_AR.md) | Planning inputs and calculations |
| [Model connection](../CONNECT_MODEL_AR.md) | Owner configuration and automatic fallback |

## Documentation conventions

Implementation behavior comes from the linked source modules and schemas. Results
in the evaluation record apply to their stated date, inputs and execution mode.
An automated software pass is not an AI accuracy percentage. A saved development
example is not a held-out benchmark. Planned features are identified as future
work rather than described as available product functionality.

The small Streamlit UI and command entry points remain at repository root to keep
launch commands and imports stable. New reference material is grouped under
`docs/`; existing Arabic guide paths are retained for compatibility.
