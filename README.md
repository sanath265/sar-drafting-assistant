# Explainable SAR Drafting Assistant

BITS Pilani WILP final-semester project to build a local assistant for drafting evidence-grounded, human-reviewed narratives from synthetic case records.

The development dataset is ready to use. The local prototype is implemented: case-scoped retrieval (Chroma), deterministic timeline and totals, gap and conflict detection, four drafting systems (B0, B1, B2, P), claim validation with repair, a reviewer UI with versioning and export, and an evaluation runner. It runs offline with a mock LLM until an API key is added. See [Local setup](docs/LOCAL_SETUP.md) and [Implementation map](docs/IMPLEMENTATION.md).

- [Synthetic development dataset and local rebuild instructions](data/synthetic/v0.1/README.md)
- [Full project plan](docs/PROJECT_PLAN.md)
- [Decisions and assumptions](docs/DECISIONS.md)
- [Git workflow](docs/GIT_WORKFLOW.md)

Core scope: source-traceable claims, deterministic transaction timeline and totals, missing-information detection, structured RAG generation, reviewer editing, and controlled evaluation against baselines.

All outputs remain drafts. The project does not file reports or determine that a crime occurred. Use synthetic data only.
