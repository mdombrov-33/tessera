# Build and test the CLI

For a published installation follow the [personal CLI guide](../docs/reference/cli.md). Run these commands from the repository root.

## Test both Go modules

```sh
go test ./...
go test -C cli ./...
```

The root module is the download launcher. The `cli/` module owns the application wizard and workbench commands. A plain `go build -C cli` builds the Compose variant. To exercise local standalone changes, package the embedded runtime below.

## Build a standalone candidate

Use a fresh checkout with no existing `dist/personal-runtime` or `dist/personal`. Install the [toolchain](../docs/development/toolchain.md) and the native build prerequisites in the [personal workflow](../.github/workflows/personal.yml). The build downloads verified dependencies and compiles the database locally.

```sh
uv python install 3.14.10
(cd frontend && bun install --frozen-lockfile)
make personal VERSION=v0.1.0-alpha.3
```

The Make target builds and packages the executable in `dist/personal/` and runs its smoke test. On Windows use the Visual Studio developer shell and the equivalent Python commands in the workflow.

Run the executable from a disposable app directory with a fresh `--installation-dir` and unused port. Review the changes. The development build finishes interactive app `init` after verification with “Run tessera open to open the workbench.” Repeat init and check the same connection. Send a request, check `status` and `doctor`, then run `open --print` to inspect the scoped link. Run `open` to review trust, launch the browser and confirm Explore access. Skip trust once and retry before approving. Use `down` with the same installation. Record the platform and browser outcome separately from smoke results. See the [release policy](../docs/deployment/releases.md) for publication requirements.
