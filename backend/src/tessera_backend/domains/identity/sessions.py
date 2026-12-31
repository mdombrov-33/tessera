"""Account authentication, rate limiting and session lifecycle."""

import hashlib
import secrets
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.identity.contracts import SessionIdentity
from tessera_backend.domains.identity.errors import InvalidAccount
from tessera_backend.domains.identity.passwords import (
    hash_password,
    normalize_username,
    verify_password,
)
from tessera_backend.domains.identity.repository import IdentityRepository, SessionRepository


class SessionService:
    def __init__(self, engine: Engine, local_grants: Path | None = None) -> None:
        self._local_grants = local_grants
        self._engine = engine

    def reset_local_owner_password(self, username: str, password: str) -> None:
        if not 12 <= len(password) <= 1024 or "\r" in password or "\n" in password:
            raise InvalidAccount("invalid owner password")
        password_hash = hash_password(password)
        with Session(self._engine) as session, session.begin():
            repo = IdentityRepository(session)
            installation = repo.installation()
            account = repo.account(normalize_username(username), lock=True)
            if installation is None or account is None or account.actor_id != installation.actor_id:
                raise InvalidAccount("local owner account does not exist")
            account.password_hash = password_hash
            SessionRepository(session).delete_actor_sessions(account.actor_id)

    def authenticate(self, username: str, password: str) -> str | None:
        if "\x00" in username or len(username) > 255 or len(password) > 1024:
            return None
        with Session(self._engine) as session:
            account = IdentityRepository(session).account(normalize_username(username))
            valid = verify_password(password, account.password_hash if account else None)
            return account.actor_id if account and valid else None

    def allow_auth_attempt(self, peer: str) -> bool:
        key = hashlib.sha256(peer.encode()).hexdigest()
        now = datetime.now(UTC)
        with Session(self._engine) as session, session.begin():
            throttle = SessionRepository(session).throttle_for_update(
                key, now + timedelta(minutes=1)
            )
            if throttle.reset_at <= now:
                throttle.attempts = 0
                throttle.reset_at = now + timedelta(minutes=1)
            if throttle.attempts >= 5:
                return False
            throttle.attempts += 1
            return True

    def _consume_local_grant(self, secret: str, csrf: str) -> bool:
        # Only the local supervisor enables grants. The CLI creates a private,
        # file named for the digest. Only one unlink can succeed.
        if self._local_grants is None or len(secret) != 64:
            return False
        grant = self._local_grants / hashlib.sha256(secret.encode()).hexdigest()
        try:
            issued = grant.stat().st_mtime
            scope = grant.read_bytes()
            grant.unlink()
        except FileNotFoundError:
            return False
        if not 0 <= time.time() - issued < 90:
            return False
        if scope:
            # Bind the requested destination to this login, independently of
            # other tabs and grants. Ordinary CLI logins have no destination.
            pending = self._local_grants / (hashlib.sha256(csrf.encode()).hexdigest() + ".pending")
            with pending.open("xb") as output:
                output.write(grant.name.encode() + b"/" + scope)
        return True

    def confirm_explore(
        self, csrf: str, attempt: str, project_id: str, environment_id: str
    ) -> bool:
        if self._local_grants is None:
            return False
        pending = self._local_grants / (hashlib.sha256(csrf.encode()).hexdigest() + ".pending")
        try:
            if not 0 <= time.time() - pending.stat().st_mtime < 90:
                return False
            if pending.read_bytes() != f"{attempt}/{project_id}/{environment_id}".encode():
                return False
            pending.rename(self._local_grants / f"{attempt}.confirmed")
            return True
        except FileNotFoundError:
            return False

    def login(
        self, username: str, password: str, peer: str, previous_token: str = ""
    ) -> tuple[str, str] | None:
        local = self._local_grants is not None and username == "tessera-local"
        # A high-entropy, one-use capability has no password to guess. Keep
        # normal password throttling independent of local CLI invocations.
        if not local and not self.allow_auth_attempt(peer):
            return None
        if "\x00" in username or len(username) > 255 or len(password) > 1024:
            return None
        with Session(self._engine) as session, session.begin():
            # Password reset and session creation serialize on the same account.
            identity = IdentityRepository(session)
            csrf = secrets.token_urlsafe(32)
            if local:
                if not self._consume_local_grant(password, csrf):
                    return None
                installation = identity.installation()
                account = identity.account("owner", lock=True)
                if not installation or not account or account.actor_id != installation.actor_id:
                    return None
            else:
                account = identity.account(normalize_username(username), lock=True)
                if not verify_password(password, account.password_hash if account else None):
                    return None
            if account is None:
                return None
            token = secrets.token_urlsafe(32)
            repo = SessionRepository(session)
            repo.add_session(
                hashlib.sha256(token.encode()).hexdigest(),
                account.actor_id,
                csrf,
                datetime.now(UTC) + timedelta(hours=8),
            )
            if previous_token:
                repo.delete_session(hashlib.sha256(previous_token.encode()).hexdigest())
            return token, csrf

    def session_identity(self, token: str) -> SessionIdentity | None:
        if not token or len(token) > 256:
            return None
        with Session(self._engine) as session:
            record = SessionRepository(session).get_session(
                hashlib.sha256(token.encode()).hexdigest()
            )
            if record is None or record.expires_at <= datetime.now(UTC):
                return None
            return SessionIdentity(record.actor_id, record.csrf_token)

    def logout(self, token: str) -> None:
        with Session(self._engine) as session, session.begin():
            SessionRepository(session).delete_session(hashlib.sha256(token.encode()).hexdigest())
