"""Resolve the actor and enforce CSRF for browser requests."""

import secrets
from typing import Literal

from fastapi import HTTPException, Request

from tessera_backend.domains.identity.contracts import SessionIdentity
from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.domains.identity.sessions import SessionService

SESSION_COOKIE = "__Host-tessera_session"


class BrowserSession:
    def __init__(
        self,
        identity: IdentityService,
        sessions: SessionService,
        mode: Literal["personal", "shared"],
    ) -> None:
        self.identity = identity
        self.sessions = sessions
        self.mode = mode

    def current(self, request: Request) -> SessionIdentity:
        session = self.sessions.session_identity(request.cookies.get(SESSION_COOKIE, ""))
        if session is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return session

    def actor(self, request: Request) -> str:
        if self.mode == "personal":
            return self.identity.personal_owner().actor_id
        return self.current(request).actor_id

    def require_csrf(self, request: Request) -> str:
        if self.mode == "personal":
            return self.identity.personal_owner().actor_id
        session = self.current(request)
        supplied = request.headers.getlist("X-CSRF-Token")
        if len(supplied) != 1 or not secrets.compare_digest(
            supplied[0].encode(), session.csrf_token.encode()
        ):
            raise HTTPException(status_code=403, detail="Invalid CSRF token")
        return session.actor_id
