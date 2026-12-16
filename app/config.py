"""Configuracion central cargada desde variables de entorno."""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Agrupa la configuracion para evitar valores dispersos en el codigo."""

    app_name: str = "DistribuStock"
    app_env: str = "demo"
    log_level: str = "INFO"

    database_url: str = (
        "postgresql+psycopg://distribu:distribu_dev_password@localhost:15432/distribu_stock"
    )

    jwt_secret_key: str = "clave_academica_cambiar_en_produccion"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    seed_demo_data: bool = True
    demo_mode: bool = True

    otel_exporter_otlp_endpoint: str = "http://localhost:14318"
    otel_metric_export_interval_ms: int = 5000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Impide arrancar en produccion con la configuracion academica."""

        if self.app_env.strip().lower() == "production":
            if (
                self.jwt_secret_key == "clave_academica_cambiar_en_produccion"
                or len(self.jwt_secret_key) < 32
            ):
                raise ValueError(
                    "En produccion se requiere una JWT_SECRET_KEY privada "
                    "de al menos 32 caracteres."
                )
            if "distribu_dev_password" in self.database_url:
                raise ValueError(
                    "En produccion se requiere una contrasena de base de datos "
                    "diferente de la credencial academica."
                )
            if self.demo_mode:
                raise ValueError("DEMO_MODE debe ser false en produccion.")
            if self.seed_demo_data:
                raise ValueError("SEED_DEMO_DATA debe ser false en produccion.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Mantiene una unica instancia de configuracion durante el proceso."""

    return Settings()


settings = get_settings()
