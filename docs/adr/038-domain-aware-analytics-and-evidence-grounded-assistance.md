# ADR 038: Domain-aware analytics and evidence-grounded assistance

**Status:** Accepted (target architecture)

Context: exploratory analytics must scale beyond trace-by-trace reading without converting correlations, semantic matches, clusters or LLM-generated explanations into ground truth.

Alternatives: fixed dashboards only, embedded general-purpose BI/notebooks, autonomous root-cause agent.

Decision: reusable domain query/visualization layer, optional semantic search and clustering, human verification, and permission-aware assistant using shared analytical tools.

Consequences: preserve query/cohort/representation provenance and sampling limitations; numerical claims use deterministic analytical operations, hypotheses require verification, mutations retain existing authority controls, and derived indexes respect retention/deletion. AI assistance optional. No unrestricted SQL/terminal or custom vector database; implementation details and release priorities follow the architecture and roadmap.
