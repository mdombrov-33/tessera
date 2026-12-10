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

## Verify a personal installation candidate

Build the application image and CLI from the same source revision. For a local candidate, run the CLI and direct Compose smoke checks against the exact built image and record the revision, image ID and platform. See [verification](../development/verification.md#workbench-development) for the executable checks.

To build a local multi-platform candidate without publishing it, run `docker buildx build --platform linux/amd64,linux/arm64 --output type=oci,dest=/path/to/candidate.oci.tar .` from the repository root. Load the archive with `docker load --input /path/to/candidate.oci.tar` and use the reported image ID with the direct Compose smoke. Run each variant on native hardware for release acceptance; emulated runs are additional evidence.

The GoReleaser configuration builds CLI archives for macOS, Linux and Windows on ARM64 and AMD64, plus a SHA-256 checksum file. With GoReleaser v2.20.5 and the repository's Go toolchain installed, run `goreleaser check` and `goreleaser release --snapshot --clean --parallelism=2` from the repository root to create local snapshots in `dist/`. Snapshot artifacts are not published. Verify their checksums and test the extracted executable on the intended platform.

For a published candidate, set `TESSERA_RELEASE_IMAGE` to the matching versioned GHCR image pinned by its multi-platform digest before running GoReleaser. The release build embeds that reference and refuses a missing or mutable reference. Verify native ARM64 and AMD64 image startup. Package the matching Go CLI binaries as GitHub Release archives with checksums and validate installation and HTTPS trust on each supported OS/browser combination. Local Go cross-builds establish that binaries compile. Record runtime results independently.

Source builds and snapshots without a configured release image use a locally built `tessera:local` image and record its local image ID. A local image ID cannot be pulled from a registry. Image publication, release automation, Homebrew distribution, SBOMs, attestations, vulnerability scans and native platform verification are still needed before publication.

See [roadmap](../development/roadmap.md), [quality](../development/quality.md) and [topology](topology.md).
