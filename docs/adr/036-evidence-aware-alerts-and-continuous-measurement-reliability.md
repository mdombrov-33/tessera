# ADR 036: Evidence-aware alerts and continuous measurement reliability

**Status:** Accepted (target architecture)

Context: production changes may reflect release effects, traffic composition or evaluator drift, while noisy metrics and large numbers of comparisons can produce false alerts.

Alternatives: point-threshold-only alarms, automatic causal/anomaly attribution, autonomous evaluator replacement.

Decision: explicit alert conditions and lightweight lifecycle, versioned reference populations and distribution comparisons, stable anchors plus fresh human validation, shadow measurement and explicit judge promotion.

Consequences: preserve provenance, sample/uncertainty requirements, critical-event exceptions and measurement revision boundaries; flag or restrict degraded evaluation instruments; distinguish operational outages, distribution change and quality deterioration. Semantic analysis and advanced anomaly detection optional. No incident management replacement or self-modifying judge engine.
