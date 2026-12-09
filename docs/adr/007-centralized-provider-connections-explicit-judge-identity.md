# ADR 007: Centralized provider connections, explicit judge identity

**Status:** Accepted (target architecture)

Context: AI-assisted evaluation tasks have different model, privacy and cost requirements; silently changing judge models undermines validation.

Decision: reusable provider connections with defaults and granular overrides; record model identity and relevant configuration, disallow silent production judge substitution and require relevant revalidation.

Consequence: provider capability detection, secret management and reproducibility metadata become architectural concerns.
