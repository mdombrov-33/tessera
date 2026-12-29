# Personal installation CLI interaction design

> Target experience under [ADR 057](../adr/057-one-identity-for-workbench-and-cli.md). The examples are design sketches. See the [CLI reference](../reference/cli.md) for current behavior and the [visual reference](references.md#cli-setup-reference) for composition.

A person setting up Tessera needs to know where files will go, what permission they are granting and when they can open the workbench. A returning operator usually wants one answer quickly. Give setup a guided conversation and routine commands a short, durable report. Use the [same language and hierarchy](identity.md) in both.

## Design principles

- **A calm instrument.** Use a clear title, one active task, restrained accent and quiet supporting text. Show the next useful action without decorative noise.
- **Honest state.** Distinguish selections, operations and observed service status. Do not show a completed migration, healthy service or ready URL without evidence.
- **Safe by default.** A personal installation is local-only. Explain what files will be created before writing; preserve existing files and data. Keep secrets out of examples and output.
- **Useful without the interface.** Keyboard navigation, narrow terminals, no-color use and non-interactive operation are first-class. A script should not need to parse a screen designed for a person.

## Visual language

For interactive setup, a compact header identifies the product and current activity. On a wide terminal, a step list provides orientation on the left and the active task occupies the larger right column. Completed, current and upcoming steps use distinct symbols and labels; accent color reinforces selection but carries no meaning alone. Use fine rules and aligned text instead of heavy boxes around every item. A footer names the keys that actually work on the current screen. On narrow terminals, stack the step label above the content; wrap text without clipping choices or hiding the active control. Detect terminal capabilities and respect its background and color preferences.

The mockups below show content and hierarchy, not exact alignment, glyphs, palette or final copy. They are not a commitment to a full-screen interface for ordinary commands.

## Initialization journey

### Choose a location and owner

Start with the workspace directory. Keep the private installation location visible and explain the difference. A workspace can connect to an existing installation. Identify conflicts before requesting credentials. On resume, name the installation being resumed and ask for the existing password. Treat an explicit password reset as a separate decision that signs out existing owner sessions.

### Review before writing

On a wide terminal, keep the current decision beside a compact record of the choices so far. Use the same alignment as the workbench inspector. A narrow terminal can drop the left column and keep the heading and values.

```text
Tessera   /   Local setup                              Step 3 of 3
──────────────────────────────────────────────────────────────────
  Location    done       Create workspace and start Tessera?
  Owner       done
> Review                 Workspace       ./tessera
                         Private files   ~/.tessera
                         Local address   https://localhost:8443
                         Owner           owner

                         Create project files, prepare the database
                         and start the local workbench.

                         [ Create and start ]    Cancel

Enter  Confirm          Back  Edit choices          Esc  Cancel
```

The address is proposed until checked. Let the user inspect the files to be created. Going back retains safe values. Cancellation before writing leaves files untouched. After writing begins, identify completed changes and give a safe recovery step.

### Start and decide about browser trust

Replace the choice list with observed milestones. Show the current operation while it runs. Avoid a percentage when duration is unknown. If migration fails, stop there and explain where to resume. When HTTPS responds, ask separately about adding the installation's certificate authority. Name the actual trust store and explain that it will accept certificates signed by this authority. Give Trust and Skip equal visibility. Explain any separate operating system prompt.

### Hand off to the workbench

Leave a summary outside the interactive screen. For a successful start with trust skipped, the user should see something like this.

```text
Tessera   /   Local installation

Workbench       Ready     https://localhost:8443
Browser trust   Skipped   Your browser may warn about this address.
Workspace                 ./tessera

To revisit trust, run tessera init again with the same paths.
Sign in as owner once your browser trusts the local address.
```

Use the actual paths and shell-safe retry command for custom locations. Keep passwords out of scrollback. If trust was installed, say which store changed without claiming that every browser accepts it. In the browser, show the same installation identity at sign-in. After sign-in, let a new owner start collecting evidence and a returning owner resume work. Never repeat completed setup questions in the browser.

## Start: `tessera up`

For a completed installation, show the installation path, active startup operation and verified destination. Skip the setup wizard. If startup stops, distinguish a missing volume from a service still starting. Keep recovery guidance visible after the command exits. Never advise creating a fresh installation over missing data.

## Status: `tessera status`

Lead with the answer to “Can I reach the workbench?” Include the path and Compose project so someone with two installations can identify the right one. A running container alone cannot establish readiness.

```text
Tessera   /   Workbench ready
https://localhost:8443

Installation    ~/.tessera
Compose project tessera-local
Database        Healthy
HTTPS           Verified against installation CA
Migration       Unknown   No retained exit result
```

Keep unknown history visible even when the live service is reachable. For a missing installation, lead with the path that was checked and offer a choice between selecting an existing directory and starting setup.

## Diagnostics: `tessera doctor`

Lead with the issue the user can act on. Keep the remaining checks visible as supporting evidence. A stopped installation may pass diagnostics. A check that could not run remains unknown.

```text
Tessera   /   Installation diagnostics
~/.tessera

Fail      Docker daemon    No response
          Start Docker or check the active Docker context.
          Run tessera doctor again.

Unknown   Services         Docker is unavailable
Pass      Docker CLI
Pass      Compose
```

Report only checks actually made or explicitly identified as unavailable. Keep the same result meanings in human and machine output. A failed check should be understandable in a pasted transcript with all styling removed.

## Interaction and automation contract

| Situation | Intended behavior |
| --- | --- |
| Interactive terminal | Use keyboard navigation with visible focus. Indicate available keys, retain selections when going back, and handle cancellation without hiding completed effects. |
| Narrow terminal | Collapse the side-by-side setup into a single column; wrap text and keep every choice and error readable. |
| No color or limited terminal | Honor standard no-color preferences and terminal capability; retain symbols or words for all states. No animation is required to understand progress. |
| Non-interactive invocation | Never wait for a prompt. Use documented flags or explicit defaults; report missing required input with a nonzero exit and actionable message. |
| Plain and structured output | Keep human-readable text usable without ANSI decoration. Keep JSON free of prompts, progress and styling. Send reports to stdout and invocation errors to stderr. Preserve documented exit outcomes. |
| Existing files | Detect conflicts before confirmation and recheck before creation. Do not overwrite. Explain partial effects if a later write fails. |
| Sensitive values | Do not echo credentials or print complete credential-bearing configuration. Restrict permissions for generated local secrets as supported by the platform. |

## Review scenarios

Review the following journeys across the terminal and browser.

1. Create a personal installation in a new directory, review the actual files and start it.
2. Navigate back, change a value and cancel before creating files.
3. Choose a location with conflicting files and recover without overwriting them.
4. Start with Docker unavailable, a port already in use or invalid configuration; identify the corrective action.
5. Encounter a migration failure and an application with unknown readiness; verify neither appears successful.
6. Inspect status and diagnostics in wide, narrow and no-color terminals, then use the equivalent non-interactive command.
7. Use the generated installation with Docker Compose directly and confirm the design does not imply the CLI is required.
8. Skip browser trust, confirm that the report distinguishes readiness from trust, resume setup, then open the workbench and identify the active project and environment.
