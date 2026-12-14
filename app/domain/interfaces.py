"""Interfaces pequenas del dominio.

SOLID - I: cada interfaz expone solo las operaciones que su consumidor necesita.
SOLID - D: los servicios de aplicacion dependen de estas abstracciones, no de
implementaciones concretas de SQLAlchemy.
"""

from abc import ABC, abstractmethod
from decimal import Decimal

from app.models import Order, Payment, Product, StockMovement


class ProductRepository(ABC):
    @abstractmethod
    def get(self, product_id: int) -> Product | None:
        pass

    @abstractmethod
    def get_by_sku(self, sku: str) -> Product | None:
        pass

    @abstractmethod
    def get_for_update(self, product_id: int) -> Product | None:
        pass

    @abstractmethod
    def list(self, active_only: bool = True) -> list[Product]:
        pass

    @abstractmethod
    def add(self, product: Product) -> None:
        pass


class OrderRepository(ABC):
    @abstractmethod
    def get(self, order_id: int, for_update: bool = False) -> Order | None:
        pass

    @abstractmethod
    def list_all(self) -> list[Order]:
        pass

    @abstractmethod
    def list_for_customer(self, customer_id: int) -> list[Order]:
        pass

    @abstractmethod
    def add(self, order: Order) -> None:
        pass


class PaymentRepository(ABC):
    @abstractmethod
    def get_by_order(self, order_id: int) -> Payment | None:
        pass

    @abstractmethod
    def add(self, payment: Payment) -> None:
        pass


class UnitOfWork(ABC):
    """Delimita una transaccion y coordina los repositorios participantes."""

    products: ProductRepository
    orders: OrderRepository
    payments: PaymentRepository

    @abstractmethod
    def __enter__(self) -> "UnitOfWork":
        pass

    @abstractmethod
    def __exit__(self, exc_type, exc_value, traceback) -> None:
        pass

    @abstractmethod
    def commit(self) -> None:
        pass

    @abstractmethod
    def rollback(self) -> None:
        pass

    @abstractmethod
    def add_stock_movement(self, movement: StockMovement) -> None:
        pass


class PaymentGateway(ABC):
    """Contrato comun para cualquier mecanismo de cobro."""

    method: str

    @abstractmethod
    def charge(self, amount: Decimal, reference: str) -> str:
        """Devuelve la referencia de una transaccion aprobada."""

    @abstractmethod
    def refund(self, transaction_reference: str) -> None:
        """Revierte o anula un cobro previamente aprobado."""
