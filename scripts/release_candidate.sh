#!/bin/sh
set -eu

revision=$1
version=$2
run=$(sh scripts/verified_dev_run.sh "$revision")
artifacts=$(gh api "repos/{owner}/{repo}/actions/runs/$run/artifacts" \
    --jq '.artifacts[] | select(.expired == false) | .name')
for target in darwin-arm64 darwin-amd64 linux-arm64 linux-amd64 windows-amd64; do
    if ! printf '%s\n' "$artifacts" | grep -Fxq "tessera-$target"; then
        echo "Missing or expired $target build. Rerun dev checks for $revision." >&2
        exit 1
    fi
done
if ! grep -Fxq "      version: $version" .github/workflows/backend.yml; then
    echo "The requested version must match the dev build version." >&2
    exit 1
fi
printf '%s\n' "$run"
