"""Run locally with a trusted database connection to initialize the shared owner."""

import argparse
import getpass

from sqlalchemy import create_engine

from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.domains.identity.sessions import SessionService
from tessera_backend.settings import database_settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset-password", action="store_true")
    args = parser.parse_args()
    secret = database_settings().database_url
    url = secret.get_secret_value() if secret else ""
    if not url.startswith("postgresql://"):
        raise SystemExit("Set TESSERA_DATABASE_URL to a PostgreSQL URL")
    username = input("Owner account name: ").strip()
    password = getpass.getpass("Owner password: ")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords do not match")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        identity = IdentityService(engine)
        if args.reset_password:
            SessionService(engine).reset_local_owner_password(username, password)
        else:
            identity.bootstrap_shared_owner(username, password)
    finally:
        engine.dispose()
    print("Owner password reset." if args.reset_password else "Shared owner initialized.")


if __name__ == "__main__":
    main()
