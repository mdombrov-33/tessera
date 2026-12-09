# ADR 005: Open ingestion and external application execution

**Status:** Accepted (target architecture)

Context: applications use heterogeneous languages, tracing formats, deployment environments and execution contracts.

Alternatives include proprietary SDK-only integration, a strict schema, and mandatory hosted execution.

Decision: open-standard and native integration paths normalize into one model using reusable mappings; support both passive and active evaluation modes, with explicit environment boundaries.

Consequence: maintain adapters and mapping validation, preserve provenance, correlate execution with traces and enforce safe active execution policies. No requirement to migrate application runtimes.
