# ADR 044: Persistent actor identities and scoped authority

**Status:** Accepted (target architecture)

Context: low-friction self-hosting must coexist with trustworthy collaborative labels and restricted production access.

Alternatives: mandatory interactive authentication everywhere, externally delegated-only identity, coarse or completely customizable roles.

Decision: same persistent actor model across loopback-only personal and authenticated shared profiles; scoped built-in roles and service permissions, independent criterion/domain review authority.

Consequences: preserve attribution during secure migration, enforce blindness and resource isolation server-side, distinguish machine/AI/human authors, prevent reviewer aliases from masquerading as independence. External identity provider is optional; auth foundations selected in [FastAPI and integrated native authentication](../security/identity.md#fastapi-and-integrated-native-authentication), exact role matrix and session lifecycle deferred.
