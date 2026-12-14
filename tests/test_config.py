"""Pruebas de las barreras de configuracion segura."""

import pytest

from app.config import Settings


def test_production_rejects_academic_defaults():
    with pytest.raises(ValueError):
        Settings(app_env="production")


def test_production_accepts_explicit_secure_values():
    settings = Settings(
        app_env="production",
        jwt_secret_key="una_clave_privada_de_al_menos_32_caracteres",
        database_url="postgresql+psycopg://user:secret@db:5432/app",
        demo_mode=False,
        seed_demo_data=False,
    )
    assert settings.app_env == "production"
