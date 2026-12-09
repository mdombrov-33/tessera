# ADR 024: Evidence-linked comparisons, curated regression suites and portable gates

**Status:** Accepted (target architecture)

Context: aggregate improvements can conceal critical regressions, and CI integration should be portable.

Alternatives: aggregate-only reports, separate generic testing framework, provider-specific pipeline control.

Decision: multi-level comparisons with shared evidence drill-down, composable regression suites and case-level expectations, portable CLI/API and versioned gate policies with incremental adapters.

Consequences: preserve case transitions and compatibility warnings, retain original failed evidence separately from expected behavior, protect critical assertions and measurement coverage, distinguish failure from inconclusive/error, and keep deployment and repository enforcement external. Reuse existing resource and execution infrastructure.
