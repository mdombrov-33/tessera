# Tessera

An open-source, self-hosted evaluation and improvement workbench for LLM applications. Currently in development.

## Install Tessera

For macOS, Linux and Windows x64, follow the single install command on the [release page](https://github.com/mdombrov-33/tessera/releases) when a standalone build is available. Run `tessera init` in your project. The standalone executable supplies the runtime and database. See the [CLI guide](docs/reference/cli.md) for integration coverage.

### Compose and alpha.1

Start Docker with Compose. Choose the archive for your OS and CPU from [GitHub Releases](https://github.com/mdombrov-33/tessera/releases). The CLI downloads its matching Linux runtime automatically. On Apple silicon, use the following commands in a fresh directory with `gh` installed.

```sh
version=0.1.0-alpha.1
archive="tessera_${version}_darwin_arm64.tar.gz"
gh release download "v$version" --repo mdombrov-33/tessera --pattern "$archive" --pattern "tessera_${version}_checksums.txt"
grep -F "  $archive" "tessera_${version}_checksums.txt" | shasum -a 256 -c - &&
  tar -xzf "$archive" tessera &&
  mkdir -p ~/.local/bin &&
  install -m 755 tessera ~/.local/bin/tessera &&
  ~/.local/bin/tessera --version
```

On Linux use the corresponding `linux_amd64` or `linux_arm64` archive and `sha256sum -c`. On Windows verify the zip with `Get-FileHash` and put `tessera.exe` on your PATH. For macOS Intel choose `darwin_amd64`. Add ~/.local/bin to PATH if needed. If you already have Tessera, keep your existing installation and use a separate directory and port for a fresh test.

## Connect an app with alpha.1

Run `tessera init` in your app directory. Review the project and environment, choose whether to capture content, then run your app and make a request. Use `tessera open` to inspect it. Supported Bun projects use the generated preload. For Node use `tessera run -- node app.mjs`. Automatic capture covers non-streaming text chat requests via JavaScript fetch to OpenAI and OpenRouter. For tool calls, retrieval, other transports and providers, see the [CLI guide](docs/reference/cli.md).

## Build and publish

Use `make check` for local checks. From a clean checkout of a release tag, `make package VERSION=v0.1.0-alpha.1` builds and verifies the release files in `dist/release`. Use GoReleaser 2.20.5, Docker Buildx with both Linux architectures, Chrome, and the repository toolchain. Run `make release VERSION=v0.1.0-alpha.1` from a pushed PR branch with passing required checks to create and push a new tag. The Release workflow builds the tagged source, checks the archives and standalone installation, then publishes a GitHub prerelease. Use a new version for each release.
