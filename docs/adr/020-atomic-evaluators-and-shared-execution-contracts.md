# ADR 020: Atomic evaluators and shared execution contracts

**Status:** Accepted (target architecture)

Context: heterogeneous checks and unreliable external dependencies must interoperate without building an arbitrary orchestrator or executing untrusted code in the core server.

Alternatives: built-in-only evaluation, code-only framework, arbitrary evaluation DAGs or server-managed code uploads.

Decision: atomic versioned evaluators, limited suite composition, common typed task/result contract, durable shared execution engine and dedicated user-managed custom execution boundaries.

Consequences: separate retries from repeated trials, enforce scoped runner access and leases, retain partial results and provenance, distinguish application verdict from execution failure, track coverage and costs, and explicitly handle incomplete gates. Exact protocol, isolation and scheduling contracts remain open.
