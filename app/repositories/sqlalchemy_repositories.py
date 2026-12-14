"""Repositorios SQLAlchemy y unidad de trabajo.

Esta capa concentra las consultas y los bloqueos. El servicio de aplicacion no
conoce SQL ni detalles del motor, lo que facilita probarlo y explicar SOLID-D.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domain.interfaces import (
    OrderRepository,
    PaymentRepository,
    ProductRepository,
    UnitOfWork,
)
from app.models import Order, Payment, Product, StockMovement


class SqlAlchemyProductRepository(ProductRepository):
    def __init__(self, session: Session):
        self.session = session

    def get(self, product_id: int) -> Product | None:
        return self.session.get(Product, product_id)

    def get_by_sku(self, sku: str) -> Product | None:
        statement = select(Product).where(Product.sku == sku)
        return self.session.scalar(statement)

    def get_for_update(self, product_id: int) -> Product | None:
        """Bloquea la fila hasta el commit para evitar sobreventa concurrente."""

        statement = (
            select(Product)
            .where(Product.id == product_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        # populate_existing es esencial: si el producto ya estaba en el mapa de
        # identidad, se reemplazan sus atributos con la version leida despues
        # de obtener el bloqueo. Sin esto, una transaccion concurrente podria
        # decidir con un stock obsoleto.
        return self.session.scalar(statement)

    def list(self, active_only: bool = True) -> list[Product]:
        statement = select(Product).order_by(Product.id)
        if active_only:
            statement = statement.where(Product.active.is_(True))
        return list(self.session.scalars(statement))

    def add(self, product: Product) -> None:
        self.session.add(product)


class SqlAlchemyOrderRepository(OrderRepository):
    def __init__(self, session: Session):
        self.session = session

    def get(self, order_id: int, for_update: bool = False) -> Order | None:
        statement = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.payment))
            .where(Order.id == order_id)
        )
        if for_update:
            statement = statement.with_for_update()
        return self.session.scalar(statement)

    def list_all(self) -> list[Order]:
        statement = select(Order).order_by(Order.id.desc())
        return list(self.session.scalars(statement))

    def list_for_customer(self, customer_id: int) -> list[Order]:
        statement = (
            select(Order)
            .where(Order.customer_id == customer_id)
            .order_by(Order.id.desc())
        )
        return list(self.session.scalars(statement))

    def add(self, order: Order) -> None:
        self.session.add(order)


class SqlAlchemyPaymentRepository(PaymentRepository):
    def __init__(self, session: Session):
        self.session = session

    def get_by_order(self, order_id: int) -> Payment | None:
        statement = select(Payment).where(Payment.order_id == order_id)
        return self.session.scalar(statement)

    def add(self, payment: Payment) -> None:
        self.session.add(payment)


class SqlAlchemyUnitOfWork(UnitOfWork):
    """Implementacion transaccional de Unit of Work sobre una sesion."""

    def __init__(self, session_factory):
        self.session_factory = session_factory
        self.session: Session | None = None

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self.session_factory()
        self.products = SqlAlchemyProductRepository(self.session)
        self.orders = SqlAlchemyOrderRepository(self.session)
        self.payments = SqlAlchemyPaymentRepository(self.session)
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self.session is None:
            return
        if exc_type is not None:
            self.session.rollback()
        self.session.close()

    def commit(self) -> None:
        if self.session is None:
            raise RuntimeError("La unidad de trabajo no ha sido iniciada.")
        self.session.commit()

    def rollback(self) -> None:
        if self.session is not None:
            self.session.rollback()

    def add_stock_movement(self, movement: StockMovement) -> None:
        if self.session is None:
            raise RuntimeError("La unidad de trabajo no ha sido iniciada.")
        self.session.add(movement)
