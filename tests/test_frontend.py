"""Pruebas de disponibilidad de la interfaz web estatica."""

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_frontend_index_is_served_at_root():
    response = client.get("/")

    assert response.status_code == 200
    assert "DistribuStock" in response.text
    assert '/assets/styles.css' in response.text
    assert '/assets/app.js' in response.text


def test_frontend_assets_are_served():
    css = client.get("/assets/styles.css")
    javascript = client.get("/assets/app.js")

    assert css.status_code == 200
    assert ".app-shell" in css.text
    assert javascript.status_code == 200
    assert "async function initialize()" in javascript.text
