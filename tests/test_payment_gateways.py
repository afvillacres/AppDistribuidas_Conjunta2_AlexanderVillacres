"""Pruebas de sustitucion de estrategias de pago (SOLID - L)."""

from decimal import Decimal

import pytest

from app.domain.payments import (
    CashPaymentGateway,
    PaymentGatewayRegistry,
    SimulatedCardPaymentGateway,
)
from app.exceptions import PaymentError


@pytest.mark.parametrize(
    "gateway",
    [CashPaymentGateway(), SimulatedCardPaymentGateway()],
)
def test_gateways_honor_the_same_contract(gateway):
    """Cualquier implementacion puede sustituir a la abstraccion."""

    reference = gateway.charge(Decimal("25.50"), "ORD-TEST")
    assert reference
    gateway.refund(reference)


@pytest.mark.parametrize(
    "gateway",
    [CashPaymentGateway(), SimulatedCardPaymentGateway()],
)
def test_gateways_reject_non_positive_amounts(gateway):
    with pytest.raises(PaymentError):
        gateway.charge(Decimal("0"), "ORD-TEST")


def test_registry_resolves_without_changing_the_order_service():
    registry = PaymentGatewayRegistry(
        [CashPaymentGateway(), SimulatedCardPaymentGateway()]
    )
    assert registry.get("cash").method == "cash"
    assert registry.get("card").method == "card"

    with pytest.raises(PaymentError):
        registry.get("crypto")
