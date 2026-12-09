# ADR 035: Asynchronous monitoring with separate sampling and evidence-aware inference

**Status:** Accepted (target architecture)

Context: production requests must not depend on expensive evaluations, and selective sampling, incomplete telemetry and imperfect judges can distort aggregate quality.

Alternatives: synchronous gateway, separate streaming executor, naive pooled pass rates, mandatory validated-only display.

Decision: versioned asynchronous policies on the shared durable engine, independent measurement/discovery selection, provenance-aware weighted and corrected estimates with explicit uncertainty and eligibility.

Consequences: record sampling frames, probabilities and coverage, support late windows and backfills, preserve exploratory measurements without overstating them, and avoid silent mixing of incompatible revisions. Monitor execution health as well as application quality. No mandatory stream-processing cluster or general statistical platform; exact algorithms and infrastructure deferred.
