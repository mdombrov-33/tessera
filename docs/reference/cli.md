# Command-line interface

## Install the personal CLI

For the public alpha, choose the Go launcher or download the same standalone runtime directly from GitHub Releases. Both include the database and run without Docker. Inside WSL, use the Linux instructions.

### Install the Go launcher

Use Go 1.22+ with its binary directory on `PATH`. Check `go env GOBIN`. If empty, use the `bin` directory under `go env GOPATH`.

```sh
go install github.com/mdombrov-33/tessera@latest
tessera --version
tessera --help
```

Compare the version with the published launcher tag (`v0.1.0-alpha.3.go.1`). The first operational command downloads the matching alpha.3 runtime for macOS or Linux on ARM64 or AMD64, or Windows x64. The launcher verifies its SHA-256 against an embedded digest before use. Allow network access and disk space for the initial download.

### Download the standalone executable

No Go toolchain is required. Open [runtime-v0.1.0-alpha.3 on GitHub Releases](https://github.com/mdombrov-33/tessera/releases/tag/runtime-v0.1.0-alpha.3).

1. Download `tessera_0.1.0-alpha.3_checksums.txt` and the matching `tessera_0.1.0-alpha.3_<target>_standalone` executable. Use `darwin_arm64` (Apple Silicon), `darwin_amd64` (Intel Mac), `linux_arm64`, `linux_amd64` or `windows_amd64` (x64, filename ends in `.exe`).
2. Before running it, replace `FILE` with the downloaded filename in `shasum -a 256 FILE` (macOS), `sha256sum FILE` (Linux) or `Get-FileHash FILE -Algorithm SHA256` (PowerShell). Stop unless the hash matches the single entry for that filename.
3. Rename the file to `tessera` and run `chmod +x tessera` on macOS or Linux. On Windows rename it to `tessera.exe`. Put it in a directory on your `PATH` to run `tessera` from any project.
4. In a fresh terminal, run `tessera --version` and `tessera --help`. Expect runtime version `0.1.0-alpha.3`.

### Inspect your first request

In alpha.3, interactive setup can continue into browser authorization. Run `tessera init` from your app directory. Confirm Python, TypeScript or both and the entry points. Choose metadata or approved content capture and review the proposed files before connecting. Approve localhost certificate trust only for your own installation. Linux Chromium trust needs NSS `certutil`. Complete the one-use browser login and check the selected project and environment.

Start your app normally and send a supported request. Find its trace in Explore, then inspect the captured evidence in Analyze. Missing evidence remains unassessed. If the browser failed to open, retry with `tessera open`. Use `tessera status` for service state and `tessera doctor` to check delivery after sending a request.

### Stop, recover or change installations

- Use `tessera down` to stop, `tessera up` to restart and `tessera open` to return. Repeat init with the same flags in the same repository to resume setup. Tessera saves the approved connection privately before creating the app workspace. If a reviewed source changes, inspect the new edit and approve it interactively before continuing. Run it in another app for a separate project.
- Retry an interrupted download with the same command. For a checksum failure, stop and verify the release before retrying. Keep the working version available. The launcher can reopen a cached, verified runtime offline.
- Before upgrading, stop Tessera and back up `~/.tessera-personal`. Keep the same OS account, installation directory and credentials. If the runtime refuses a different bundle, return to the compatible executable. Never edit the installation manifest to force a match. A runtime upgrade requires tested migration and recovery.
- To update, rerun the Go installation command or verify the new standalone executable before replacing the old one. Check `tessera --version` in a fresh terminal. To find competing commands, use `type -a tessera` in Bash or `where.exe tessera` on Windows.
- To uninstall, remove only the Go launcher or the standalone executable you installed. Projects, evidence, credentials, app edits and any approved certificate trust remain. Keep this data private. Reinstall a compatible version to reconnect. Existing Compose deployments stay separate.

### Supported application capture

The standalone integration currently covers non-streaming text requests over Python HTTPX and JavaScript fetch for the three supported endpoint families. Python needs HTTPX in the application environment. Ambiguous entry points require an explicit import. Framework-specific instrumentation remains in progress.

If the Python project declares `openai-agents`, setup offers a tracing processor alongside the SDK’s existing processors. It captures SDK operations with their original IDs and parent relationships. The SDK controls which model details it exposes. A workflow without an explicit application outcome remains unknown.

For a custom Python request, use an explicit trace and set the result on the yielded fields. Pass the yielded span ID as `parent` to a nested step. Use `--manual` when you only want explicit instrumentation.

```python
from tessera.trace import RequestTrace

trace = RequestTrace()
with trace.step("Check delivery", input={"parcel": "A42"}) as (span_id, fields):
    reply = lookup_delivery("A42")
    fields["output"] = reply
trace.send("Where is my parcel?", reply)
```

### Browser trust and recovery

The personal runtime requests consent for its localhost server certificate in the current user’s store. Check the installation and store before approving. macOS uses the default user keychain, Windows the current user’s Trusted People store and Linux Chromium the NSS database. Other profiles can use different stores.

Before approving, compare the workbench address, certificate path and SHA-256 fingerprint. The standalone runtime saves its self-signed server certificate in `local-ca.crt`. It covers only `localhost` and cannot issue certificates.

On macOS, Chrome ignores SSL trust rules that specify a hostname. If an earlier CLI added such a rule, `tessera open` asks for consent again. Approval applies SSL trust to this certificate in the default user keychain without a hostname policy. The browser still checks the certificate’s hostname and validity. Tessera checks the live service and the saved certificate before and after the update. If the certificate has a denial, other policies or administrator settings, review the matching fingerprint in Keychain Access before retrying.

If trust is skipped or the browser warns, check the installation with `tessera status` and retry `tessera open` from the connected app. Check the active profile and certificate against the installation. A healthy service alone establishes no browser acceptance. Keep certificate validation enabled and preserve unrelated entries. Use `tessera open --print` to inspect the link without changing trust or launching a browser.

## Compose for contributors and existing deployments

The following commands use the separate CLI built from `cli/`. The personal Go launcher manages the standalone runtime.

`tessera init` creates the project scaffold and private installation files (by default `~/.tessera`), migrates the database, creates the owner, and starts the workbench at `https://localhost:8443` by default. Registry builds pull the pinned image by digest. Source builds use a locally built `tessera:local` image and record its local ID, which must remain available for restarts. Installations created before image pinning continue to use their original Compose configuration. Caddy serves and renews localhost HTTPS certificates.

Interactive setup requires a terminal on input and output. Review the paths, proposed HTTPS address and file list before continuing. The original installation bootstrap offers **Edit choices**. Use **Cancel** to exit before writing. Narrow terminals stack the steps. Set `NO_COLOR=1` to suppress color or use `TERM=dumb` for plain prompts.

Interactive app setup finishes after connection verification with “Run tessera open to open the workbench.” From the connected repository, run `tessera open` to review browser trust. For a Compose scaffold created with `init --dir`, use `tessera open --installation-dir ~/.tessera` with the installation path shown by init. Use the same command to retry if you skip trust or the browser fails to launch.

Tessera asks before adding the installation’s local CA to the current user’s trust store. The OS may request separate authorization. On macOS, approval applies SSL trust in the default user keychain. If the CA has a denial, custom policy or administrator settings, review its fingerprint in Keychain Access before retrying. Windows uses the current user’s root store, and Linux targets Chromium’s NSS database and requires NSS `certutil`. Other browser profiles may use separate trust stores. Sign in as owner after launch.

The installation directory keeps a copy of the public CA as `local-ca.crt`. Keep the Compose `caddy_data` volume across restarts. It holds the CA private key and belongs exclusively to Caddy. Anyone with that key could issue certificates trusted by your browser. Before permanently removing an installation or resetting that volume, remove the corresponding CA from the user store using the saved certificate to identify it. To deliberately reset local HTTPS, remove the old CA from your browser or OS store, then remove the saved `local-ca.crt` and rerun setup against the replacement volume. On Linux, the entry starts with `Tessera Local HTTPS` and ends in the first 16 hex digits of its SHA-256 fingerprint.

For non-interactive testing, `init --yes` reads `TESSERA_OWNER_PASSWORD` from its environment and uses `owner` as the account name. The password must have 12–1024 characters and no line breaks. Supply it through a protected environment, not a command-line argument or committed file. If startup fails after all setup files are created, rerunning `init` with the same workspace and installation paths resumes the installation; if the owner already exists, its password must match. To replace a forgotten password, rerun interactive setup with the same paths and `--reset-owner-password`. This signs out the owner’s existing sessions and preserves the project and database. Incomplete file creation is reported and requires inspection; existing files are not overwritten.

## Initialize from an application repository

These examples continue the Compose CLI instructions above.

Run `tessera init` from the application root. The CLI creates or reuses a local installation, signs in as the owner, and offers a new project named after the directory with a Development environment. For an existing installation, choose an available project and environment or create new ones. Review the workspace, installation, capture mode and files before confirming. A new environment starts with metadata only unless you explicitly enable content. An existing environment must already allow content before the CLI can collect it.

```sh
tessera init
# Run your usual app command, then inspect the result.
tessera open
```

The CLI writes `tessera/connection.json`, `trace.mjs`, `trace.d.mts` and an ignored `.local.json` pointing to the installation. The scoped token is in a private per-workspace record under the installation's `connections/` directory. The runtime verifies the saved local CA. Repeating init checks the saved credential. If setup stops after provisioning, repeat it with the same paths and options. Never commit the private installation, owner password or provider key.

**Automatic capture** applies to non-streaming text chat completions sent with global fetch to OpenRouter and OpenAI. For Bun projects with a Bun lockfile and no existing bunfig.toml, init proposes a new preload configuration. Run the app normally. Existing Bun configuration is preserved. In Node or other Bun projects, use `tessera run -- node app.mjs` or `tessera run -- bun index.ts`. Each supported call creates one trace. Streaming, multimodal payloads, other transports and other providers require explicit instrumentation.

**Application operations** use `RequestTrace` from `./tessera/trace.mjs`. Create one per request. Wrap actual calls with `step(name, kind, input, run, evidence, parentId)`. The callback receives a span ID and the result contains the ID and value. Pass that ID to child steps and use links for dependencies between siblings. Finish with `await trace.send(request, reply)` or omit the reply on failure. Model calls inside these steps skip automatic capture. Use `--manual` to skip the preload. Other languages can send evidence using the [native HTTP contract](../development/native-ingestion.md).

Use only approved input. Set `TESSERA_REDACT` to mask a literal value in captured text, or pass a list via `new RequestTrace({redact: [...]})`. This is source filtering for known values. Avoid including sensitive fields, keys, operation names or IDs. The integration reports rejected and dropped traces on stderr. Delivery has a 1.5 second timeout and the app continues if delivery fails.

Use `tessera open --print` to inspect the latest delivery link without launching a browser. `tessera open` checks the connection then opens Explore, using the last accepted trace even after a later rejection or drop. Use `tessera up` after a stop. The browser requires its own owner sign-in and certificate trust. `tessera disconnect` revokes the credential and leaves historical evidence available.

The CLI uses the repository connection first, then `TESSERA_INSTALLATION_DIR`, then the absolute path in `tessera/default-installation` under the operating system's user configuration directory, then `~/.tessera`. An explicit `--installation-dir` takes precedence. A setup with only `--dir` uses the original installation bootstrap. With application flags such as `--project`, `--dir` names the integration workspace inside the app root. Use the same arguments when resuming. For a nested TypeScript entry, resolve the import relative to that file. For example, use `import "../tessera/trace.mjs";` in `src/index.ts`. For unattended app setup, use `--yes` with the protected owner password, optional `--capture-content`, and optional `--project` and `--environment` values. Use IDs for existing targets and names for new ones.

## Inspect a local installation

Use `tessera status` to check service state and find the configured workbench URL. A ready result requires healthy PostgreSQL and a workbench response over HTTPS verified against the installation's pinned CA. This check does not establish browser trust. If Compose removed the one-shot migration container, migration is reported as unknown because there is no retained exit result.

Use `tessera doctor` to check setup files and observable service state. Compose installations also check Docker, the image, Compose configuration and port availability. In a connected app, doctor checks the credential and last recorded trace delivery. A missing delivery attempt remains unknown. A rejected or dropped attempt fails the check. A stopped installation can pass its installation checks if the configuration is valid and its port is free. A failure or an unknown check includes guidance. Neither command starts services or changes installation files.

Set `TESSERA_LOG_LEVEL=DEBUG` for operation diagnostics on stderr. Set `TESSERA_LOG_FORMAT=json` for one JSON event per line. Events include the operation, outcome, elapsed time, version and failure category. Keep ordinary command output on stdout.

Human diagnostics group failures first, followed by unknown results and successful checks. JSON retains the original check order. Both commands accept `--installation-dir` for custom installations and `--json` for scripts. They use the same installation resolution as application init.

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
