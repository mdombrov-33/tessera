# ADR 022: Explicit statistical validity and purpose-specific evaluator trust

**Status:** Accepted (target architecture)

Context: imperfect judges, missing measurements, drift and varying operational stakes can make raw pass rates or universal trust scores misleading.

Alternatives: observed-only reports, unconditional corrections or blanket certification.

Decision: shared statistical layer with raw and conditional corrected estimates/uncertainty, and versioned evidence-based eligibility policies per usage.

Consequences: verify discrimination, population applicability and sampling assumptions, preserve denominators and coverage, distinguish stability from correctness, qualify segment coverage, revalidate material changes and audit overrides without conferring validation status. Exact statistical methods and thresholds require tested implementation and explicit assumptions.
