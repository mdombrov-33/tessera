"""Emit a combined personal/shared API schema without opening a database connection."""

import json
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
print(json.dumps(personal))
