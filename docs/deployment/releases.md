# Release and distribution policy

Apache-2.0 for first-party platform, CLI and SDKs; third-party dependencies, fonts, reference assets and any later installed tooling retain applicable licenses. No open-core restrictions, compulsory cloud accounts, license activation or mandatory telemetry. Users supply provider access or compatible local models. Check trademark and package namespace availability before publication.

| Artifact | Target distribution |
|---|---|
| Source | GitHub |
| Platform image | GitHub Container Registry, ARM64/AMD64 via Buildx |
| CLI | [Go launcher or standalone executable from GitHub Releases](../reference/cli.md#install-the-personal-cli) |
| Python SDK | PyPI |
| TypeScript SDK | npm |
| Documentation | Markdown initially, customized VitePress/GitHub Pages when useful |

Semantic Versioning, initial public `v0.1.0`; synchronize component versions initially, revisit once compatibility demands it. GitHub Actions, pinned dependencies/images, release checksums, provenance/attestations, SBOM, vulnerability scans, install/upgrade smoke tests and explicit compatibility policy. No package publication until applicable tests and review pass. No automatic migration rollback assumption. Keep changelog and security disclosure instructions current. Publish real screenshots and reproducible examples only, no fabricated benchmarks or unshipped functionality claims.

## Publish the personal CLI

The public alpha uses launcher `v0.1.0-alpha.2.go.1` and runtime `runtime-v0.1.0-alpha.2`. The maintainer authorized early publication before full platform acceptance. The steps below describe the normal release checks. The previous alpha.1 and alpha.2 releases and tags were removed. Runtime tags start with `runtime-` to keep them separate from Go module versions. Never recreate the removed tags.

1. Before republishing alpha.2 under a new runtime tag, record passing release smoke, security and recovery checks and human acceptance under [ADR 058](../adr/058-standalone-personal-runtime.md) on macOS and Linux ARM64 and AMD64 and Windows x64. Test fresh installation, trust, authentication, persistence, recovery and upgrade on each native host with the exact pinned assets. Local checksum verification alone leaves this gate open. **Obtain explicit approval before publishing** those exact bytes and checksums under `runtime-v0.1.0-alpha.2`. Verify all five public assets and their published checksum entries against the launcher pins. Direct downloads and the Go launcher use the same files. A rebuild may change the bytes. On each host, follow the [direct installation steps](../reference/cli.md#download-the-standalone-executable) and record the release, hash, version and help output.
2. Confirm successful checks on the reviewed upstream `dev` commit. From a clean checkout of that commit, **only with explicit approval to publish the Go module**, run `make release-go VERSION=v0.1.0-alpha.2.go.1`. This pushes a public tag. Never move the tag or replace published assets.
3. Check [public Go verification](../../.github/workflows/verify-distribution.yml) on macOS and Linux ARM64 and AMD64, plus Windows x64. The verifier starts a fresh shell with the Go installation directory on PATH and checks `tessera --version` and `tessera --help` offline. Record the resolved `@latest` version, full launcher revision, run and outcome for each host. Stable tags take precedence over prereleases. For a clean-host repeat with Python 3.11+, Git and Go, run `python3 scripts/verify_distribution.py v0.1.0-alpha.2.go.1 <full-launcher-SHA> <target>` using a workflow target such as `linux_amd64`.

Keep [#72](https://github.com/mdombrov-33/tessera/issues/72) open through public checks and human review. Test interactive setup, OS trust, browser handoff, WSL and live applications separately.

## Publish a future runtime

For a new runtime, replace `N` with the prerelease number. Review the [native builds](../../.github/workflows/personal.yml) and checks on the exact upstream `dev` revision. Record human review of fresh installation, trust, authentication, persistence, recovery and upgrade on all five targets under [ADR 058](../adr/058-standalone-personal-runtime.md).

After acceptance set the repository variable `TESSERA_NATIVE_ACCEPTED_TAG` to the exact reviewed tag, including the prefix, e.g. `runtime-v0.1.0-alpha.N`. With explicit publication approval, authenticated GitHub CLI and a clean checkout of that revision, run `make release VERSION=v0.1.0-alpha.N`. This pushes `runtime-v0.1.0-alpha.N` for the [runtime workflow](../../.github/workflows/release.yml). Record the revision, workflow run, checksums and provenance. Review new launcher pins and any data migration separately before publishing a matching launcher.

## Verify a Compose candidate

These contributor checks are separate from personal installation. Build the application image and CLI from the same source revision. For a local candidate, run the CLI and direct Compose smoke checks against the exact built image and record the revision, image ID and platform. See [verification](../development/verification.md#workbench-development) for the executable checks.

To build a local multi-platform candidate without publishing it, run `docker buildx build --platform linux/amd64,linux/arm64 --output type=oci,dest=/path/to/candidate.oci.tar .` from the repository root. Load the archive with `docker load --input /path/to/candidate.oci.tar` and use the reported image ID with the direct Compose smoke. Run each variant on native hardware for release acceptance; emulated runs are additional evidence.

The GoReleaser configuration builds CLI archives for macOS, Linux and Windows on ARM64 and AMD64, plus a SHA-256 checksum file. With GoReleaser v2.20.5 and the repository's Go toolchain installed, run `goreleaser check` and `goreleaser release --snapshot --clean --parallelism=2` from the repository root to create local snapshots in `dist/`. Snapshot artifacts are not published. Verify their checksums and test the extracted executable on the intended platform.

For a candidate built with a pinned image reference, run
`python3 scripts/verify_cli_candidate.py dist --version <archive-version> --image <registry-image@sha256:digest>`.
This checks the six expected archives and checksums and verifies that each
executable contains the supplied reference. It does not prove the image exists,
that the executable selects it at runtime, or that the candidate is releasable;
those require the installation smoke and remaining release checks.

To build and verify a candidate in a running, disposable local registry, run:

```sh
python3 scripts/build_release_candidate.py --tag 127.0.0.1:<port>/tessera:<candidate-tag> --output /path/to/new-candidate-results
```

The registry must already be reachable by the Docker daemon and Buildx. The
command only accepts a `127.0.0.1` registry: it refreshes base image tags,
builds Linux AMD64 and ARM64 variants with BuildKit provenance, pushes to that
registry, then passes the resulting digest to the archive and installation
checks below. After those checks, it generates a CycloneDX SBOM and vulnerability
report for each platform using Trivy v0.77.0 (`--trivy` selects its executable;
`--trivy-cache-dir` optionally selects its database cache). `security-check.json`
stays incomplete if either scan fails; completed scans still require review of
their findings. This path requires a Docker image store that exposes the
architecture-specific manifest digest through `docker image inspect`. It fails
if that digest cannot be pulled from the registry. Build metadata is saved after
the installation checks pass. BuildKit provenance is not an independently
verified signature or an attestation of a clean source tree. The registry and
its lifecycle remain the operator's responsibility.

The `Release candidate checks` GitHub Actions workflow runs this sequence on
manual dispatch and uploads reports as workflow artifacts. Run it for the
revision being considered for release; routine PRs use the faster required
project and backend checks instead. Its first GitHub-hosted run was reviewed;
the [candidate run for PR #16](https://github.com/mdombrov-33/tessera/actions/runs/48714271451)
passed on that runner. A green scan step records that
reports were generated, not that their findings were approved. The runner's
ARM64 build uses emulation; it does not replace native platform acceptance.

To build CLI snapshots and run both installation smoke paths against an
already-built image in an accessible local registry, run:

```sh
python3 scripts/verify_release_candidate.py --image <registry-image@sha256:digest> --output /path/to/new-candidate-results
```

This requires GoReleaser v2.20.5, Go, Docker Compose, Python, Node, installed
frontend dependencies and Google Chrome. It refuses a dirty Git tree by
default; `--allow-dirty` is only for development and records that fact. It
creates the output directory, builds six snapshot archives, verifies them,
pulls the supplied image and runs the packaged CLI and direct Compose smoke
tests. The result file remains `incomplete` unless all checks pass. The
operator must independently verify the image came from the same source; this
command does not establish image provenance, generate an SBOM or scan for
vulnerabilities. The browser smoke bypasses certificate trust and Docker may
reuse cached layers. Snapshots and passing smoke tests are not a public release.

With Trivy v0.77.0 installed and the image variant available in Docker's local
image store, generate a CycloneDX SBOM and vulnerability report for a platform:

```sh
python3 scripts/scan_candidate_image.py --image <registry-image@sha256:digest> --platform linux/arm64 --output /path/to/new-scan-results
```

Repeat for each image platform after making its architecture-specific manifest
available locally. Use that manifest's digest, not just the multi-platform index
digest: Docker's local image export may select the host architecture even when a
different platform is requested. The scan checks the image metadata and refuses
to label an unexpected architecture as a pass.
The scanner downloads a vulnerability database and records findings; successful
execution does not mean the image has no vulnerabilities or is approved for
release. Review the reports, affected versions and fixes before publication.
The runtime image currently pins security updates for three Debian libraries
that were newer than the selected Python base image. Review these pins with
each base image update; Debian repositories may remove old versions, in which
case the build fails until the pins are deliberately updated. These pins alone
do not make the complete image reproducible: base image tags and package
repositories are not yet fixed to immutable snapshots.

For a published candidate, set `TESSERA_RELEASE_IMAGE` to the matching versioned GHCR image pinned by its multi-platform digest before running GoReleaser. The release build embeds that reference and refuses a missing or mutable reference. Verify native ARM64 and AMD64 image startup. Validate installation and HTTPS trust on each supported OS/browser combination. Local Go cross-builds establish that binaries compile. Record runtime results independently.

Source builds and snapshots without a configured release image use a locally built `tessera:local` image and record its local image ID. A local image ID cannot be pulled from a registry. Public image publication, independent provenance verification, security review and native platform acceptance are still needed before publication.


For the current installation status and platform evidence, see the [personal installation summary](personal-installation-status.md).
