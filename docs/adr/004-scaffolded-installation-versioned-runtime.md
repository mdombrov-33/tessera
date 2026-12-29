# ADR 004: Scaffolded installation, versioned runtime

**Status:** Accepted for Compose deployments. [ADR 058](058-standalone-personal-runtime.md) supersedes the personal default.

Context: adoption requires low setup friction, while production operation requires persistent infrastructure and upgradeability.

Alternatives include native standalone binaries, raw Compose setup, and copying application sources.

Decision: interactive CLI scaffolds a flexible workspace and configures a versioned container runtime, with equivalent automation support and adaptive browser onboarding.

Consequence: manage template compatibility, health checks, upgrades and safe initialization independently from application source code. Demo data must remain isolated.
