# ADR 025: Continuous regression checks and explicit baseline governance

**Status:** Accepted (target architecture)

Context: external dependencies can change without commits, and automatic baseline updates can conceal degradation or prematurely endorse noisy results.

Alternatives: external-only scheduling, previous-run-only comparison, automated candidate promotion.

Decision: thin scheduled/event-triggered evaluation layer, approved baseline by default, explicit evidence-backed conclusions and authorized promotion.

Consequences: retain historical configurations and decisions, distinguish sentinel tests from passive monitoring, deduplicate triggers and alerts, require actual dependency events or periodic checks, avoid causal claims without evidence and keep application deployment external. Recommendations honor explicit constraints and cannot replace human approval.
