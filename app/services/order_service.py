"""Caso de uso central: creacion, confirmacion y cancelacion de pedidos.

SOLID - S: OrderService tiene una sola responsabilidad, orquestar el ciclo de
pedidos. La persistencia, la seguridad y el transporte HTTP estan en modulos
separados.

La confirmacion ejecuta todas sus escrituras dentro de una Unit of Work. Esto
permite demostrar atomicidad, consistencia y aislamiento sobre PostgreSQL.
"""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

from app.config import settings
from app.domain.interfaces import UnitOfWork
from app.domain.payments import PaymentGatewayRegistry, build_payment_registry
from app.exceptions import (
    AmountLimitError,
    AuthorizationError,
    ConflictError,
    DomainError,
    InsufficientStockError,
    NotFoundError,
    SimulatedFailureError,
)
from app.models import Order, OrderItem, Payment, StockMovement, User
from app.observability import init_observability
from app.schemas import MAX_MONEY_AMOUNT, ConfirmOrderRequest, OrderCreate

# El modulo puede importarse de forma aislada en pruebas. La inicializacion es
# idempotente y garantiza que los instrumentos usen el MeterProvider real.
init_observability()

logger = logging.getLogger("distribu-stock.orders")
tracer = trace.get_tracer("distribu-stock.orders")
meter = metrics.get_meter("distribu-stock.orders")

orders_created_counter = meter.create_counter(
    "orders.created",
    unit="{order}",
    description="Pedidos creados en estado pendiente",
)
orders_confirmed_counter = meter.create_counter(
    "orders.confirmed",
    unit="{order}",
    description="Pedidos confirmados correctamente",
)
orders_failed_counter = meter.create_counter(
    "orders.failed",
    unit="{order}",
    description="Operaciones de pedidos finalizadas con error",
)
orders_cancelled_counter = meter.create_counter(
    "orders.cancelled",
    unit="{order}",
    description="Pedidos cancelados",
)
order_duration_histogram = meter.create_histogram(
    "orders.confirmation.duration",
    unit="ms",
    description="Duracion de la confirmacion transaccional de pedidos",
)


