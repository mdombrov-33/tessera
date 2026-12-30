#!/bin/sh
set -eu

revision=$1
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
printf '%s\n' "$run"
