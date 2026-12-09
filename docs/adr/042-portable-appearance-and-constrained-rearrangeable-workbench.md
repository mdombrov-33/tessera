# ADR 042: Portable appearance and constrained rearrangeable workbench

**Status:** Accepted (target architecture)

Context: users want a memorable default and Ghostty-like personal control over a dense working environment.

Alternatives: fixed layouts with skin switching only, fully arbitrary IDE docking/custom CSS.

Decision: validated themes and portable appearance preferences with installation/workspace/personal precedence; resizable and directly rearrangeable panels within supported regions, saved layouts, tabs and focus mode in an addressable web app.

Consequences: persist individual preferences separately from evaluation artifacts, support keyboard alternatives, restore defaults and responsive constraints, preserve navigational context, avoid executable theme content and arbitrary floating windows. No mandatory native desktop shell or extension marketplace. Dockview selected in [React/Vite workbench with adapted shadcn/ui](../architecture/frontend.md#reactvite-workbench-with-adapted-shadcnui); exact layout schema and feature sequencing deferred.
