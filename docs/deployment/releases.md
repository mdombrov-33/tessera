# Release and distribution policy

Apache-2.0 for first-party platform, CLI and SDKs; third-party dependencies, fonts, reference assets and any later installed tooling retain applicable licenses. No open-core restrictions, compulsory cloud accounts, license activation or mandatory telemetry. Users supply provider access or compatible local models. Check trademark and package namespace availability before publication.

| Artifact | Target distribution |
|---|---|
| Source | GitHub |
| Platform image | GitHub Container Registry, ARM64/AMD64 via Buildx |
| CLI | [Personal installation channels](../reference/cli.md#standalone-builds) and separate Compose archives |
| Python SDK | PyPI |
| TypeScript SDK | npm |
| Documentation | Markdown initially, customized VitePress/GitHub Pages when useful |

Semantic Versioning, initial public `v0.1.0`; synchronize component versions initially, revisit once compatibility demands it. GitHub Actions, pinned dependencies/images, release checksums, provenance/attestations, SBOM, vulnerability scans, install/upgrade smoke tests and explicit compatibility policy. No package publication until applicable tests and review pass. No automatic migration rollback assumption. Keep changelog and security disclosure instructions current. Publish real screenshots and reproducible examples only, no fabricated benchmarks or unshipped functionality claims.

## Publish the Go launcher

During development, publish only the Go launcher. Candidate `v0.1.0-alpha.2.go.1` uses the existing [alpha.2 standalone executables](https://github.com/mdombrov-33/tessera/releases/tag/v0.1.0-alpha.2). Review their embedded SHA-256 pins against the published checksums. A launcher tag does not authorize a new runtime or a data migration.

1. Review and merge the launcher into `dev`. Test [installation from dev](../reference/cli.md#install-the-go-launcher-during-development) and confirm successful checks on that exact commit.
2. **Only when authorized to publish**, run `make release-go VERSION=v0.1.0-alpha.2.go.1` from a clean checkout of the reviewed upstream `dev` commit. Pushing the tag makes it public. Never move it or replace published assets.
3. Check [public Go verification](../../.github/workflows/verify-distribution.yml) on macOS and Linux ARM64 and AMD64, plus Windows x64. Record the resolved `@latest` version, full launcher revision, run and outcome for each host. Stable tags take precedence over prereleases. For a clean-host repeat with Python 3.11+, Git and Go, run `python3 scripts/verify_distribution.py go v0.1.0-alpha.2.go.1 <full-launcher-SHA> <target>` using a workflow target such as `linux_amd64`.

Keep [#72](https://github.com/mdombrov-33/tessera/issues/72) open through public checks and human review. Test interactive setup, OS trust, browser handoff, WSL and live applications separately.

## Publish a personal prerelease

**Deferred until after development.** The separate [native release workflow](../../.github/workflows/release.yml) targets alpha.3 and includes installer and package publication. Recheck the launcher’s runtime selection before resuming it.

1. Set the candidate in [backend.yml](../../.github/workflows/backend.yml) before review. For local rehearsal on macOS or Debian-compatible Linux use `make personal VERSION=v0.1.0-alpha.3`. The [native jobs](../../.github/workflows/personal.yml) build and smoke-test the standalone packages. Before tagging, record human review of fresh installation and command discovery, trust, authentication, persistence, recovery and upgrade on all five native targets under [ADR 058](../adr/058-standalone-personal-runtime.md). Only then set the repository variable `TESSERA_NATIVE_ACCEPTED_TAG` to the exact reviewed tag including `v`. Missing or stale approval blocks GitHub release publication and dependent jobs. The public Go tag itself becomes visible on push.
2. After approval, wait for successful checks on the exact `dev` revision. Queued runners are still pending. With authenticated GitHub CLI and a clean checkout tracking that upstream commit, run `make release VERSION=v0.1.0-alpha.3` **only when authorized to publish**. This pushes the tag. The workflow reuses the five native builds, stages installers and package channels, publishes the GitHub prerelease and checks public downloads and Go resolution.
3. Enable `TESSERA_PUBLISH_NPM` as a repository variable set to `true` only after confirming scope ownership and configuring npm trusted publishing for all six packages. The npm job uses OIDC and publishes platform packages before the wrapper under `alpha`. Reserve `latest` for stable. A skipped job leaves npm and npx pending.
4. For a publication failure rerun failed jobs with the retained artifacts. Inspect digest conflicts before retrying. The draft and npm publishers skip matching uploads and refuse changed bytes. Never replace a public version or move its tag. Candidate artifacts expire after 14 days. If they expire before tagging, repeat checks at the same revision.
5. Record the commit, run, checksums, provenance, resolved versions, failed or skipped jobs and clean-host outcomes. Go `@latest` prefers stable tags when available. Verify the actual version. Pinned npm checks do not establish default resolution. The [binary formula](../../packaging/README.md) is for staging. Homebrew core needs an eligible stable source release and separate acceptance.

### Check native upgrades and public resolution

The native jobs install an older launcher fixture built from the same source with version `v0.0.0-alpha.1`, upgrade to the candidate, remove it and reinstall it. They check command discovery, version, help and removal. Test retained data and recovery from the actual published alpha.2 installation separately before granting native approval.

Before resuming other channels, restore public checks for npm, npx, Homebrew and direct downloads alongside Go. Record all 24 results across the five hosts, excluding Homebrew on Windows. An alpha release alone cannot satisfy the stable Homebrew and default npm checks.

## Verify a Compose candidate

Build the application image and CLI from the same source revision. For a local candidate, run the CLI and direct Compose smoke checks against the exact built image and record the revision, image ID and platform. See [verification](../development/verification.md#workbench-development) for the executable checks.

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

For a published candidate, set `TESSERA_RELEASE_IMAGE` to the matching versioned GHCR image pinned by its multi-platform digest before running GoReleaser. The release build embeds that reference and refuses a missing or mutable reference. Verify native ARM64 and AMD64 image startup. Package the matching Go CLI binaries as GitHub Release archives with checksums and validate installation and HTTPS trust on each supported OS/browser combination. Local Go cross-builds establish that binaries compile. Record runtime results independently.

Source builds and snapshots without a configured release image use a locally built `tessera:local` image and record its local image ID. A local image ID cannot be pulled from a registry. Public image publication, Homebrew distribution, independent provenance verification, security review and native platform acceptance are still needed before publication.


For the current installation status and platform evidence, see the [personal installation summary](personal-installation-status.md).
