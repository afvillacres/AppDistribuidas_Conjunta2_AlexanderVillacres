"""Contratos de entrada y salida de la API.

Pydantic valida los datos antes de que lleguen a los servicios. Esto reduce
excepciones inesperadas y mantiene una sola definicion del contrato HTTP.
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=180)
    password: str = Field(min_length=8, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    active: bool


class ProductCreate(BaseModel):
    sku: str = Field(min_length=3, max_length=40, examples=["SKU-100"])
    name: str = Field(min_length=3, max_length=160, examples=["Arroz premium 1 kg"])
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2, examples=[2.50])
    stock: int = Field(ge=0, le=1_000_000, examples=[20])


class StockAdjustment(BaseModel):
    quantity: int = Field(gt=0, le=1_000_000, examples=[10])
    reason: str = Field(default="REPOSICION", min_length=3, max_length=80)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    price: Decimal
    stock: int
    active: bool


class OrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=10_000)


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1, max_length=100)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    method: str
    amount: Decimal
    status: str
    transaction_reference: str


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    customer_id: int
    status: str
    total: Decimal
    created_at: datetime
    confirmed_at: datetime | None
    items: list[OrderItemRead]
    payment: PaymentRead | None


class ConfirmOrderRequest(BaseModel):
    payment_method: Literal["cash", "card"] = "cash"
    simulate_failure: bool = Field(
        default=False,
        description=(
            "Escenario academico de atomicidad. Solo tiene efecto cuando "
            "DEMO_MODE=true y fuerza un error despues de descontar stock."
        ),
    )
