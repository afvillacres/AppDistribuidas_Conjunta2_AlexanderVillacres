"""Puntos de composicion de dependencias de FastAPI.

SOLID - D: las rutas reciben abstracciones y la construccion de objetos concretos
queda centralizada en este modulo.
"""

from collections.abc import Generator

from app.database import SessionLocal
from app.domain.interfaces import UnitOfWork
from app.repositories.sqlalchemy_repositories import SqlAlchemyUnitOfWork


def get_uow() -> Generator[UnitOfWork, None, None]:
    """Entrega una unidad de trabajo por operacion de negocio.

    El servicio abre y cierra la transaccion con un bloque ``with``. Asi se
    evita abrir dos sesiones anidadas para una misma peticion.
    """

    yield SqlAlchemyUnitOfWork(SessionLocal)
