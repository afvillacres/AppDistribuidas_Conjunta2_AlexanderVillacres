"""Autenticacion JWT y autorizacion basada en roles."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_session
from app.exceptions import AuthenticationError, AuthorizationError
from app.models import User

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/token",
    auto_error=False,
)


def hash_password(password: str) -> str:
    """Genera un hash bcrypt; nunca se almacena la contrasena en texto plano."""

    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"), password_hash.encode("utf-8")
    )


def create_access_token(user: User) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "exp": expires_at,
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def get_user_by_email(session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email.lower())
    return session.scalar(statement)


def authenticate_user(session: Session, email: str, password: str) -> User:
    user = get_user_by_email(session, email)
    if user is None or not verify_password(password, user.password_hash):
        raise AuthenticationError("Credenciales invalidas.")
    if not user.active:
        raise AuthorizationError("La cuenta se encuentra deshabilitada.")
    return user


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
) -> User:
    """Valida firma, vigencia, existencia y estado del usuario."""

    if not token:
        raise AuthenticationError("Debe enviar un token Bearer valido.")
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        user_id = int(payload.get("sub", ""))
    except (jwt.PyJWTError, ValueError) as exc:
        raise AuthenticationError("El token es invalido o ha expirado.") from exc

    user = session.get(User, user_id)
    if user is None or not user.active:
        raise AuthenticationError("El usuario del token no esta disponible.")
    return user


def require_roles(*roles: str):
    """Fabrica una dependencia de autorizacion para proteger endpoints."""

    def role_dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise AuthorizationError(
                f"Se requiere uno de estos roles: {', '.join(roles)}."
            )
        return user

    return role_dependency
