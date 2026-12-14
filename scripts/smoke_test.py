"""Prueba integral rapida de autenticacion, autorizacion y pedidos."""

import argparse
import os

from demo_acid import ApiClient, login, require


def main() -> int:
    parser = argparse.ArgumentParser(description="Prueba integral de DistribuStock")
    parser.add_argument(
        "--base-url",
        default=os.getenv("API_BASE_URL", "http://localhost:8081"),
    )
    args = parser.parse_args()
    client = ApiClient(args.base_url)

    status, health = client.request("GET", "/health")
    require(status == 200 and health["status"] == "ok", "La API no esta disponible.")
    print("[OK] Healthcheck")

    status, error = client.request("GET", "/api/v1/orders")
    require(status == 401, f"Una peticion sin token debio devolver 401: {error}")
    print("[OK] Rechazo de solicitud sin autenticacion")

    admin_token = login(client, "admin@distribu.local", "Admin1234!")
    customer_token = login(client, "cliente@distribu.local", "Cliente1234!")
    print("[OK] Autenticacion de administrador y cliente")

    status, _ = client.request(
        "POST",
        "/api/v1/products",
        {"sku": "NO-AUTORIZADO", "name": "No autorizado", "price": 1, "stock": 1},
        customer_token,
    )
    require(status == 403, "Un cliente no debio crear productos.")
    print("[OK] Autorizacion por roles")

    status, product = client.request(
        "POST",
        "/api/v1/products",
        {
            "sku": "SMOKE-001",
            "name": "Producto de prueba integral",
            "price": 4.25,
            "stock": 8,
        },
        admin_token,
    )
    if status == 409:
        status, products = client.request("GET", "/api/v1/products")
        product = next(item for item in products if item["sku"] == "SMOKE-001")
    require(status in {200, 201}, f"No se pudo preparar el producto: {product}")

    # La reposicion tambien deja stock suficiente al repetir la prueba.
    status, product = client.request(
        "POST",
        f"/api/v1/products/{product['id']}/stock",
        {"quantity": 2, "reason": "SMOKE_TEST"},
        admin_token,
    )
    require(status == 200, f"No se pudo reponer stock: {product}")

    status, order = client.request(
        "POST",
        "/api/v1/orders",
        {"items": [{"product_id": product["id"], "quantity": 1}]},
        customer_token,
    )
    require(status == 201, f"No se pudo crear el pedido: {order}")

    status, confirmed = client.request(
        "POST",
        f"/api/v1/orders/{order['id']}/confirm",
        {"payment_method": "card"},
        customer_token,
    )
    require(status == 200, f"No se pudo confirmar el pedido: {confirmed}")
    require(
        confirmed["status"] == "CONFIRMED",
        "El pedido no quedo confirmado.",
    )
    print("[OK] Creacion y confirmacion transaccional de pedido")
    print("[OK] Prueba integral finalizada")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
