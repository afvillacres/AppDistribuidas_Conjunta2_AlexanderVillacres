"""Configuracion de la interfaz web estatica.

El frontend se sirve desde el mismo proceso FastAPI para mantener una sola
unidad de despliegue. Los archivos no contienen logica de negocio: consumen
la API publica y protegida mediante fetch y tokens JWT.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"


def configure_frontend(app: FastAPI) -> None:
    """Monta recursos estaticos y entrega la aplicacion en la raiz."""

    app.mount(
        "/assets",
        StaticFiles(directory=STATIC_DIR),
        name="frontend-assets",
    )

    @app.get("/", include_in_schema=False)
    def frontend_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")