class OrderService:
    """Orquesta el negocio dependiendo de abstracciones, no de SQLAlchemy.

    SOLID - D: el constructor recibe UnitOfWork y un registro de pasarelas.
    SOLID - O: nuevas pasarelas se agregan al registro sin cambiar este servicio.
    """

    def __init__(
        self,
        uow: UnitOfWork,
        payment_registry: PaymentGatewayRegistry | None = None,
    ):
        self.uow = uow
        self.payment_registry = payment_registry or build_payment_registry()

    def create_order(self, customer: User, payload: OrderCreate) -> Order:
        """Crea un pedido pendiente con precios de referencia."""

        quantities: dict[int, int] = {}
        for item in payload.items:
            quantities[item.product_id] = (
                quantities.get(item.product_id, 0) + item.quantity
            )

        with self.uow as uow:
            order = Order(
                code=f"ORD-{uuid.uuid4().hex[:10].upper()}",
                customer_id=customer.id,
                status="PENDING",
                total=Decimal("0.00"),
            )

            total = Decimal("0.00")
            for product_id in sorted(quantities):
                product = uow.products.get(product_id)
                if product is None:
                    raise NotFoundError(f"No existe el producto {product_id}.")
                if not product.active:
                    raise ConflictError(
                        f"El producto {product.sku} no esta disponible."
                    )
                quantity = quantities[product_id]
                subtotal = product.price * quantity
                if (
                    subtotal > MAX_MONEY_AMOUNT
                    or total + subtotal > MAX_MONEY_AMOUNT
                ):
                    raise AmountLimitError(
                        "El total del pedido supera el maximo monetario "
                        f"permitido de {MAX_MONEY_AMOUNT}."
                    )
                order.items.append(
                    OrderItem(
                        product_id=product.id,
                        quantity=quantity,
                        unit_price=product.price,
                        subtotal=subtotal,
                    )
                )
                total += subtotal

            order.total = total
            uow.orders.add(order)
            uow.commit()

            # Un pedido nuevo todavia no tiene pago. Se marca la relacion como
            # cargada para serializar la respuesta con la sesion ya cerrada.
            order.payment = None
            orders_created_counter.add(1, {"customer_role": customer.role})
            logger.info(
                "Pedido pendiente creado",
                extra={
                    "event": "order.created",
                    "order_id": order.id,
                    "order_code": order.code,
                    "customer_id": customer.id,
                    "total": float(total),
                    "item_count": len(order.items),
                },
            )
            return order

    def list_orders(self, user: User) -> list[Order]:
        with self.uow as uow:
            if user.role == "ADMIN":
                return uow.orders.list_all()
            return uow.orders.list_for_customer(user.id)

    def get_order(self, order_id: int, user: User) -> Order:
        with self.uow as uow:
            order = uow.orders.get(order_id)
            if order is None:
                raise NotFoundError(f"No existe el pedido {order_id}.")
            self._check_access(order, user)
            return order

    def confirm_order(
        self,
        order_id: int,
        user: User,
        payload: ConfirmOrderRequest,
    ) -> Order:
        """Confirma un pedido en una unica transaccion de base de datos."""

        started = time.perf_counter()
        with tracer.start_as_current_span("orders.confirm") as span:
            span.set_attribute("order.id", order_id)
            span.set_attribute("payment.method", payload.payment_method)
            try:
                with self.uow as uow:
                    # El bloqueo del pedido evita que dos confirmaciones del
                    # mismo pedido entren simultaneamente a la seccion critica.
                    order = uow.orders.get(order_id, for_update=True)
                    if order is None:
                        raise NotFoundError(f"No existe el pedido {order_id}.")
                    self._check_access(order, user)

                    if order.status == "CONFIRMED":
                        logger.info(
                            "Confirmacion idempotente de pedido existente",
                            extra={
                                "event": "order.confirm.idempotent",
                                "order_id": order.id,
                            },
                        )
                        return order
                    if order.status != "PENDING":
                        raise ConflictError(
                            f"El pedido no puede confirmarse desde {order.status}."
                        )
                    if not order.items:
                        raise ConflictError("El pedido no contiene productos.")

                    # Se bloquean los productos en orden ascendente para
                    # reducir el riesgo de interbloqueos entre transacciones.
                    locked_products = {}
                    for item in sorted(order.items, key=lambda line: line.product_id):
                        product = uow.products.get_for_update(item.product_id)
                        if product is None or not product.active:
                            raise ConflictError(
                                f"El producto {item.product_id} no esta disponible."
                            )
                        locked_products[item.product_id] = product

                    # Consistencia: todas las validaciones ocurren antes de
                    # confirmar. Cualquier excepcion revierte tambien el stock.
                    for item in order.items:
                        product = locked_products[item.product_id]
                        if product.stock < item.quantity:
                            raise InsufficientStockError(
                                f"Stock insuficiente para {product.sku}: "
                                f"disponible {product.stock}, "
                                f"solicitado {item.quantity}."
                            )

                    total = Decimal("0.00")
                    for item in order.items:
                        product = locked_products[item.product_id]
                        product.stock -= item.quantity
                        item.unit_price = product.price
                        item.subtotal = product.price * item.quantity
                        total += item.subtotal
                        if (
                            item.subtotal > MAX_MONEY_AMOUNT
                            or total > MAX_MONEY_AMOUNT
                        ):
                            raise AmountLimitError(
                                "El total del pedido supera el maximo monetario "
                                f"permitido de {MAX_MONEY_AMOUNT}."
                            )
                        uow.add_stock_movement(
                            StockMovement(
                                product_id=product.id,
                                order_id=order.id,
                                movement_type="SALE",
                                quantity=-item.quantity,
                                stock_after=product.stock,
                            )
                        )

                    order.total = total

                    # Escenario controlado para la defensa: la excepcion se
                    # produce despues de modificar stock y antes del pago.
                    # El rollback debe restaurar stock, pedido y movimientos.
                    if payload.simulate_failure and settings.demo_mode:
                        uow.session.flush()
                        raise SimulatedFailureError(
                            "Fallo academico posterior al descuento de stock."
                        )

                    gateway = self.payment_registry.get(payload.payment_method)
                    reference = gateway.charge(total, order.code)
                    payment = Payment(
                        order_id=order.id,
                        method=gateway.method,
                        amount=total,
                        status="APPROVED",
                        transaction_reference=reference,
                    )
                    # Se asigna tambien la relacion para que la respuesta
                    # inmediata contenga el pago sin otra consulta.
                    order.payment = payment
                    uow.payments.add(payment)
                    order.status = "CONFIRMED"
                    order.confirmed_at = datetime.now(timezone.utc)
                    uow.commit()

                orders_confirmed_counter.add(
                    1, {"payment_method": payload.payment_method}
                )
                span.set_attribute("order.total", float(order.total))
                logger.info(
                    "Pedido confirmado correctamente",
                    extra={
                        "event": "order.confirmed",
                        "order_id": order.id,
                        "order_code": order.code,
                        "payment_method": payload.payment_method,
                        "total": float(order.total),
                    },
                )
                return order

            except Exception as exc:
                orders_failed_counter.add(
                    1,
                    {
                        "error_type": type(exc).__name__,
                        "payment_method": payload.payment_method,
                    },
                )
                span.record_exception(exc)
                span.set_status(Status(StatusCode.ERROR, str(exc)))
                log_extra = {
                    "event": "order.confirmation_failed",
                    "order_id": order_id,
                    "error_type": type(exc).__name__,
                    "payment_method": payload.payment_method,
                }
                if isinstance(exc, DomainError) and exc.status_code < 500:
                    logger.warning("Confirmacion rechazada", extra=log_extra)
                else:
                    logger.error(
                        "Fallo durante la confirmacion; se ejecuto rollback",
                        extra=log_extra,
                        exc_info=exc,
                    )
                raise
            finally:
                duration_ms = (time.perf_counter() - started) * 1000
                order_duration_histogram.record(
                    duration_ms, {"payment_method": payload.payment_method}
                )

    def cancel_order(self, order_id: int, user: User) -> Order:
        """Cancela un pedido y devuelve stock si ya estaba confirmado."""

        with self.uow as uow:
            order = uow.orders.get(order_id, for_update=True)
            if order is None:
                raise NotFoundError(f"No existe el pedido {order_id}.")
            self._check_access(order, user)

            if order.status == "CANCELLED":
                return order

            previous_status = order.status
            if order.status == "CONFIRMED":
                for item in sorted(order.items, key=lambda line: line.product_id):
                    product = uow.products.get_for_update(item.product_id)
                    if product is None:
                        raise NotFoundError(
                            f"No existe el producto {item.product_id}."
                        )
                    product.stock += item.quantity
                    uow.add_stock_movement(
                        StockMovement(
                            product_id=product.id,
                            order_id=order.id,
                            movement_type="CANCELLATION_RETURN",
                            quantity=item.quantity,
                            stock_after=product.stock,
                        )
                    )
                if order.payment is not None:
                    gateway = self.payment_registry.get(order.payment.method)
                    gateway.refund(order.payment.transaction_reference)
                    order.payment.status = "REFUNDED"

            order.status = "CANCELLED"
            uow.commit()
            orders_cancelled_counter.add(
                1, {"previous_status": previous_status}
            )
            logger.info(
                "Pedido cancelado",
                extra={
                    "event": "order.cancelled",
                    "order_id": order.id,
                    "order_code": order.code,
                },
            )
            return order

    @staticmethod
    def _check_access(order: Order, user: User) -> None:
        if user.role != "ADMIN" and order.customer_id != user.id:
            raise AuthorizationError("El pedido pertenece a otro cliente.")
