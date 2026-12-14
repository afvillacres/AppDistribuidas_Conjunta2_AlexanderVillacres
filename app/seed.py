"""Inicializacion del esquema y datos academicos reproducibles."""

import logging
import time
from decimal import Decimal

from sqlalchemy.exc import OperationalError

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import Product, User
from app.security import get_user_by_email, hash_password

logger = logging.getLogger("distribu-stock.seed")


def create_schema_with_retry(max_attempts: int = 30) -> None:
    """Espera a PostgreSQL para que el arranque sea reproducible en Docker."""

    for attempt in range(1, max_attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError:
            if attempt == max_attempts:
                raise
            logger.info("Esperando a PostgreSQL (%s/%s)", attempt, max_attempts)
            time.sleep(2)


def seed_database() -> None:
    """Crea usuarios y productos solo cuando no existen previamente."""

    if not settings.seed_demo_data:
        return

    session = SessionLocal()
    try:
        demo_users = [
            ("admin@distribu.local", "Administrador Demo", "ADMIN", "Admin1234!"),
            (
                "cliente@distribu.local",
                "Cliente Demo",
                "CLIENTE",
                "Cliente1234!",
            ),
        ]
        for email, full_name, role, password in demo_users:
            if get_user_by_email(session, email) is None:
                session.add(
                    User(
                        email=email,
                        full_name=full_name,
                        role=role,
                        password_hash=hash_password(password),
                        active=True,
                    )
                )

        demo_products = [
            ("SKU-ARROZ", "Arroz premium 1 kg", Decimal("2.50"), 25),
            ("SKU-ACEITE", "Aceite vegetal 1 litro", Decimal("3.80"), 3),
            ("SKU-AZUCAR", "Azucar blanca 1 kg", Decimal("1.90"), 40),
            ("SKU-ULTIMO", "Producto de demostracion concurrente", Decimal("5.00"), 1),
        ]
        for sku, name, price, stock in demo_products:
            exists = session.query(Product).filter(Product.sku == sku).first()
            if exists is None:
                session.add(
                    Product(sku=sku, name=name, price=price, stock=stock)
                )

        session.commit()
        logger.info(
            "Datos academicos disponibles",
            extra={"event": "seed.completed", "users": len(demo_users)},
        )
    finally:
        session.close()


def initialize_database() -> None:
    create_schema_with_retry()
    seed_database()
