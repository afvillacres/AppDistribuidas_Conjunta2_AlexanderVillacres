"""Estrategias de pago.

SOLID - O: se puede registrar una nueva estrategia sin modificar OrderService.
SOLID - L: efectivo y tarjeta simulada cumplen el mismo contrato: reciben un
monto positivo, devuelven una referencia o lanzan PaymentError, y aceptan una
referencia valida para reembolso.
"""

from decimal import Decimal

from app.domain.interfaces import PaymentGateway
from app.exceptions import PaymentError


class CashPaymentGateway(PaymentGateway):
    method = "cash"

    def charge(self, amount: Decimal, reference: str) -> str:
        if amount <= 0:
            raise PaymentError("El monto a cobrar debe ser mayor que cero.")
        return f"CASH-{reference}"

    def refund(self, transaction_reference: str) -> None:
        if not transaction_reference.startswith("CASH-"):
            raise PaymentError("La referencia de efectivo no es valida.")


class SimulatedCardPaymentGateway(PaymentGateway):
    """Simulador determinista: no contacta redes financieras reales."""

    method = "card"

    def charge(self, amount: Decimal, reference: str) -> str:
        if amount <= 0:
            raise PaymentError("El monto a cobrar debe ser mayor que cero.")
        if amount > Decimal("10000.00"):
            raise PaymentError("El simulador rechazo un monto superior a 10000.")
        return f"CARD-{reference}"

    def refund(self, transaction_reference: str) -> None:
        if not transaction_reference.startswith("CARD-"):
            raise PaymentError("La referencia de tarjeta no es valida.")


class PaymentGatewayRegistry:
    """Resuelve estrategias por nombre sin acoplar el servicio a clases concretas."""

    def __init__(self, gateways: list[PaymentGateway]):
        self._gateways = {gateway.method: gateway for gateway in gateways}

    def get(self, method: str) -> PaymentGateway:
        gateway = self._gateways.get(method)
        if gateway is None:
            raise PaymentError(f"El metodo de pago '{method}' no esta disponible.")
        return gateway


def build_payment_registry() -> PaymentGatewayRegistry:
    """Punto de composicion de las estrategias disponibles."""

    return PaymentGatewayRegistry(
        [CashPaymentGateway(), SimulatedCardPaymentGateway()]
    )
