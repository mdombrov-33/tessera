# ADR 019: Purpose-specific dataset diagnostics and open exchange

**Status:** Accepted (target architecture)

Context: large datasets can be inadequate for their purpose; users need portable evaluation assets without maintaining every external integration.

Alternatives: universal dataset quality score, minimal import/export or an extensive connector/ETL platform.

Decision: actionable purpose-specific diagnostics and configurable coverage, documented scoped lossless native exchange, standard formats and extensible adapters.

Consequences: integrate existing generation/review/sampling flows, disclose conversion losses and import trust limitations, preserve lineage/protection and privacy, and prioritize integrations incrementally. Exact package and adapter contracts remain open.
