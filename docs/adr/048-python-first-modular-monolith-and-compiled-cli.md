# ADR 048: Python-first modular monolith and compiled CLI

**Status:** Accepted (target architecture)

Context: evaluation science favors Python, infrastructure and distribution favor simple process boundaries, and a polished standalone CLI is required.

Alternatives: Go core plus Python workers, TS-first, microservices, mandatory identity service.

Decision: Python/FastAPI domain modular monolith, distinct API/worker/scheduler processes, integrated native auth with PostgreSQL sessions; React/TS UI and compiled Go CLI.

Consequences: shared domain rules, reduced service overhead, explicit contracts across runner/SDK/CLI boundaries, no duplicated evaluation engine. No arbitrary code in trusted core. Exact module interfaces and auth details deferred.
