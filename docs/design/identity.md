# Editorial Instrumentation

> Target specification. This describes intended behavior, not currently shipped functionality.

Visual identity, themes, customization and craftsmanship.

## Editorial Instrumentation

[ADR 057](../adr/057-one-identity-for-workbench-and-cli.md) establishes one identity for the [workbench](workbench.md) and [CLI](cli.md). The first thing someone sees should answer the question that brought them here. For a developer opening a failed trace, that is the failing operation. For someone restarting Tessera, it is whether the workbench can be reached.

## What carries across

| Purpose | Workbench | Terminal |
| --- | --- | --- |
| Orientation | Project and environment in a persistent header | Operation and relevant path or address on the first lines |
| Identity | A flat mosaic with one offset tile and a quiet wordmark | A small tile mark where supported, plain Tessera elsewhere |
| Emphasis | One active row, a visible focus outline and a narrow accent | A leading pointer and a bold label, legible in monochrome |
| Evidence | Aligned values, fine dividers, expandable detail | Aligned labels and values, wrapped guidance below the affected item |
| Progress | Retain the surrounding view while the affected pane updates | Name the current operation and leave its final result in scrollback |
| Recovery | Explain the problem beside the affected control and retain input | Say what changed, what stopped and which command safely resumes work |

Use the same nouns and verbs across both surfaces. An installation hosts the service. A workspace directory holds project files. A project and environment scope the evidence being viewed. A service can be ready while browser trust is unknown. A trace can finish successfully while its quality remains unassessed. Always name the dimension that a status describes.

## Appearance

| Theme | Character | Selection |
| --- | --- | --- |
| Graphite · default | Soft charcoal surfaces, pale type, fine graphite rules | Muted chartreuse |
| Paper | Warm off-white canvas, ink type, light neutral panes | Deep olive |
| Obsidian | Near-black surfaces, cool grey type | Pale periwinkle |
| Industrial | Green-black surfaces, warm grey type | Amber |

Keep the accent scarce. A selected failed trace must retain both its selection marker and its failure label. Reserve a separate visual treatment for keyboard focus. Check text, dividers, controls, charts and selected states in every theme. Preserve the terminal user's palette and let unstyled output carry the same information.

Use a compact sans serif for controls and headings, tabular numbers for comparisons, monospace for exact values, and occasional serif titles in longer study material. Keep icons optically consistent. Give traces, captures and cohorts distinct silhouettes based on a branching line, a fixed frame and a group of tiles. Use the Tessera Matrix only for real observations. Its cells must explain themselves on inspection.

The Paper reference illustrates how much evidence can fit when panels share alignment and dividers. Its example data and controls are illustrative.

![Tessera — approved Editorial Instrumentation direction](assets/paper-workbench.png)

## Curated defaults with portable customization

Provide carefully crafted built-in themes, configurable accent colors and validated theme tokens, typography preferences, compact/balanced/roomy density, resizable/collapsible/rearrangeable panes, named saved layouts, table column visibility/order, keyboard shortcut preferences, and workspace name/logo customization. Support import/export of portable appearance configuration (illustrative YAML; exact schema deferred), preview and reset. Installation defaults selected during `tessera init`, shared workspace defaults and personal overrides have explicit precedence; personal settings do not silently alter other users' preferences. Separate appearance/layout from evaluation configuration and resource revisions. Preserve semantic status meaning and accessibility across themes; validate imported tokens, never execute imported CSS or scripts. Initial priority: excellent built-in themes, practical density/layout controls and token foundation; full portability can be staged. Arbitrary CSS injection, custom frontend components and community marketplace are outside initial scope. No mandatory user customization to enjoy the default product.

## Deliberate product craftsmanship across surfaces

Carry Editorial Instrumentation through application, CLI, docs, GitHub repository and website: consistent terminology, visual tokens, mosaic mark and functional visual vocabulary. Prioritize responsive interactions, efficient large-data rendering, stable loading layouts, meaningful progress and cancellation, accessible keyboard navigation, contrast, screen-reader support and reduced-motion options. Provide actionable error messages, contextual empty states with practical next steps, optional guided setup and realistic isolated example projects. CLI should be polished but respect terminal color settings, plain/machine-readable modes and scripting. Use original modular illustrations instead of generic stock visuals; motion communicates state rather than decorating. Core principles: evidence before scores; workbench not dashboard; personal by design; methodological honesty; quiet craftsmanship. Establish design system and interaction foundations early, but defer decorative complexity, theme marketplace and elaborate marketing site until justified. Exact copy, typography, logo, responsiveness breakpoints and performance budgets remain open; release sequencing follows the [roadmap](../development/roadmap.md).
