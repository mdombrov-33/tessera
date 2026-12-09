# ADR 037: Outcome and enforcement observation without runtime ownership

**Status:** Accepted (target architecture)

Context: quality criteria may miss real user outcomes, and successful guardrail activation does not establish correct enforcement or task success.

Alternatives: feedback-as-ground-truth, full product analytics, mandatory synchronous enforcement SDK.

Decision: unified typed feedback/outcome signals and guardrail observations on canonical telemetry, independent reference-based enforcement assessments, intervention/recovery evaluation through shared workflows.

Consequences: retain delayed events, source authority and distinct evidence layers; observe both blocked and permitted actions; expose coverage and selection bias; avoid assuming causal effects or treating missing feedback as satisfaction. Application owns enforcement and business systems. No product analytics platform or runtime firewall.
