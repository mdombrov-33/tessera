# Tessera CLI

From the repository root, build the current development image and start setup:

```sh
docker build -t tessera:local .
go run -C cli . init --dir "$PWD/tessera"
```

Choose a workspace directory and owner password. The installer starts the authenticated workbench and asks whether to add the local HTTPS CA to your browser's trust store. Open the URL printed by setup and sign in as `owner`.

The workspace defaults to `./tessera`. Private installation files default to `~/.tessera`. Use `--dir`, `--installation-dir`, and `--port` to override these defaults. Run `init` with the same paths and owner password to resume. If you forgot the password, add `--reset-owner-password` and confirm the reset in the terminal. See the [CLI reference](../docs/reference/cli.md) for platform trust requirements and unattended setup.

After setup, check the installation from the repository root:

```sh
go run -C cli . status
go run -C cli . doctor
```

Use `go run -C cli . up` to restart a completed installation without entering your password again. Add `--installation-dir /path/to/installation` if you used a custom location. Both commands accept `--json`. See the [CLI reference](../docs/reference/cli.md#inspect-a-local-installation) for results and exit codes.

Run the CLI tests with `just check-cli` from the repository root.
