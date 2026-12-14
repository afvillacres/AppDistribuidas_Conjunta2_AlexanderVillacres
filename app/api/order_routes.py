"""Endpoints del caso de uso de pedidos."""

from fastapi import APIRouter, Depends, status

from app.dependencies import get_uow
from app.domain.interfaces import UnitOfWork
from app.models import User
from app.schemas import ConfirmOrderRequest, OrderCreate, OrderRead
from app.security import get_current_user
from app.services.order_service import OrderService

router = APIRouter(prefix="/api/v1/orders", tags=["Pedidos"])


@router.get("", response_model=list[OrderRead])
def list_orders(
    user: User = Depends(get_current_user),
    uow: UnitOfWork = Depends(get_uow),
):
    """El administrador ve todos; cada cliente solo ve sus propios pedidos."""

    return OrderService(uow).list_orders(user)


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: int,
    user: User = Depends(get_current_user),
    uow: UnitOfWork = Depends(get_uow),
):
    return OrderService(uow).get_order(order_id, user)


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    user: User = Depends(get_current_user),
    uow: UnitOfWork = Depends(get_uow),
):
    return OrderService(uow).create_order(user, payload)


@router.post("/{order_id}/confirm", response_model=OrderRead)
def confirm_order(
    order_id: int,
    payload: ConfirmOrderRequest,
    user: User = Depends(get_current_user),
    uow: UnitOfWork = Depends(get_uow),
):
    """Operacion transaccional usada en la demostracion ACID."""

    return OrderService(uow).confirm_order(order_id, user, payload)


@router.post("/{order_id}/cancel", response_model=OrderRead)
def cancel_order(
    order_id: int,
    user: User = Depends(get_current_user),
    uow: UnitOfWork = Depends(get_uow),
):
    return OrderService(uow).cancel_order(order_id, user)
