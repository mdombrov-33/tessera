# Release and distribution policy

Apache-2.0 for first-party platform, CLI and SDKs; third-party dependencies, fonts, reference assets and any later installed tooling retain applicable licenses. No open-core restrictions, compulsory cloud accounts, license activation or mandatory telemetry. Users supply provider access or compatible local models. Check trademark and package namespace availability before publication.

| Artifact | Target distribution |
|---|---|
| Source | GitHub |
| Platform image | GitHub Container Registry, ARM64/AMD64 via Buildx |
| CLI | GitHub Releases via GoReleaser; Homebrew tap; Linux/Windows archives |
| Python SDK | PyPI |
| TypeScript SDK | npm |
| Documentation | Markdown initially, customized VitePress/GitHub Pages when useful |

Semantic Versioning, initial public `v0.1.0`; synchronize component versions initially, revisit once compatibility demands it. GitHub Actions, pinned dependencies/images, release checksums, provenance/attestations, SBOM, vulnerability scans, install/upgrade smoke tests and explicit compatibility policy. No package publication until applicable tests and review pass. No automatic migration rollback assumption. Keep changelog and security disclosure instructions current. Publish real screenshots and reproducible examples only, no fabricated benchmarks or unshipped functionality claims.

See [roadmap](../development/roadmap.md), [quality](../development/quality.md) and [topology](topology.md).
