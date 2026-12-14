"""Endpoints de catalogo e inventario."""

from fastapi import APIRouter, Depends, status

from app.dependencies import get_uow
from app.domain.interfaces import UnitOfWork
from app.models import User
from app.schemas import ProductCreate, ProductRead, StockAdjustment
from app.security import get_current_user, require_roles
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api/v1/products", tags=["Catalogo e inventario"])


@router.get("", response_model=list[ProductRead])
def list_products(uow: UnitOfWork = Depends(get_uow)):
    """Endpoint publico para consultar el catalogo disponible."""

    return CatalogService(uow).list_products()


@router.get("/{product_id}", response_model=ProductRead)
def get_product(
    product_id: int,
    _user: User = Depends(get_current_user),
    uow: UnitOfWork = Depends(get_uow),
):
    return CatalogService(uow).get_product(product_id)


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    _admin: User = Depends(require_roles("ADMIN")),
    uow: UnitOfWork = Depends(get_uow),
):
    """Solo un administrador puede incorporar productos."""

    return CatalogService(uow).create_product(payload)


@router.post("/{product_id}/stock", response_model=ProductRead)
def add_stock(
    product_id: int,
    payload: StockAdjustment,
    _admin: User = Depends(require_roles("ADMIN")),
    uow: UnitOfWork = Depends(get_uow),
):
    """Reposicion transaccional con registro de movimiento de inventario."""

    return CatalogService(uow).add_stock(
        product_id, payload.quantity, payload.reason
    )
