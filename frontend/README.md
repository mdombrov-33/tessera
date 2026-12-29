# Tessera workbench

The workbench opens in Graphite. See [ADR 057](../docs/adr/057-one-identity-for-workbench-and-cli.md) for the shared browser and terminal design. See [verification](../docs/development/verification.md#workbench-development) for setup, browser smoke, serving a build and API type generation. Personal identity opens its default scope; shared users can sign in and choose among project environments returned by the server. Environment-level restrictions are not yet implemented.

`src/app` owns router composition; `src/features` holds feature-specific behavior and UI; `src/components/layout` contains the shared shell; `src/components/ui` contains generated and adapted shadcn/ui primitives; and `src/api` contains generated API types. Styling and component conventions are documented in [frontend architecture](../docs/architecture/frontend.md#component-and-styling-conventions).


## Using the workbench

Open Settings to preview Graphite, Paper, Obsidian or Industrial. System follows the OS light or dark preference using Paper or Graphite. Appearance, accent, motion and row density are stored in this browser. Reset appearance leaves the Explore layout intact.

Press Cmd+K or Ctrl+K to navigate, reopen recent selections or search loaded traces and studies. The palette uses the current scope's loaded data. Explore supports a trace ID prefix, an execution status and direct lookup. On desktop an unfiltered visit previews the first item. On mobile, choose an item from the list. Drag the divider or use Layout to resize, move or reset the trace pane.

Share a URL to reopen the same selection. A live trace can change. Use Create stable link for a capture. Analyze links to the versions selected for a cohort. Browser Back returns to that study. The sidebar remembers the last Explore and Analyze URLs within the current workbench session.

For fictional examples run `just demo-setup`, then `just demo-backend` and `just demo-frontend` in separate terminals. Open http://127.0.0.1:5174.
