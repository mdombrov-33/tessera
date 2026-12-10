# Tessera workbench

The workbench is an early implementation of the Paper shell. See [verification](../docs/development/verification.md#workbench-development) for setup, browser smoke, serving a build and API type generation. Personal identity opens its default scope; shared users can sign in and choose among project environments returned by the server. Environment-level restrictions are not yet implemented.

`src/app` owns router composition; `src/features` holds feature-specific behavior and UI; `src/components/layout` contains the shared shell; `src/components/ui` contains generated and adapted shadcn/ui primitives; and `src/api` contains generated API types. Styling and component conventions are documented in [frontend architecture](../docs/architecture/frontend.md#component-and-styling-conventions).
