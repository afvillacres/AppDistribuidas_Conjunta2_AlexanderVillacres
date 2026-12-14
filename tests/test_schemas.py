"""Pruebas de validacion del contrato de entrada."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas import OrderCreate, ProductCreate, StockAdjustment


def test_order_requires_at_least_one_item():
    with pytest.raises(ValidationError):
        OrderCreate(items=[])


def test_order_rejects_zero_quantity():
    with pytest.raises(ValidationError):
        OrderCreate(items=[{"product_id": 1, "quantity": 0}])


def test_product_price_must_be_positive():
    with pytest.raises(ValidationError):
        ProductCreate(sku="SKU-X", name="Producto", price=0, stock=1)


def test_product_stock_cannot_be_negative():
    with pytest.raises(ValidationError):
        ProductCreate(sku="SKU-X", name="Producto", price=1, stock=-1)


def test_stock_reason_matches_database_column_limit():
    with pytest.raises(ValidationError):
        StockAdjustment(quantity=1, reason="X" * 31)


def test_repeated_products_cannot_exceed_quantity_limit():
    with pytest.raises(ValidationError):
        OrderCreate(
            items=[
                {"product_id": 1, "quantity": 10_000},
                {"product_id": 1, "quantity": 1},
            ]
        )


def test_product_price_matches_money_precision():
    with pytest.raises(ValidationError):
        ProductCreate(
            sku="SKU-X",
            name="Producto",
            price=Decimal("99999999999.99"),
            stock=1,
        )
