# Tessera workbench

The workbench opens in Graphite. See [ADR 057](../docs/adr/057-one-identity-for-workbench-and-cli.md) for the shared browser and terminal design. See [verification](../docs/development/verification.md#workbench-development) for setup, browser smoke, serving a build and API type generation. Personal identity opens its default scope; shared users can sign in and choose among project environments returned by the server. Environment-level restrictions are not yet implemented.

`src/app` owns router composition; `src/features` holds feature-specific behavior and UI; `src/components/layout` contains the shared shell; `src/components/ui` contains generated and adapted shadcn/ui primitives; and `src/api` contains generated API types. Styling and component conventions are documented in [frontend architecture](../docs/architecture/frontend.md#component-and-styling-conventions).


## Using the workbench

Open Settings to preview Graphite, Paper, Obsidian or Industrial. System follows the OS light or dark preference using Paper or Graphite. Appearance, accent, motion and row density are stored in this browser. Reset appearance leaves the Explore layout intact.

Press Cmd+K or Ctrl+K to navigate, reopen recent selections or search loaded traces and studies. The palette uses the current scope's loaded data. Explore supports a trace ID prefix, an execution status and direct lookup. On desktop an unfiltered visit previews the first item. On mobile, choose an item from the list. Drag the divider or use Layout to resize, move or reset the trace pane.

Share a URL to reopen the same selection. A live trace can change. Use Create stable link for a capture. Analyze links to the versions selected for a cohort. Browser Back returns to that study. The sidebar remembers the last Explore and Analyze URLs within the current workbench session.

For fictional examples run `just demo-setup`, then `just demo-backend` and `just demo-frontend` in separate terminals. Open http://127.0.0.1:5174. In Explore, compare Carrier lookup and Write customer reply on the first two traces. The demo uses fictional records and deterministic responses. The Delivery promises study opens the same captured operations in Analyze. With the demo backend running, send a new fictional order through HTTP using `backend/.venv/bin/python scripts/seed_demo.py --order NL-8102 on-time` or substitute `delayed` for `on-time`. Refresh Explore and select the printed trace ID.

## Investigate an execution outcome

In Analyze, open a study and choose **New cohort → Target by outcome**. Pick an execution outcome such as Failed and optionally narrow it by session ID or trace ID prefix. This captures all 1–100 matching retained traces in the current environment at creation. Empty and larger results save nothing. Narrow a large result or use Random sample. Execution outcomes describe what ran, not evaluation verdicts. Targeted cohorts are for discovery and do not establish population rates.

## Sample across outcomes

Choose **New cohort → Stratified by outcome** to include rare execution outcomes. Set a maximum of 1–20 per group. Tessera samples uniformly without replacement within each observed outcome after applying session and trace prefix filters. The five possible outcomes allow up to 100 traces total.

For example, with 2 failures, 40 successes and a limit of 5, the cohort contains both failures and 5 randomly chosen successes. **Selection details** shows the original counts and each trace’s chance of inclusion within its group (100% and 12.5%). The resulting 2 failures in 7 selected traces do not estimate the failure rate. Subsequent manual additions leave those figures unchanged.
