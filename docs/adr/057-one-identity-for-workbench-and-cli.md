# ADR 057 — One identity for the workbench and CLI

**Status** Accepted as target design. This refines [ADR 041](041-domain-workspaces-with-editorial-instrumentation-identity.md) and replaces the Paper-first application default. [Portable preferences](042-portable-appearance-and-constrained-rearrangeable-workbench.md) and the [standalone CLI](052-standalone-go-cli.md) still apply.

## Context

A person can start Tessera in a terminal, open a browser to investigate a trace and return to the terminal to diagnose a connection. Today setup and investigation feel disconnected. The workbench spends space repeating the page title while the CLI can bury the relevant failure among successful checks. A user should be able to tell where they are, what Tessera observed and what they can do next across that whole journey.

## Decision

Keep Editorial Instrumentation. Borrow the hierarchy of a field notebook and the precision of a debugger. Put the subject of the work first, align its evidence so differences are easy to scan, and place the next action beside it. A small, flat mosaic identifies Tessera. A single restrained accent marks focus and selection. Outcomes always have words and remain distinct from selection.

Graphite is the default workbench appearance on a fresh installation. Paper is its light counterpart. Obsidian and Industrial offer cooler and warmer dark alternatives. Give people a visible way to change appearance and density without leaving their work. The terminal inherits the reader's background, type and color preferences. It carries the same hierarchy through alignment, weight, spacing and language.

Keep context stable. In the browser, switching workspaces preserves the shell and returning restores the investigation. In the terminal, interactive setup ends with a copyable record of what changed. Ordinary commands leave concise reports in scrollback. Each surface names the same destination and distinguishes what is running, what was verified and what remains unknown.

## Alternatives and trade-offs

A single fixed Paper palette gives marketing and product images a consistent appearance, but makes sustained dark use a secondary concern. Multiple themes cost more to review. Keep hierarchy and status meaning invariant across them.

A full-screen terminal workbench could mirror the browser closely. It would duplicate navigation and make simple checks awkward to pipe or revisit. Reserve guided interaction for actual decisions. Use the browser for spatial investigation and comparison.

## Consequences

Review whole journeys across surfaces, including failed and interrupted work. A change that looks polished in a screenshot can still fail if it loses a selection, hides a partial result or leaves someone guessing where to resume. The [identity guide](../design/identity.md), [workbench](../design/workbench.md) and [terminal journeys](../design/cli.md) describe how to apply this decision. Exact styling and tooling can evolve independently.
