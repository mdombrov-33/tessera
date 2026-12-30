# ADR 055: Permissive release distribution

**Status:** Accepted (target architecture)

Apache-2.0 with explicit patent terms supports commercial and community adoption. Distribute the personal CLI through Go only, with pinned runtime assets on GitHub Releases. GHCR targets platform images and PyPI and npm target SDKs. Require verification before publication. Cloud services remain optional. Proprietary derivatives are permitted subject to the license.
