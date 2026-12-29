# ADR 051: Compose-first distribution and practical engineering quality

**Status:** Accepted for Compose deployments. [ADR 058](058-standalone-personal-runtime.md) supersedes the personal default.

Context: local and shared deployments need reliable, portable installation without mandatory infrastructure sprawl.

Alternatives: fixed Compose only, first-class Kubernetes from launch, mandatory external observability stack.

Decision: versioned multiarch primary image and Compose profiles, optional external DB/artifacts/proxy, independent workers; Just, CI, real database and domain correctness tests, OpenTelemetry/metrics with optional external monitoring.

Consequences: support direct Compose and CLI, controlled migrations/backups, release/security checks, no Kubernetes/Helm/Terraform initially, no mandatory telemetry or observability servers. See [release policy](../deployment/releases.md) and [roadmap](../development/roadmap.md) for distribution and release sequencing.
