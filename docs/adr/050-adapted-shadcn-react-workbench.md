# ADR 050: Adapted shadcn React workbench

**Status:** Accepted (target architecture)

Context: memorable editorial identity and interactive layouts matter, but a custom component framework and Storybook would add unnecessary maintenance.

Alternatives: Next.js, Svelte, bespoke component system.

Decision: React/Vite/TanStack with Dockview and shadcn/ui + Tailwind v4 tailored to selected visual reference.

Consequences: preserve identity with tokens/typography/layout and meaningful custom domain visualizations, add specialist libraries only when needed, no Storybook or mandatory Node server, clear state ownership. Validate docking and visual accessibility; exact fonts/logo pending.
