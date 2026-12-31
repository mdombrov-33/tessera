# Personal installation: current status

The [personal CLI](../reference/cli.md#install-the-personal-cli) has two planned installation routes. The Go launcher fetches the same standalone executable available for direct download from GitHub Releases. Neither route is public yet. The [active plan](../../harness/plans/active/FND-005.md) tracks standalone verification under [#60](https://github.com/mdombrov-33/tessera/issues/60) and [#72](https://github.com/mdombrov-33/tessera/issues/72).

The remaining sections describe separate contributor checks and earlier Compose evidence. Closing the original installation issues on 2026-12-11 did not establish platform acceptance.

## What is built

Tessera packages the current backend and workbench in an application image.
The Go CLI creates a workspace and separate installation configuration with
`tessera init`, starts an existing installation with `tessera up`, and checks
it with `tessera status` and `tessera doctor`. Docker Compose can also operate
the installation directly. The local setup uses an owner account and Caddy
for HTTPS. These are installation foundations, not a finished evaluation
platform. Backend logging remains separate in [issue #11](https://github.com/mdombrov-33/tessera/issues/11).

Changes were merged into `dev` through PRs [#7](https://github.com/mdombrov-33/tessera/pull/7),
[#12](https://github.com/mdombrov-33/tessera/pull/12),
[#13](https://github.com/mdombrov-33/tessera/pull/13),
[#15](https://github.com/mdombrov-33/tessera/pull/15) and
[#16](https://github.com/mdombrov-33/tessera/pull/16). These changes were promoted
to `main` in PR [#21](https://github.com/mdombrov-33/tessera/pull/21); this does
not constitute a public release.

## What was checked

- On macOS ARM64 with Docker Desktop, disposable packaged-CLI and direct
  Compose installations passed startup, sign-in, restart and persistence
  checks. Browser smoke tests used a certificate bypass; separate macOS Chrome
  checks observed trust without a bypass, as described below.
- Candidate automation built a Linux AMD64/ARM64 image and six CLI archives,
  checked archive checksums and image references, ran installation smokes, and
  produced vulnerability reports and SBOMs. The GitHub Actions candidate checks
  for [PR #16](https://github.com/mdombrov-33/tessera/actions/runs/48714271451)
  passed. These checks do not constitute release approval.
- On 2026-12-11, Trivy 0.77.0 reported 47 high-severity package entries across
  11 Debian vulnerability IDs for each image architecture, without a reported
  Debian fix version. Pip removal eliminated five high Python-package entries
  from the runtime filesystem scan. Findings are scanner results, not an
  exploitability assessment; pip remains in inherited image layers.

## What to revisit before release

Choose the supported operating systems and browsers and test clean installs,
real browser trust and recovery on each. Review the image findings against
current advisories and patches; verify independent provenance and a clean
artifact download; and obtain human acceptance. Also investigate the warning
observed in the existing macOS Chrome profile. Do not change an existing user's
trust entries to manufacture a clean test; use an isolated account or machine.
A green scan or emulated run alone does not satisfy these checks.

## Platform verification targets

These are initial verification targets, not a claim that a platform is supported
or an exhaustive browser compatibility policy. Expand the matrix only with
recorded evidence and an explicit support decision. Archive cross-builds and
container emulation do not establish native installation or browser trust.

| Target | Installation evidence | Browser trust evidence | Remaining |
|---|---|---|---|
| macOS ARM64, Docker Desktop, Chrome | Packaged CLI and direct Compose smokes passed on a disposable installation. | A fresh Chrome session and the user's Incognito session reached the workbench without a warning after CA import; an existing profile still showed a warning. On 2026-12-11, a fresh headless Chrome 158.0.8127.108 profile on macOS 27.2.1 loaded the existing workbench with HTTP 200 and no certificate bypass. | Reproduce interactive setup and recovery on a clean installation; investigate the existing-profile warning. |
| macOS AMD64, Docker Desktop, Chrome | CLI archive cross-built only. | Not verified. | Native installation, trust and recovery. |
| Windows AMD64, Docker Desktop, Chrome | CLI archive cross-built only. | Not verified. | Native installation, current-user trust and recovery. |
| Linux AMD64, Docker Compose, Chromium with NSS `certutil` | CLI archive cross-built; the image ran under emulation on macOS. | Not verified. | Native installation, NSS profile trust and recovery. Record distribution and browser packaging. |
| Windows ARM64 and Linux ARM64 host | CLI archives cross-built; the Linux ARM64 container ran in Docker Desktop's VM. | Not verified on a native host. | Decide release support and perform native installation and trust verification if included. |

For each proposed supported combination, use an isolated test account or
machine and a disposable installation. Record OS and architecture, Docker and
browser versions, browser profile and packaging, CLI version, image digest,
commands, date, and outcomes. With certificate checks enabled, verify initial
consent and sign-in, repeated setup, skipped or refused trust, restart,
hostname mismatch, removal of the exact installation's trust entry, and
recovery after removal. Test a missing trust tool or inaccessible store where
applicable. Do not alter a user's existing trust entries or installation to
manufacture a clean test. Record unavailable environments as unverified; report
test bypasses explicitly. The full security and lifecycle acceptance questions
are in [local HTTPS research](../development/local-https-trust-research.md#acceptance-evidence-before-integration).

See [roadmap](../development/roadmap.md), [quality](../development/quality.md) and [topology](topology.md).

## Where the details live

The [FND-005 plan](../../harness/plans/active/FND-005.md) retains historical
evidence, and the [release policy](releases.md) contains repeatable build and
verification commands. The [CLI reference](../reference/cli.md) describes the
current commands and trust-store behavior.
