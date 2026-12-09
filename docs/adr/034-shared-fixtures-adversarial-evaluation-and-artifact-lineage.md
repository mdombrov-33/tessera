# ADR 034: Shared fixtures, adversarial evaluation and artifact lineage

**Status:** Accepted (target architecture)

Context: state-changing and adversarial tests may produce real harm, while complex artifacts can lose information before reaching the model.

Alternatives: passive-only evaluation, platform-owned service simulators, separate security and document-processing engines.

Decision: shared execution fixtures and explicit side-effect modes, adversarial scenarios and independent enforcement/utility measurements, plus modality-aware evidence and preprocessing lineage on canonical artifacts.

Consequences: passive production by default, isolate active tests, never silently switch to live execution, independently verify state effects where possible, protect untrusted artifacts and distinguish missing evidence from failure. Support modality-capable evaluators and targeted diagnostics; initial native modalities prioritized, richer media deferred. No external service clone, autonomous exploitation engine, firewall or OCR/parser platform. Implementation contracts and isolation details remain open.
