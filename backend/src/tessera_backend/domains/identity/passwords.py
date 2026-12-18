"""Shared password policy and verification for account workflows."""

from pwdlib import PasswordHash

from tessera_backend.domains.identity.errors import InvalidAccount

_passwords = PasswordHash.recommended()
_dummy_hash = _passwords.hash("not an account password")


def normalize_username(username: str) -> str:
    return username.strip().lower()


def validate_credentials(username: str, password: str) -> None:
    if not username or "\x00" in username or len(username) > 255 or not 12 <= len(password) <= 1024:
        raise InvalidAccount("invalid account credentials")


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    valid = _passwords.verify(password, password_hash if password_hash else _dummy_hash)
    return password_hash is not None and valid
