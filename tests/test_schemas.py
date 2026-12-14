"""Pruebas de validacion del contrato de entrada."""

import pytest
from pydantic import ValidationError

from app.schemas import OrderCreate, ProductCreate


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
