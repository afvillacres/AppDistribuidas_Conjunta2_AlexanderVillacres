"""Infraestructura de persistencia y manejo del ciclo de vida de sesiones."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Clase base de la que heredan todas las entidades persistentes."""


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def get_session() -> Generator[Session, None, None]:
    """Entrega una sesion por peticion y garantiza su cierre."""

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
