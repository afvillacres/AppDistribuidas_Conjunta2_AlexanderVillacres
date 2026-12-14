"""Endpoints de autenticacion y consulta de identidad."""

import logging

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_session
from app.schemas import LoginRequest, Token, UserRead
from app.security import authenticate_user, create_access_token, get_current_user
from app.models import User

logger = logging.getLogger("distribu-stock.auth")
router = APIRouter(prefix="/api/v1/auth", tags=["Autenticacion"])


def build_token(user: User) -> Token:
    return Token(
        access_token=create_access_token(user),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/login", response_model=Token)
def login(payload: LoginRequest, session: Session = Depends(get_session)) -> Token:
    """Inicio de sesion JSON para clientes HTTP y coleccion Postman."""

    user = authenticate_user(session, payload.email, payload.password)
    logger.info(
        "Autenticacion exitosa",
        extra={"event": "auth.login", "user_id": user.id, "role": user.role},
    )
    return build_token(user)


@router.post("/token", response_model=Token)
def token_for_swagger(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
) -> Token:
    """Flujo OAuth2 Password compatible con el boton Authorize de Swagger."""

    user = authenticate_user(session, form_data.username, form_data.password)
    return build_token(user)


@router.get("/me", response_model=UserRead)
def read_current_user(user: User = Depends(get_current_user)) -> User:
    return user
