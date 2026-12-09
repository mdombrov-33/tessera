# Evaluation methodology

Tessera makes the Analyze–Measure–Improve approach practical. The conceptual reference is Shreya Shankar and Hamel Husain, *Evals for AI Engineers*, chapters 1–12. This repository uses original specifications and examples; it does not redistribute the book. The design adds product-specific lineage, policies, execution and interface contracts beyond that methodology.

![Evaluation lifecycle](../diagrams/evaluation-lifecycle.svg)

| Area | Principles | Specification |
|---|---|---|
| Analyze | Inspect representative and discovery examples; open-code observed failures, group into independently measurable modes, refine criteria before scoring. | [Error analysis](../product/error-analysis.md) |
| Human authority | Independent judgment, calibrated rubric, adjudication with provenance, drift checks. | [Human review](../product/human-review.md) |
| Measure | Deterministic checks first; validate narrow semantic judges; protect holdouts; report uncertainty, denominator and eligibility. | [Validation](measurement-validity.md), [Evaluators](../product/evaluators.md) |
| Improve | Controlled interventions and comparative evidence, risk-based confirmation and production monitoring. | [Experiments](../product/experiments.md), [Improvement](../product/improvement.md) |
| Specialized evidence | Session goals, stage-aware retrieval, tool and state behavior; do not collapse into one universal score. | [Conversation](../product/conversations.md), [RAG](../product/retrieval.md), [Agents](../product/agents.md) |

## Measurement invariants

Separate system execution success, evidence completeness, evaluator execution status and quality verdict. Missing/unassessed/inapplicable/undetermined cases cannot silently become a pass or fail. Use criterion-specific denominators, disclose coverage, class distributions, sampling bias, version identity and uncertainty. AI-assisted labels are not independent human validation evidence. Do not equate curated regression data with a representative production sample. Corrected prevalence requires validated TPR/TNR and transfer assumptions. A metric cannot establish a causal explanation by itself.

The referenced sample sizes and agreement thresholds are useful heuristics, not universal release gates. Statistical contracts require known-answer cases, independent reference calculations, assumptions and documented behavior when estimates are undefined. See [measurement validity](measurement-validity.md).

## Starting heuristics (not automatic thresholds)

These are useful starting points from the methodology, to be adjusted for the application and actual evidence. Begin exploratory review with roughly 100 traces and look for diminishing discovery of new failure modes; use a small set of problematic traces to seed open coding. Collaborative calibration may start with 20–50 independently reviewed examples, a per-criterion kappa around 0.6 as a discussion signal rather than a universal requirement, and 10–15 blind anchors for drift checks. Judge development may use about 10–20% train and 40–45% each dev/test, with enough examples of both classes (often 30–50 of each per evaluation split when feasible). A curated regression suite might start around 100–200 cases, but is not a representative population sample. Real retrieval queries should validate synthetic coverage; investigate overly easy synthetic tests with human cases. Production judge sampling might start at a small rate such as 1–5%, subject to traffic, risk, cost and uncertainty. Daily review and periodic human-backed recalibration are useful operational practices, not hard-coded schedules.

See the reference chapters 3–5 and 7–9; these approximate values do not replace sampling design, confidence intervals, coverage or criterion-specific review.
