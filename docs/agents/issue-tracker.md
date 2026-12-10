# Issue tracker: GitHub

Track issues and specs in GitHub Issues for `mdombrov-33/tessera`.
Use the `gh` CLI from this repository.

## Conventions

- Create: `gh issue create --title "..." --body-file <file>`.
- Read: `gh issue view <number> --json number,title,body,labels,comments`.
- List: `gh issue list --state open`; use label and state filters as needed.
- Comment: `gh issue comment <number> --body "..."`.
- Label: `gh issue edit <number> --add-label "..."` or `--remove-label "..."`.
- Close: explain the resolution in a comment, then run `gh issue close <number>`.
- Link implementation and promotion pull requests to the issue; follow the
  [branch and promotion workflow](../development/workflow.md#branches-pull-requests-and-promotion)
  for when to close it.
- Use GitHub sub-issues and issue dependencies where available. Otherwise,
  record `Part of #<parent>` and `Blocked by: #<number>` in the issue body.
- Check the target with `gh repo view --json nameWithOwner` before creating
  issues; file issues only in the intended repository.

## Pull requests as a triage surface

**PRs as a request surface: no.**

## Skill operations

- “Publish to the issue tracker” means create a GitHub issue.
- “Fetch the relevant ticket” means read the GitHub issue.
- For wayfinding, use a `wayfinder:map` issue and linked child issues; apply
  `wayfinder:<type>` labels and track blockers using issue dependencies.
