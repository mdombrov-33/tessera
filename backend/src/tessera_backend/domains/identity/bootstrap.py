"""Run locally with a trusted database connection to initialize the shared owner."""

import getpass
import os

from sqlalchemy import create_engine

from tessera_backend.domains.identity.service import IdentityService


def main() -> None:
    url = os.environ.get("TESSERA_DATABASE_URL", "")
    if not url.startswith("postgresql://"):
        raise SystemExit("Set TESSERA_DATABASE_URL to a PostgreSQL URL")
    username = input("Owner account name: ").strip()
    password = getpass.getpass("Owner password: ")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords do not match")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        IdentityService(engine).bootstrap_shared_owner(username, password)
    finally:
        engine.dispose()
    print("Shared owner initialized.")


if __name__ == "__main__":
    main()
