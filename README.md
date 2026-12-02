# Explainable SAR Drafting Assistant

BITS Pilani WILP final-semester project to build a local assistant for drafting evidence-grounded, human-reviewed narratives from synthetic case records.

The development dataset is ready to use. A local retrieval pilot (Chroma vector index, case-scoped retrieval, cited LLM answers and a small web UI) runs on the workstation: see [Local setup](docs/LOCAL_SETUP.md).

- [Synthetic development dataset and local rebuild instructions](data/synthetic/v0.1/README.md)
- [Full project plan](docs/PROJECT_PLAN.md)
- [Decisions and assumptions](docs/DECISIONS.md)
- [Git workflow](docs/GIT_WORKFLOW.md)

Core scope: source-traceable claims, deterministic transaction timeline and totals, missing-information detection, structured RAG generation, reviewer editing, and controlled evaluation against baselines.

All outputs remain drafts. The project does not file reports or determine that a crime occurred. Use synthetic data only.
