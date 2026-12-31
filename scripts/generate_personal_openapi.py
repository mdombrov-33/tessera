"""Emit a combined personal/shared API schema without opening a database connection."""

import json
import sys
from unittest.mock import MagicMock, patch

from tessera_backend.api.app import create_app

personal = create_app(identity_engine=MagicMock(), mode="personal").openapi()
with patch("tessera_backend.api.app.IdentityService.has_shared_owner", return_value=True):
    shared = create_app(
        identity_engine=MagicMock(), mode="shared", public_origin="https://example.test"
    ).openapi()
personal_me = personal["paths"]["/identity/me"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
shared_me = shared["paths"]["/identity/me"]["get"]["responses"]["200"]["content"]["application/json"]
shared_me["schema"] = {"anyOf": [personal_me, shared_me["schema"]]}
personal["paths"].update(shared["paths"])
personal.setdefault("components", {}).setdefault("schemas", {}).update(
    shared.get("components", {}).get("schemas", {})
)
if sys.argv[1:] == ["--cli"]:
    # The Go generator consumes OpenAPI 3.0. Only the CLI's identity endpoints
    # are needed, and their schemas do not use 3.1-only numeric constraints.
    paths = personal["paths"]
    operations = {"signIn", "signOut", "listProjects", "connectApplication", "revokeCredential", "checkConnection"}
    selected = {}
    found = set()
    for path, item in paths.items():
        for method, operation in item.items():
            if not isinstance(operation, dict) or operation.get("operationId") not in operations:
                continue
            selected.setdefault(path, {})[method] = operation
            found.add(operation["operationId"])
    if missing := operations - found:
        raise SystemExit(f"Missing CLI operations: {', '.join(sorted(missing))}")
    personal["paths"] = selected
    schemas = personal["components"]["schemas"]
    required = set()
    def references(value):
        if isinstance(value, dict):
            if "$ref" in value:
                name = value["$ref"].split("/")[-1]
                if name not in required:
                    required.add(name)
                    references(schemas[name])
            for child in value.values():
                references(child)
        elif isinstance(value, list):
            for child in value:
                references(child)

    references(personal["paths"])
    personal["components"]["schemas"] = {k: v for k, v in schemas.items() if k in required}
    personal["openapi"] = "3.0.3"
print(json.dumps(personal))
