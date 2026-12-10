# Tessera CLI

From the repository root, build the current development image and start setup:

```sh
docker build -t tessera:local .
go run -C cli . init --dir "$PWD/tessera"
```

Choose a workspace directory and owner password. The installer starts the authenticated workbench and asks whether to add the local HTTPS CA to your browser's trust store. Open the URL printed by setup and sign in as `owner`.

The workspace defaults to `./tessera`. Private installation files default to `~/.tessera`. Use `--dir`, `--installation-dir`, and `--port` to override these defaults. Run `init` with the same paths and owner password to resume. If you forgot the password, add `--reset-owner-password` and confirm the reset in the terminal. See the [CLI reference](../docs/reference/cli.md) for platform trust requirements and unattended setup.

Run the CLI tests with `just check-cli` from the repository root.
