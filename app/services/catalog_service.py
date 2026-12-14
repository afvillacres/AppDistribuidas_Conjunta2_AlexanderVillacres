"""Casos de uso relacionados con catalogo e inventario.

SOLID - S: CatalogService se limita a las reglas de catalogo y reposicion de
stock; no maneja autenticacion, serializacion HTTP ni detalles de Grafana.
"""

import logging

from sqlalchemy.exc import IntegrityError

from app.domain.interfaces import UnitOfWork
from app.exceptions import ConflictError, NotFoundError
from app.models import Product, StockMovement
from app.schemas import ProductCreate

logger = logging.getLogger("distribu-stock.catalog")


class CatalogService:
    """Coordina operaciones de catalogo sin contener detalles de HTTP."""

    def __init__(self, uow: UnitOfWork):
        self.uow = uow

    def list_products(self) -> list[Product]:
        with self.uow as uow:
            return uow.products.list(active_only=True)

    def get_product(self, product_id: int) -> Product:
        with self.uow as uow:
            product = uow.products.get(product_id)
            if product is None:
                raise NotFoundError(f"No existe el producto {product_id}.")
            return product

    def create_product(self, payload: ProductCreate) -> Product:
        with self.uow as uow:
            if uow.products.get_by_sku(payload.sku):
                raise ConflictError(f"El SKU {payload.sku} ya esta registrado.")
            product = Product(**payload.model_dump())
            uow.products.add(product)
            try:
                uow.commit()
            except IntegrityError as exc:
                uow.rollback()
                raise ConflictError("El producto viola una restriccion unica.") from exc
            logger.info(
                "Producto creado",
                extra={
                    "event": "product.created",
                    "product_id": product.id,
                    "sku": product.sku,
                    "initial_stock": product.stock,
                },
            )
            return product

    def add_stock(self, product_id: int, quantity: int, reason: str) -> Product:
        """Repone stock en una transaccion que tambien deja auditoria."""

        with self.uow as uow:
            product = uow.products.get_for_update(product_id)
            if product is None:
                raise NotFoundError(f"No existe el producto {product_id}.")

            product.stock += quantity
            uow.add_stock_movement(
                StockMovement(
                    product_id=product.id,
                    movement_type=reason,
                    quantity=quantity,
                    stock_after=product.stock,
                )
            )
            uow.commit()
            logger.info(
                "Stock repuesto",
                extra={
                    "event": "inventory.restocked",
                    "product_id": product.id,
                    "quantity": quantity,
                    "stock_after": product.stock,
                },
            )
            return product
