# Visual references

The following generated conceptual mockups are design references, not screenshots of an implemented product. Example data, model names, metrics, labels and UI artifacts are fictional. The Paper concept guides the light theme, information density and pane relationships. [ADR 057](../adr/057-one-identity-for-workbench-and-cli.md) sets Graphite as the workbench default; the CLI reference informs terminal presentation. Final typography, icon/mark geometry and accessibility-tested color combinations remain open.

## Approved direction: Paper workbench

![Paper workbench](assets/paper-workbench.png)

## CLI setup reference

![Conceptual terminal setup interface](assets/cli-setup-reference.png)

This reference suggests a composed, editorial terminal interface: a quiet title and short introduction, a compact progression on the left, and a larger focused decision area on the right. Warm neutral text on a dark terminal surface, fine rules, generous alignment and a restrained chartreuse selection accent connect it to Tessera's identity. Selected, completed and upcoming steps are distinguishable by shape and text as well as color. A small footer can explain the keys available at the current step.

Use the image for mood, hierarchy and interaction cues, not for its fictional product description, option names, version, step order or exact wording. A setup screen should only show real choices and progress; it must not suggest that initialization or migrations are running while the user is still making a selection. The exact workflow and visual details remain to be designed and validated before CLI implementation.

Adapt to the user's terminal rather than assuming a fixed dark background or a wide window. Support a compact single-column layout, keyboard operation, readable contrast, non-color state indicators, terminal color preferences and a plain, non-interactive mode suitable for scripts. Ordinary command output should remain useful without the interactive presentation.

See [identity](identity.md), [workbench](workbench.md), [visualizations](visualizations.md) and [frontend architecture](../architecture/frontend.md).
