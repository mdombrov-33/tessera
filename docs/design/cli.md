# Personal installation CLI interaction design

> Proposed design for review. The CLI and packaged installation do not yet exist. Names, sample paths and status values below illustrate the intended experience; they are not evidence of a running installation.

This document explores a personal installation experience for FND-005. The [visual reference](references.md#cli-setup-reference) sets the mood, not the content or order of these screens. A repository-local project scaffold and the installation are separate: one installation may serve multiple projects, and a project can connect to an existing installation. The current experimental `init` prepares files and starts an authenticated local installation, but browser trust and recovery are unfinished. The intended experience completes setup without requiring users to manage certificates separately. The planned installation remains usable with Docker Compose directly.

## Design principles

- **A calm instrument.** Use a clear title, one active task, restrained accent and quiet supporting text. Show the next useful action without decorative noise.
- **Honest state.** Distinguish selections, operations and observed service status. Do not show a completed migration, healthy service or ready URL without evidence.
- **Safe by default.** A personal installation is local-only. Explain what files will be created before writing; preserve existing files and data. Keep secrets out of examples and output.
- **Useful without the interface.** Keyboard navigation, narrow terminals, no-color use and non-interactive operation are first-class. A script should not need to parse a screen designed for a person.

## Visual language

For interactive setup, a compact header identifies the product and current activity. On a wide terminal, a step list provides orientation on the left and the active task occupies the larger right column. Completed, current and upcoming steps use distinct symbols and labels; accent color reinforces selection but carries no meaning alone. Use fine rules and aligned text instead of heavy boxes around every item. A footer names the keys that actually work on the current screen. On narrow terminals, stack the step label above the content; wrap text without clipping choices or hiding the active control. Detect terminal capabilities and respect its background and color preferences.

The mockups below show content and hierarchy, not exact alignment, glyphs, palette or final copy. They are not a commitment to a full-screen interface for ordinary commands.

## Initialization journey

The following is an early concept, not the current `init` command or a decision to put installation files in a project repository. The intended command will complete setup and start the application; the current implementation starts the app but does not yet finish browser setup. The proposed sequence is **Location → Settings → Review → Created**. Steps exist to organize real decisions, not to imitate the reference image.

### 1. Location

```text
Tessera  /  Set up a personal installation

  1  Location        Where should Tessera keep its installation files?
  2  Settings
  3  Review          Directory
                     > ./tessera-installation

                     Personal installations are available only on this computer.

                     Enter Continue    Ctrl+C Cancel
```

The sample location is illustrative; an installation location has not been selected. Repository-local project files default to `./tessera/` independently of the installation location. Resolve and display each destination before writing. Validate that the destination can be used, without revealing sensitive path contents. If a destination contains files that would conflict, stop and identify the conflicts. Offer a different location or cancellation; never silently overwrite files. Creating a new directory or using an existing non-conflicting directory is allowed only after review.

### 2. Settings

```text
Tessera  /  Set up a personal installation

  ✓  Location        Personal installation
  2  Settings
  3  Review          Local address    127.0.0.1:8080  [Edit]
                     Database         Managed by this installation
                     Storage          Persistent local volumes

                     These defaults can be changed in the installation settings.

                     Enter Continue    Backspace Back    Ctrl+C Cancel
```

Only ask for choices the first release actually supports. Present a local address as a proposed setting, with an editable port when implemented; do not ask for database or storage internals unless necessary. Explain where configuration lives on the review and completion screens. A sample address is illustrative and availability is not guaranteed by displaying it. Do not offer shared mode, provider configuration or fictitious presets in this slice.

### 3. Review and create

```text
Tessera  /  Review installation

  ✓  Location        Create a personal installation
  ✓  Settings
  3  Review          Directory       /example/tessera-installation
                     Local address   127.0.0.1:8080

                     Files to create
                       compose.yaml   Service configuration
                       .env.example   Documented example settings
                       .env           Local installation settings
                       .gitignore     Keep local settings out of Git
                       README         Start and troubleshooting guide

                     No services will be started yet.

                     Enter Create    Backspace Back    Ctrl+C Cancel
```

The exact generated files are subject to the implementation plan; the review must show the actual paths and operations rather than this illustrative list. A safe example file contains no real secret. Any generated local credentials must use an appropriate secure method and never be printed; ensure local sensitive settings are ignored by Git. Before writing, validate conflicts again. If a write fails, report what was created and how to recover; do not claim nothing changed unless that is true. Back returns to the preceding step with the user's selections intact. Cancel before creation writes nothing. No destructive replacement is included in the initial flow.

### 4. Created

```text
Tessera  /  Installation created

  ✓ Installation files created in /example/tessera-installation

  Next
    cd /example/tessera-installation
    tessera up

  Prefer Docker Compose? See the installation README.
```

Show a path and commands that match the actual installation and shell context. Do not state the application is ready at this point. Keep the final result in normal terminal scrollback so it can be copied.

## Start: `tessera up`

Starting is a separate operation. Report meaningful stages only when they occur: validate configuration and prerequisites, start the database, run the controlled migration, start the application, and check the observed application state. A progress indicator must not imply a successful stage before evidence is available. The final success message appears only after the defined readiness check succeeds.

```text
Tessera  /  Starting installation

  ✓ Configuration valid
  ✓ Database ready
  ✓ Migration completed
  ✓ Application ready

  Open  http://127.0.0.1:8080
```

If the command cannot establish readiness, report the last known state as starting, failed or unknown, as appropriate, and give the next useful diagnostic action. A migration failure stops startup and is reported as failure, not as a healthy application. Define interruption and cleanup behavior against the actual Compose implementation; never imply that interruption deletes persistent data. No secret values, connection strings with credentials or raw configuration are printed.

## Status: `tessera status`

Status reports what can be observed at the time of the check, without changing the installation. This example is illustrative; show only components the installation actually contains.

```text
Tessera  /  Installation status

  Application   Ready      http://127.0.0.1:8080
  Database      Ready
  Migration     Complete

  Checked just now
```

Use **ready** only when the relevant readiness signal supports it; a running container alone is not proof that the application is ready. Distinguish starting, stopped, failed and unknown, and explain unavailable evidence. Show a URL only when configured and safe to display. For non-interactive use, define a stable machine-readable representation and exit outcomes in the implementation contract; do not infer the entire installation is healthy from one service.

## Diagnostics: `tessera doctor`

Doctor checks prerequisites and configuration without creating an installation, modifying files, starting services or deleting data. Each check reports pass, fail or unknown with an actionable explanation; a skipped or unavailable check is never a pass. Avoid presenting diagnostics as a security certification.

```text
Tessera  /  Installation diagnostics

  ✓ Docker available
  ✓ Docker Compose available
  ✓ Installation configuration valid
  ! Local port unavailable

  Port 8080 is already in use.
  Change the configured port, then run tessera doctor again.
```

Provide similarly specific guidance for an unavailable Docker daemon, absent or invalid configuration and an installation that cannot be inspected. Report a migration failure when the installation exposes reliable evidence; otherwise say its state is unknown and point to an appropriate diagnostic path. Differentiate a definite failure from a check that could not run.

## Interaction and automation contract

| Situation | Intended behavior |
| --- | --- |
| Interactive terminal | Use keyboard navigation with visible focus. Indicate available keys, retain selections when going back, and handle cancellation without hiding completed effects. |
| Narrow terminal | Collapse the side-by-side setup into a single column; wrap text and keep every choice and error readable. |
| No color or limited terminal | Honor standard no-color preferences and terminal capability; retain symbols or words for all states. No animation is required to understand progress. |
| Non-interactive invocation | Never wait for a prompt. Use documented flags or explicit defaults; report missing required input with a nonzero exit and actionable message. |
| Plain and structured output | Keep human-readable text usable without ANSI decoration. Provide documented machine-readable status and diagnostics when implemented, with stable field meanings and exit outcomes; send command results to stdout and diagnostics to stderr. |
| Existing files | Detect conflicts before confirmation and recheck before creation. Do not overwrite. Explain partial effects if a later write fails. |
| Sensitive values | Do not echo credentials or print complete credential-bearing configuration. Restrict permissions for generated local secrets as supported by the platform. |

Detailed flag names, JSON schema, exit codes, exact file set and recovery for partial creation must be finalized with the implementation contract and tested before they are presented as shipped behavior.

## Review scenarios

Walk through these with a human reviewer before implementing the CLI:

1. Create a personal installation in a new directory, review the actual files and start it.
2. Navigate back, change a value and cancel before creating files.
3. Choose a location with conflicting files and recover without overwriting them.
4. Start with Docker unavailable, a port already in use or invalid configuration; identify the corrective action.
5. Encounter a migration failure and an application with unknown readiness; verify neither appears successful.
6. Inspect status and diagnostics in wide, narrow and no-color terminals, then use the equivalent non-interactive command.
7. Use the generated installation with Docker Compose directly and confirm the design does not imply the CLI is required.

This review validates the interaction design only. Go tests, real Compose and packaged-installation smoke, security verification and feature acceptance remain FND-005 implementation work.
