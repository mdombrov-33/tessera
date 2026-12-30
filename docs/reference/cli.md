# Command-line interface

## Standalone builds

**Available today** — Download the `_standalone` executable from [v0.1.0-alpha.2](https://github.com/mdombrov-33/tessera/releases/tag/v0.1.0-alpha.2). Choose `darwin` for macOS, `linux` for Linux or WSL, and `windows` for Windows. Choose `arm64` for Apple Silicon or Linux ARM64 and `amd64` for Intel or AMD x64. Windows requires x64. Compare the file’s SHA-256 with the release checksums before running it. This build includes the runtime. No Docker, Go, Node or separate database setup is needed for Tessera.

For a direct download, use the full path to the executable in place of `tessera` below. On macOS and Linux allow execution in file properties first. For example, from your app on Apple Silicon, run `~/Downloads/tessera_0.1.0-alpha.2_darwin_arm64_standalone init`. A download alone does not install a global command.

### Planned installation options

**Pending publication and public checks.** The next candidate is v0.1.0-alpha.3. These are distribution targets. Choose one once available, then run `tessera init` inside your application unless using npx.

| Channel | Install or start | Prerequisite |
| --- | --- | --- |
| Go | `go install github.com/mdombrov-33/tessera@latest` | Go 1.22+ with Go commands on PATH |
| npm | `npm install -g @tessera/cli` | Node.js and npm with global commands on PATH |
| npx | `npx @tessera/cli init` inside your app | Node.js with npx. Use `npx @tessera/cli` for every command |
| Homebrew | `brew install tessera` | Homebrew on macOS or Linux, pending stable core acceptance |
| GitHub Releases | Download the launcher or install the matching package for a persistent command | macOS `.pkg`, Debian-compatible Linux `.deb` or Windows x64 `.msi` |

Use Linux tools inside WSL. On Windows use PowerShell, Command Prompt or Git Bash. Check the resolved version with `tessera --version` and usage with `tessera --help`. The launcher downloads and verifies its matching standalone build on the first operational command. Allow network access and disk space for that download.

### Inspect your first request

Run `tessera init`. Confirm Python, TypeScript or both and the entry points. Choose metadata or approved content capture and review the proposed files before connecting. Approve localhost certificate trust only for your own installation. Linux Chromium trust needs NSS `certutil`. Complete the one-use browser login and check the selected project and environment.

Start your app normally and send a supported request. Find its trace in Explore, then inspect the captured evidence in Analyze. Missing evidence remains unassessed. If the browser failed to open, retry with `tessera open`. Use `tessera status` for service state and `tessera doctor` to check delivery after sending a request.

### Stop, recover or change installations

- Use `tessera down` to stop, `tessera up` to restart and `tessera open` to return. Repeat init in the same repository to resume setup. Run it in another app for a separate project.
- Retry an interrupted download with the same command. For a checksum failure, stop and verify the release before retrying. Keep the working version available. A cached launcher and its verified runtime can reopen offline. npx may still need the registry if its cache is gone.
- Before upgrading or switching channels, stop Tessera and back up `~/.tessera-personal`. Keep the same OS account and installation directory. Check restore and migration compatibility before changing versions. For a refused downgrade, return to the compatible version.
- For an existing alpha.2 installation, keep the original executable or use the new launcher with `tessera --runtime v0.1.0-alpha.2 up`. Repeat the prefix for each command, including `open`, `init` and `down`. The first use needs the public alpha.2 download unless already cached. The installation stores a bundle digest without a release number, so the launcher cannot infer the old version. The runtime refuses to start a different bundle. Keep the original installation directory and credentials. Never edit its manifest to force a match. Moving the data to a newer runtime still requires a tested migration and backup recovery.
- Replace the download or rerun the Go or npm installation command. For Homebrew use `brew upgrade tessera`. For native upgrades, run the newer installer. Before switching channels remove the old command with its original manager. In a fresh terminal check `tessera --version`. If it differs, locate competing commands with `type -a tessera` in Bash or `where.exe tessera` on Windows.
- To uninstall, remove just the downloaded or Go executable, use `npm uninstall -g @tessera/cli`, `brew uninstall tessera` or remove the Debian package or Windows app. For the macOS package, confirm the installed file belongs to Tessera before removing `/usr/local/bin/tessera`. npx needs no global uninstall. Removing the command leaves projects, evidence and credentials in the private installation, plus app edits and any approved certificate trust. Keep this data private. Reinstall a compatible version to reconnect. Existing Compose deployments stay separate.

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

## Published alpha.1 and Compose

`tessera init` creates the project scaffold and private installation files (by default `~/.tessera`), migrates the database, creates the owner, and starts the workbench at `https://localhost:8443` by default. Release builds fetch their matching runtime from GitHub Releases, verify its archive checksum and load its pinned Docker image. Registry builds pull the pinned image by digest. Source builds use a locally built `tessera:local` image and record its local ID, which must remain available for restarts. Installations created before image pinning continue to use their original Compose configuration. Caddy serves and renews localhost HTTPS certificates.

Interactive setup requires a terminal on input and output. Review the paths, proposed HTTPS address and file list before continuing. The original installation bootstrap offers **Edit choices**. Use **Cancel** to exit before writing. Narrow terminals stack the steps. Set `NO_COLOR=1` to suppress color or use `TERM=dumb` for plain prompts.

During interactive setup, Tessera asks before adding the installation’s local CA to the current user’s trust store. The OS may request separate authorization. macOS uses the user keychain, Windows uses the current user’s root store, and Linux targets Chromium’s NSS database and requires NSS `certutil`. Other browser profiles may use separate trust stores. If trust fails or is skipped, the service can keep running. For the original bootstrap, rerun `init --dir` with the same paths to retry. Non-interactive setup leaves user trust unchanged.

The installation directory keeps a copy of the public CA as `local-ca.crt`. Keep the Compose `caddy_data` volume across restarts. It holds the CA private key and belongs exclusively to Caddy. Anyone with that key could issue certificates trusted by your browser. Before permanently removing an installation or resetting that volume, remove the corresponding CA from the user store using the saved certificate to identify it. To deliberately reset local HTTPS, remove the old CA from your browser or OS store, then remove the saved `local-ca.crt` and rerun setup against the replacement volume. On Linux, the entry starts with `Tessera Local HTTPS` and ends in the first 16 hex digits of its SHA-256 fingerprint.

For non-interactive testing, `init --yes` reads `TESSERA_OWNER_PASSWORD` from its environment and uses `owner` as the account name. The password must have 12–1024 characters and no line breaks. Supply it through a protected environment, not a command-line argument or committed file. If startup fails after all setup files are created, rerunning `init` with the same workspace and installation paths resumes the installation; if the owner already exists, its password must match. To replace a forgotten password, rerun interactive setup with the same paths and `--reset-owner-password`. This signs out the owner’s existing sessions and preserves the project and database. Incomplete file creation is reported and requires inspection; existing files are not overwritten.

## Initialize from an application repository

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

Use `tessera open --print` to inspect the latest delivery link without launching a browser. `tessera open` checks the connection then opens Explore, using the last successful delivery if it was the most recent attempt. Use `tessera up` after a stop. The browser requires its own owner sign-in and certificate trust. `tessera disconnect` revokes the credential and leaves historical evidence available.

The CLI uses the repository connection first, then `TESSERA_INSTALLATION_DIR`, then the absolute path in `tessera/default-installation` under the operating system's user configuration directory, then `~/.tessera`. An explicit `--installation-dir` takes precedence. A setup with only `--dir` uses the original installation bootstrap. For unattended app setup, use `--yes` with the protected owner password, optional `--capture-content`, and optional `--project` and `--environment` values. Use IDs for existing targets and names for new ones.

## Inspect a local installation

Use `tessera status` to check service state and find the configured workbench URL. A ready result requires healthy PostgreSQL and a workbench response over HTTPS verified against the installation's pinned CA. This check does not establish browser trust. If Compose removed the one-shot migration container, migration is reported as unknown because there is no retained exit result.

Use `tessera doctor` to check setup files, Docker and Compose, the installation's application image, Compose configuration and observable service and port state. A stopped installation can pass its checks if the configuration is valid and its port is free. A failure or an unknown check includes guidance. Neither command starts services or changes installation files.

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
