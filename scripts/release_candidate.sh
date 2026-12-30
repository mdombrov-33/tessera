#!/bin/sh
set -eu

revision=$1
version=$2
run=$(gh api --method GET 'repos/{owner}/{repo}/actions/workflows/backend.yml/runs' \
    -f branch=dev -f event=push -f status=success -f head_sha="$revision" \
    --jq '.workflow_runs[0].id // empty')
if [ -z "$run" ]; then
    state=$(gh api --method GET 'repos/{owner}/{repo}/actions/workflows/backend.yml/runs' \
        -f branch=dev -f event=push -f head_sha="$revision" \
        --jq '.workflow_runs[0] | .conclusion // .status // "missing"')
    case "$state" in
        queued|waiting|pending|requested|in_progress)
            echo "Dev checks for $revision are $state. Wait for runners before tagging." >&2 ;;
        *)
            echo "Dev checks for $revision: $state. Inspect and rerun unsuccessful jobs." >&2 ;;
    esac
    exit 1
fi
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
