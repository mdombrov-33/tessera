from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Metadata shared by the platform's persisted domain models."""
