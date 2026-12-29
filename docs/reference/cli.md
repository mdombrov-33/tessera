# Command-line interface

Go standalone binary: Cobra, Huh, Bubble Tea, Lip Gloss, Bubbles, standard net/http, oapi-codegen, slog, native tests/Testify and GoReleaser. Native macOS ARM64 and AMD64 distributions; Linux and Windows archives. No Python/Node runtime requirement. No parallel evaluation engine and no complete terminal replacement for the browser workbench.

The [personal installation interaction design](../design/cli.md) proposes the setup, startup, status and diagnostic flows. The [CLI visual reference](../design/references.md#cli-setup-reference) records their visual direction. These are design targets. The command behavior below describes the current CLI.

`tessera init` creates the project scaffold and private installation files (by default `~/.tessera`), migrates the database, creates the owner, and starts the workbench at `https://localhost:8443` by default. Release builds select their matching registry image by digest and download it when needed. Source builds use a locally built `tessera:local` image and record its local ID, which must remain available for restarts. Installations created before image pinning continue to use their original Compose configuration. Caddy serves and renews localhost HTTPS certificates.

Interactive setup requires a terminal on input and output. Review the paths, proposed HTTPS address and file list before continuing. Choose **Edit choices** to revise the workspace and re-enter credentials, or **Cancel** to exit before writing. Narrow terminals stack the steps. Set `NO_COLOR=1` to suppress color or use `TERM=dumb` for plain prompts.

During interactive setup, Tessera asks before adding the installation’s local CA to the current user’s trust store. The OS may request separate authorization. macOS uses the user keychain, Windows uses the current user’s root store, and Linux targets Chromium’s NSS database and requires NSS `certutil`. Other browser profiles may use separate trust stores. If trust fails or is skipped, the service can keep running. Rerun `init` with the same paths to retry. Non-interactive setup leaves user trust unchanged.

The installation directory keeps a copy of the public CA as `local-ca.crt`. Keep the Compose `caddy_data` volume across restarts. It holds the CA private key and belongs exclusively to Caddy. Anyone with that key could issue certificates trusted by your browser. Before permanently removing an installation or resetting that volume, remove the corresponding CA from the user store using the saved certificate to identify it. To deliberately reset local HTTPS, remove the old CA from your browser or OS store, then remove the saved `local-ca.crt` and rerun setup against the replacement volume. On Linux, the entry starts with `Tessera Local HTTPS` and ends in the first 16 hex digits of its SHA-256 fingerprint.

For non-interactive testing, `init --yes` reads `TESSERA_OWNER_PASSWORD` from its environment and uses `owner` as the account name. The password must have 12–1024 characters and no line breaks. Supply it through a protected environment, not a command-line argument or committed file. If startup fails after all setup files are created, rerunning `init` with the same workspace and installation paths resumes the installation; if the owner already exists, its password must match. To replace a forgotten password, rerun interactive setup with the same paths and `--reset-owner-password`. This signs out the owner’s existing sessions and preserves the project and database. Incomplete file creation is reported and requires inspection; existing files are not overwritten.

## Inspect a local installation

Use `tessera status` to check service state and find the configured workbench URL. A ready result requires healthy PostgreSQL and a workbench response over HTTPS verified against the installation's pinned CA. This check does not establish browser trust. If Compose removed the one-shot migration container, migration is reported as unknown because there is no retained exit result.

Use `tessera doctor` to check setup files, Docker and Compose, the installation's application image, Compose configuration and observable service and port state. A stopped installation can pass its checks if the configuration is valid and its port is free. A failure or an unknown check includes guidance. Neither command starts services or changes installation files.

Human diagnostics group failures first, followed by unknown results and successful checks. JSON retains the original check order. Both commands accept `--installation-dir` for custom installations and `--json` for scripts. The default directory is `~/.tessera`.

| Command | JSON fields | Exit status |
| --- | --- | --- |
| `status` | `installation`, optional `workspace`, `compose_project` and `workbench_url`, `state`, `application`, `database`, `proxy`, `migration`, `detail` | 0 when ready, 1 otherwise |
| `doctor` | `installation`, `passed`, and `checks` containing `name`, `result`, and `detail` | 0 when all reported checks pass, 1 when any check fails or cannot be verified |

Overall status values are `ready`, `starting`, `stopped`, `failed`, `unknown`, `missing`, and `invalid`. Service values can also report `running` before readiness is verified. A retained migration exit can report `complete` or `failed`. Doctor check results are `pass`, `fail`, or `unknown`. Results go to stdout. Invalid command usage and errors that prevent a report go to stderr with exit status 1.

## Start or stop an existing installation

`tessera up` reopens a completed installation without asking for the owner password. It starts PostgreSQL, runs the controlled migration, starts the workbench and waits for HTTPS to respond using the saved CA. If a persisted volume is missing, check the Docker context or restore the volume before retrying. If setup was interrupted before the CA was saved, resume `tessera init` with the original paths.

To stop services while keeping the installation data, use the installation directory and Compose project shown by `tessera status`:

```sh
cd /path/to/installation
docker compose -p PROJECT --profile local-authenticated stop
```

Use the same project to start directly with Compose. Run these in order and proceed only if the previous command succeeds:

```sh
docker compose -p PROJECT up -d --wait postgres
docker compose -p PROJECT run --rm --no-deps -T migrate
docker compose -p PROJECT --profile local-authenticated up -d proxy
```

The commands above use the installation's `.env`. Run `tessera status` to check readiness. Keep the database and Caddy volumes across restarts.

## Commands (proposed public grammar)

| Command | Responsibility |
|---|---|
| `tessera init` | Interactive or non-interactive scaffold of repository-local project files; installation setup grammar remains open |
| `tessera down`, `open`, `logs` | Compose lifecycle, browser launch, service state and logs |
| `tessera upgrade` | Explicit pinned upgrades |
| `tessera login`, `context` | Authentication and installation/project context |
| `tessera config`, `sync` | Validate config and explicitly reconcile repository-managed resources |
| `tessera dataset`, `evaluator`, `experiment` | Import/export, definitions, revisions, run management |
| `tessera run`, `gate` | Execute suites, inspect durable results and evaluate acceptance policies |
| `tessera completion` | Shell completions |

Support TTY-aware interactive setup, plain-text/JSON output, stable exit codes, cancellation/detach semantics, non-interactive flags and env-based credentials for CI. Secure local credential storage, explicit context selection and no secret disclosure in logs. Ctrl+C while following a run detaches unless explicit cancellation is requested. In CI gate commands: 0 pass, 1 fail, 2 inconclusive, 3 execution/configuration error. Clarify command-specific behavior. Use explicit run IDs instead of ambiguous `latest` in production gates.

## Repository-local scaffold

```text
application/tessera/
  tessera.yaml
  .gitignore
  README.md
  evaluators/
  datasets/
  suites/
  experiments/
  policies/
  integrations/
```

This is a target layout, not the current scaffold; add resource folders only when supported. The installation has its own configuration and may serve multiple projects. Its Compose files and secrets do not have to live in an application repository. A personal setup may offer both installation and project initialization together. Exact commands, paths and configuration contracts remain open. Do not copy application source or commit secrets, sensitive datasets or runtime state. Safe non-overwriting initialization, explicit versioned upgrades, compatible migrations and documented backup recovery. Docker Compose remains directly usable without CLI.

See [installation](../product/installation.md), [deployment](../deployment/topology.md), [API](api.md).
