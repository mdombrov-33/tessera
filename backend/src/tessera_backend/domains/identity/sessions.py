"""Account authentication, rate limiting and session lifecycle."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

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
    def __init__(self, engine: Engine) -> None:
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

    def login(
        self, username: str, password: str, peer: str, previous_token: str = ""
    ) -> tuple[str, str] | None:
        if not self.allow_auth_attempt(peer):
            return None
        if "\x00" in username or len(username) > 255 or len(password) > 1024:
            return None
        with Session(self._engine) as session, session.begin():
            # Password reset and session creation serialize on the same account.
            account = IdentityRepository(session).account(normalize_username(username), lock=True)
            valid = verify_password(password, account.password_hash if account else None)
            if account is None or not valid:
                return None
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(32)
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
