# Staging package channels

Run `python3 scripts/package_channels.py v0.1.0-alpha.3 RELEASE_DIR NEW_OUTPUT_DIR`
after verifying release provenance. The checksum list and the five native launchers
must come from the same trusted release. The script checks the launcher bytes
against that list and stages packages locally. It never publishes.

The npm directories contain the wrapper and its exact-version optional dependencies.
Publish the platform packages before the wrapper, using the same explicit dist-tag
for all six. Reserve `latest` for stable releases. Verify ownership and the resolved
versions before advertising a public command. Run
`python3 -m unittest discover -s tests/harness -p test_package_channels.py`
on macOS or Linux with npm and npx to exercise a temporary loopback registry.

The generated `tessera.rb` uses GitHub release binaries for tap testing.
It cannot establish availability through `brew install tessera`.
For a future Homebrew core submission, use `homebrew-core/tessera.rb.in`
with a stable version without the leading v and the independently verified SHA-256
of the tagged **source archive**. Confirm eligibility and naming, build from source,
run the formula test and audit, then verify resolution after acceptance.
