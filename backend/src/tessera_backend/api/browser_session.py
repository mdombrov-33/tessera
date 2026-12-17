"""Resolve the actor and enforce CSRF for browser requests."""

import secrets
from typing import Literal

from fastapi import HTTPException, Request

from tessera_backend.domains.identity.service import IdentityService

SESSION_COOKIE = "__Host-tessera_session"


class BrowserSession:
    def __init__(self, identity: IdentityService, mode: Literal["personal", "shared"]) -> None:
        self.identity = identity
        self.mode = mode

    def current(self, request: Request) -> tuple[str, str]:
        session = self.identity.session_identity(request.cookies.get(SESSION_COOKIE, ""))
        if session is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return session

    def actor(self, request: Request) -> str:
        if self.mode == "personal":
            return self.identity.personal_owner().actor_id
        return self.current(request)[0]

    def require_csrf(self, request: Request) -> str:
        if self.mode == "personal":
            return self.identity.personal_owner().actor_id
        actor_id, csrf = self.current(request)
        if not secrets.compare_digest(request.headers.get("X-CSRF-Token", ""), csrf):
            raise HTTPException(status_code=403, detail="Invalid CSRF token")
        return actor_id
