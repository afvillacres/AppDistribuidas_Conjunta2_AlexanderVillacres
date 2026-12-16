"""Demostracion reproducible de las propiedades ACID contra la API.

Uso:
    python scripts/demo_acid.py
    python scripts/demo_acid.py --base-url http://localhost:8081
    python scripts/demo_acid.py --verify-order 12

No requiere paquetes externos: solamente Python 3.12 o superior.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
import urllib.error
import urllib.request
import uuid


PRODUCT_NAMES = [
    "Arroz Súper 1 kg",
    "Azúcar Valdez 1 kg",
    "Aceite La Favorita 1 L",
    "Atún Real 170 g",
    "Galletas Oreo 118 g",
    "Gaseosa Coca-Cola 1.5 L",
    "Harina de Trigo 1 kg",
    "Café Molido 250 g",
    "Leche Entera 1 L",
    "Fideos 400 g",
]


class ApiClient:
    """Cliente HTTP minimo para que el script sea facil de ejecutar."""

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        token: str | None = None,
    ) -> tuple[int, dict]:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = {"raw": raw}
            return exc.code, payload


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def login(client: ApiClient, email: str, password: str) -> str:
    status, payload = client.request(
        "POST", "/api/v1/auth/login", {"email": email, "password": password}
    )
    require(status == 200, f"No se pudo iniciar sesion como {email}: {payload}")
    return payload["access_token"]


def create_product(
    client: ApiClient, admin_token: str, stock: int, price: float = 5.0
) -> dict:
    suffix = uuid.uuid4().hex[:8].upper()
    product_name = PRODUCT_NAMES[int(suffix, 16) % len(PRODUCT_NAMES)]
    status, payload = client.request(
        "POST",
        "/api/v1/products",
        {
            "sku": f"ACID-{suffix}",
            "name": product_name,
            "price": price,
            "stock": stock,
        },
        admin_token,
    )
    require(status == 201, f"No se pudo crear producto: {payload}")
    return payload


def create_order(
    client: ApiClient, customer_token: str, product_id: int, quantity: int
) -> dict:
    status, payload = client.request(
        "POST",
        "/api/v1/orders",
        {"items": [{"product_id": product_id, "quantity": quantity}]},
        customer_token,
    )
    require(status == 201, f"No se pudo crear pedido: {payload}")
    return payload


def get_product(client: ApiClient, product_id: int) -> dict:
    """Consulta el catalogo publico para comprobar el stock persistido."""

    status, catalog = client.request("GET", "/api/v1/products")
    require(status == 200, f"No se pudo consultar catalogo: {catalog}")
    for product in catalog:
        if product["id"] == product_id:
            return product
    raise RuntimeError(f"El producto {product_id} ya no aparece en el catalogo.")


def confirm_order(
    client: ApiClient,
    token: str,
    order_id: int,
    simulate_failure: bool = False,
) -> tuple[int, dict]:
    return client.request(
        "POST",
        f"/api/v1/orders/{order_id}/confirm",
        {
            "payment_method": "cash",
            "simulate_failure": simulate_failure,
        },
        token,
    )


def verify_order(client: ApiClient, order_id: int) -> None:
    admin_token = login(client, "admin@distribu.local", "Admin1234!")
    status, order = client.request(
        "GET", f"/api/v1/orders/{order_id}", token=admin_token
    )
    require(status == 200, f"No se pudo recuperar el pedido: {order}")
    require(
        order["status"] == "CONFIRMED",
        f"El pedido no permanece confirmado: {order}",
    )
    require(order["payment"] is not None, "El pago no fue persistido.")
    print(
        f"[OK] Durabilidad verificada: pedido {order['code']} sigue CONFIRMED "
        f"con pago {order['payment']['transaction_reference']}."
    )


def run_demo(base_url: str) -> None:
    client = ApiClient(base_url)
    admin_token = login(client, "admin@distribu.local", "Admin1234!")
    customer_token = login(client, "cliente@distribu.local", "Cliente1234!")

    print("1. Atomicidad")
    product = create_product(client, admin_token, stock=5)
    order = create_order(client, customer_token, product["id"], quantity=2)
    status, error = confirm_order(
        client, customer_token, order["id"], simulate_failure=True
    )
    require(status == 500, f"Se esperaba un fallo controlado: {status} {error}")
    stock_after_failure = get_product(client, product["id"])["stock"]
    status, pending_order = client.request(
        "GET", f"/api/v1/orders/{order['id']}", token=customer_token
    )
    require(stock_after_failure == 5, "El rollback no restauro el stock.")
    require(
        pending_order["status"] == "PENDING",
        "El rollback no restauro el estado del pedido.",
    )
    require(
        pending_order["payment"] is None,
        "El rollback no elimino el pago no confirmado.",
    )
    print(
        "[OK] El fallo posterior al descuento revirtio stock, pedido y pago. "
        f"Stock conservado: {stock_after_failure}."
    )

    print("2. Consistencia")
    product = create_product(client, admin_token, stock=1)
    order = create_order(client, customer_token, product["id"], quantity=2)
    status, error = confirm_order(client, customer_token, order["id"])
    require(status == 409, f"Se esperaba conflicto por stock: {status} {error}")
    require(
        error["error"]["code"] == "INSUFFICIENT_STOCK",
        f"Codigo de error inesperado: {error}",
    )
    require(
        get_product(client, product["id"])["stock"] == 1,
        "Una operacion rechazada modifico el stock.",
    )
    print("[OK] La regla de stock nunca negativo impidio confirmar el pedido.")

    print("3. Aislamiento")
    product = create_product(client, admin_token, stock=1)
    first_order = create_order(client, customer_token, product["id"], quantity=1)
    second_order = create_order(client, customer_token, product["id"], quantity=1)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(
                confirm_order, client, customer_token, first_order["id"]
            ),
            executor.submit(
                confirm_order, client, customer_token, second_order["id"]
            ),
        ]
        results = [future.result() for future in futures]

    statuses = sorted(status for status, _payload in results)
    require(
        statuses == [200, 409],
        f"La concurrencia no produjo un ganador y un conflicto: {results}",
    )
    require(
        get_product(client, product["id"])["stock"] == 0,
        "El stock final no coincide con una unica venta.",
    )
    print("[OK] Dos confirmaciones simultaneas: una aprobada y una rechazada.")

    print("4. Durabilidad")
    product = create_product(client, admin_token, stock=2)
    order = create_order(client, customer_token, product["id"], quantity=1)
    status, confirmed = confirm_order(client, customer_token, order["id"])
    require(status == 200, f"No se pudo preparar durabilidad: {confirmed}")
    print(f"[OK] Pedido persistido con ID {confirmed['id']}.")
    print("Ejecute en otra terminal:")
    print("  docker compose restart api db")
    print(f"  python scripts/demo_acid.py --verify-order {confirmed['id']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Demostracion ACID de DistribuStock")
    parser.add_argument(
        "--base-url",
        default=os.getenv("API_BASE_URL", "http://localhost:8081"),
    )
    parser.add_argument("--verify-order", type=int)
    args = parser.parse_args()

    client = ApiClient(args.base_url)
    try:
        if args.verify_order:
            verify_order(client, args.verify_order)
        else:
            run_demo(args.base_url)
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
