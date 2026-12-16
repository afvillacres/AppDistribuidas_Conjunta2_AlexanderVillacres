# DistribuStock

Sistema web para la gestion de pedidos, inventario y pagos simulados de una pequena distribuidora. Incluye un frontend operativo y una API backend; el proyecto reutiliza y mejora los ejercicios de la asignatura: tienda distribuida, observabilidad con Grafana LGTM, autenticacion con roles, validacion con Pydantic y escenarios ACID con SQLite.

La aplicacion puede demostrarse desde la interfaz web, Swagger UI o Postman. El frontend se sirve desde el mismo contenedor de FastAPI y no necesita Node.js ni un proceso adicional.

## 1. Problema y propuesta de negocio

Una distribuidora pequena suele controlar sus pedidos por mensajes o hojas de calculo. Esto provoca ventas sin stock, pedidos duplicados, falta de trazabilidad y dificultades para conocer el estado de un cobro.

DistribuStock centraliza el catalogo, controla las existencias y confirma cada pedido en una transaccion. Como modelo comercial, puede ofrecerse como un servicio por suscripcion a pequenas distribuidoras. El pago es simulado porque el objetivo academico es demostrar la arquitectura y las propiedades transaccionales, no integrarse con una red financiera.

## 2. Requerimientos funcionales

| Codigo | Requerimiento |
|---|---|
| RF-01 | Autenticar usuarios y emitir un token JWT. |
| RF-02 | Autorizar operaciones por rol `ADMIN` o `CLIENTE`. |
| RF-03 | Permitir que el administrador cree productos y reponga stock. |
| RF-04 | Permitir la consulta del catalogo y de un producto. |
| RF-05 | Permitir que un cliente cree pedidos con uno o varios productos. |
| RF-06 | Confirmar un pedido, descontar stock y registrar el pago en una transaccion. |
| RF-07 | Rechazar confirmaciones cuando el stock sea insuficiente. |
| RF-08 | Cancelar pedidos y devolver el stock si ya estaban confirmados. |
| RF-09 | Permitir que cada cliente consulte sus pedidos y que el administrador consulte todos. |
| RF-10 | Registrar logs, metricas y trazas de las operaciones. |
| RF-11 | Exponer escenarios reproducibles para demostrar ACID y excepciones. |
| RF-12 | Ofrecer una interfaz web para autenticarse, consultar catalogo, preparar pedidos, confirmarlos o cancelarlos y administrar inventario. |

## 3. Requerimientos tecnicos del examen

| Requerimiento | Implementacion |
|---|---|
| Principios SOLID | Comentarios `SOLID - S/O/L/I/D` en el codigo y explicacion en la seccion 11. |
| Atomicidad | Unit of Work y rollback ante errores durante la confirmacion. |
| Consistencia | Validaciones Pydantic, reglas de negocio y restricciones de PostgreSQL. |
| Aislamiento | Bloqueos `SELECT FOR UPDATE` y prueba con dos confirmaciones concurrentes. |
| Durabilidad | PostgreSQL con volumen Docker persistente. |
| Manejo de excepciones | Jerarquia de errores de dominio y manejadores centralizados en `app/exceptions.py`. |
| Logs | JSON por stdout y envio OTLP a Loki, con `trace_id` y contexto de negocio. |
| Metricas | Contadores e histogramas de pedidos y solicitudes HTTP en Prometheus. |
| Trazas | OpenTelemetry para FastAPI y SQLAlchemy; spans de negocio y SQL en Tempo. |
| Autenticacion | JWT firmado, contrasenas bcrypt, endpoints protegidos y roles. |
| Interfaz web | SPA HTML, CSS y JavaScript servida por FastAPI, consumiendo la misma API. |
| Contenedores | Dockerfile, Docker Compose, healthchecks y volumenes. |
| Entrega reproducible | Variables de ejemplo, datos semilla, pruebas, scripts y este README. |

## 4. Requisitos de software e infraestructura

- Docker Desktop 4.x o superior con Docker Compose v2.
- 4 GB de RAM disponibles para PostgreSQL, la API y Grafana LGTM.
- Puertos libres en el equipo anfitrion: `8081`, `15432`, `3002`, `14317` y `14318`.
- Python 3.12 o superior solamente si se ejecutan los scripts desde el equipo anfitrion. Los scripts de demostracion usan biblioteca estandar.
- Git para publicar el repositorio.

Los puertos externos pueden cambiarse en `.env`. Se eligieron valores alternativos para no interferir con otras practicas que ya esten ejecutandose en los puertos habituales. Si se cambia `API_PORT`, los scripts deben ejecutarse con `--base-url http://localhost:NUEVO_PUERTO` y debe actualizarse la variable `base_url` de la coleccion Postman.

## 5. Arquitectura

Se utiliza un monolito modular. Los modulos mantienen responsabilidades separadas, pero la operacion transaccional se ejecuta en una sola base de datos. Esto permite demostrar ACID sin introducir la complejidad de una transaccion distribuida.

```text
Navegador web / Swagger / Postman
              |
              v
       FastAPI - Frontend estatico + API modular
       |       |        |
     Auth    Catalog   Orders
       |       |        |
       +-------+--------+---- Unit of Work
                           |
                           v
                       PostgreSQL

OpenTelemetry recibe logs, metricas y trazas de la API.
El Collector de Grafana LGTM los distribuye a Loki, Prometheus y Tempo.
```

La separacion logica permite evolucionar a servicios independientes si fuera necesario. Para este examen, la prioridad es que la transaccion y su rollback puedan explicarse y comprobarse con claridad.

## 6. Tecnologias

- Python 3.12
- FastAPI y Uvicorn
- HTML5, CSS3 y JavaScript para la interfaz web
- Pydantic y Pydantic Settings
- SQLAlchemy 2.x
- PostgreSQL 16
- PyJWT y bcrypt
- OpenTelemetry
- Grafana LGTM: Loki, Grafana, Tempo y Prometheus
- Docker y Docker Compose
- Pytest y Postman

## 7. Estructura del proyecto

```text
distribu-stock/
|-- app/
|   |-- api/                 # Rutas HTTP
|   |-- domain/              # Interfaces y estrategias de pago
|   |-- repositories/        # Repositorios SQLAlchemy y Unit of Work
|   |-- services/            # Casos de uso
|   |-- static/              # HTML, CSS y JavaScript del frontend
|   |-- config.py            # Configuracion por entorno
|   |-- database.py          # Motor y sesiones
|   |-- exceptions.py        # Excepciones y respuestas de error
|   |-- frontend.py          # Entrega de la interfaz y recursos estaticos
|   |-- models.py            # Entidades y restricciones
|   |-- observability.py     # Logs, metricas y trazas
|   |-- schemas.py           # Contratos Pydantic
|   |-- security.py          # JWT, bcrypt y roles
|   |-- seed.py              # Datos academicos
|   `-- main.py              # Composicion de la aplicacion
|-- observability/grafana/   # Dashboard y aprovisionamiento
|-- postman/                 # Coleccion de demostracion
|-- scripts/
|   |-- demo_acid.py         # Atomicidad, consistencia, aislamiento y durabilidad
|   `-- smoke_test.py        # Prueba integral de seguridad y pedidos
|-- tests/                   # Pruebas unitarias
|-- docker-compose.yml
|-- Dockerfile
|-- requirements.txt
`-- README.md
```

## 8. Puesta en marcha

Todos los comandos se ejecutan desde la carpeta `distribu-stock`.

### 8.1. Configuracion opcional

El proyecto funciona con los valores predeterminados. Para personalizarlos:

PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux o macOS:

```bash
cp .env.example .env
```

### 8.2. Construir y levantar

```bash
docker compose up --build -d
docker compose ps
```

El primer arranque descarga las imagenes y puede tardar varios minutos. La API crea las tablas y los datos academicos automaticamente.

Para ver el arranque:

```bash
docker compose logs -f api
```

### 8.3. URLs

| Recurso | URL |
|---|---|
| Interfaz web | http://localhost:8081/ |
| API | http://localhost:8081 |
| Swagger UI | http://localhost:8081/docs |
| OpenAPI JSON | http://localhost:8081/openapi.json |
| Healthcheck | http://localhost:8081/health |
| Grafana | http://localhost:3002 |
| OTLP HTTP | http://localhost:14318 |

### 8.4. Credenciales academicas

| Rol | Correo | Contrasena |
|---|---|---|
| Administrador | `admin@distribu.local` | `Admin1234!` |
| Cliente | `cliente@distribu.local` | `Cliente1234!` |

Grafana exige iniciar sesion con `admin` / `admin`; el acceso anonimo esta deshabilitado. Estas credenciales son exclusivamente locales y deben cambiarse fuera del entorno academico. Los puertos publicados se limitan a `127.0.0.1` para evitar exposicion en redes compartidas.

### 8.5. Uso de la interfaz web

1. Abrir `http://localhost:8081/`.
2. Pulsar uno de los accesos de demostracion para completar las credenciales.
3. Iniciar sesion como cliente para consultar productos, agregarlos al pedido, crear pedidos, confirmarlos o cancelarlos.
4. Iniciar sesion como administrador para acceder ademas al panel de creacion de productos y reposicion de stock.

El frontend guarda el token y el carrito en `sessionStorage`, por lo que se eliminan al cerrar la pestana. La API vuelve a validar cada operacion y no confia en los totales calculados por el navegador.

Vistas principales:

![Inicio de sesion](docs/screenshots/frontend-login.png)

![Catalogo y pedido](docs/screenshots/frontend-catalogo.png)

![Administracion](docs/screenshots/frontend-admin.png)

### 8.6. Detener, reiniciar y limpiar

```bash
# Detener conservando los datos
docker compose stop

# Volver a iniciar
docker compose start

# Detener y eliminar contenedores, conservando volumenes
docker compose down

# Eliminar tambien los datos de PostgreSQL y Grafana
docker compose down -v
```

## 9. Endpoints principales

| Metodo | Ruta | Acceso | Funcion |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Publico | Login JSON |
| POST | `/api/v1/auth/token` | Publico | Login para Swagger OAuth2 |
| GET | `/api/v1/auth/me` | Autenticado | Identidad actual |
| GET | `/api/v1/products` | Publico | Catalogo |
| GET | `/api/v1/products/{id}` | Autenticado | Detalle de producto |
| POST | `/api/v1/products` | ADMIN | Crear producto |
| POST | `/api/v1/products/{id}/stock` | ADMIN | Reponer stock |
| GET | `/api/v1/orders` | Autenticado | Pedidos visibles para el usuario |
| POST | `/api/v1/orders` | Autenticado | Crear pedido pendiente |
| GET | `/api/v1/orders/{id}` | Propietario o ADMIN | Consultar pedido |
| POST | `/api/v1/orders/{id}/confirm` | Propietario o ADMIN | Confirmacion transaccional |
| POST | `/api/v1/orders/{id}/cancel` | Propietario o ADMIN | Cancelar y devolver stock |

## 10. Pruebas y demostracion funcional

### 10.1. Prueba integral

Con los contenedores levantados:

```bash
python scripts/smoke_test.py
```

El script comprueba healthcheck, rechazo sin token, autenticacion, autorizacion por rol, creacion de producto, creacion de pedido y confirmacion con pago.

### 10.2. Pruebas unitarias

Dentro del contenedor de la API:

```bash
docker compose exec api pytest -q
```

### 10.3. Coleccion Postman

Importar:

```text
postman/DistribuStock.postman_collection.json
```

Ejecutar las carpetas en orden. La coleccion guarda tokens, producto y pedido en variables, y contiene pruebas para 401, 403, 404, 422, rollback y confirmacion exitosa.

Validacion automatizada opcional con Newman, si se tiene Node.js:

```bash
npx --yes newman run postman/DistribuStock.postman_collection.json --env-var base_url=http://localhost:8081
```

Resultado validado: 14 solicitudes y 14 aserciones aprobadas.

## 11. Explicacion de SOLID en el codigo

| Principio | Donde se aplica | Explicacion |
|---|---|---|
| S: Responsabilidad unica | `api/`, `services/`, `repositories/` | Las rutas validan HTTP, los servicios coordinan negocio y los repositorios acceden a datos. |
| O: Abierto/cerrado | `domain/payments.py` | Se agregan pasarelas al registro sin modificar `OrderService`. |
| L: Sustitucion de Liskov | `CashPaymentGateway` y `SimulatedCardPaymentGateway` | Ambas cumplen el contrato `PaymentGateway` y se prueban de forma intercambiable. |
| I: Segregacion de interfaces | `domain/interfaces.py` | Repositorios pequenos y especificos en lugar de una interfaz general de base de datos. |
| D: Inversion de dependencias | `OrderService`, `get_uow` y `dependencies.py` | El servicio depende de `UnitOfWork` y `PaymentGateway`, no de implementaciones concretas. |

## 12. Demostracion de ACID

El script `scripts/demo_acid.py` prepara datos unicos en cada ejecucion y valida las cuatro propiedades.

```bash
python scripts/demo_acid.py
```

### Atomicidad

El script crea un producto con stock 5 y un pedido por 2 unidades. La confirmacion usa `simulate_failure=true` para lanzar un error despues de modificar el stock y antes de registrar el pago.

Resultado esperado:

- HTTP 500 con codigo `SIMULATED_FAILURE`.
- El pedido permanece `PENDING`.
- El stock permanece en 5.
- No existe pago asociado.

Este escenario solo se activa cuando `DEMO_MODE=true`.

### Consistencia

Se intenta confirmar un pedido por 2 unidades de un producto que solo tiene 1.

Resultado esperado:

- HTTP 409 con codigo `INSUFFICIENT_STOCK`.
- El stock no cambia.
- La restriccion `stock >= 0` de PostgreSQL actua como barrera adicional.

### Aislamiento

El script crea un producto con una unidad y dos pedidos. Luego confirma ambos concurrentemente.

Resultado esperado:

- Una respuesta HTTP 200.
- Una respuesta HTTP 409.
- Stock final igual a 0, nunca negativo.

El servicio bloquea el pedido y los productos con `SELECT FOR UPDATE`. Los productos se bloquean en orden ascendente para reducir interbloqueos.

### Durabilidad

Al final del script se muestra el ID de un pedido confirmado. Para comprobar que sobrevive a un reinicio:

```bash
docker compose restart api db
docker compose ps
python scripts/demo_acid.py --verify-order ID_DEL_PEDIDO
```

Esperar a que la API vuelva a aparecer como `healthy`. El volumen `postgres_data` conserva los datos confirmados.

## 13. Autenticacion y autorizacion

Demostracion con Swagger:

1. Abrir `http://localhost:8081/docs`.
2. Pulsar `Authorize`.
3. En el formulario OAuth2, ingresar como `username` el correo `cliente@distribu.local` y como `password` la contrasena `Cliente1234!`. Dejar vacios los campos de cliente.
4. Swagger solicita el token a `/api/v1/auth/token` y lo envia como Bearer en las siguientes peticiones; no hay que pegar manualmente `Bearer TOKEN`.
5. Ejecutar `GET /api/v1/auth/me` y comprobar el acceso.
6. Intentar `POST /api/v1/products` como cliente y comprobar HTTP 403.
7. Pulsar `Authorize` y luego `Logout`; repetir una operacion protegida sin token y comprobar HTTP 401.

El endpoint `POST /api/v1/auth/login` tambien permite obtener un token en formato JSON para Postman o clientes externos.

Las contrasenas se almacenan con bcrypt. Los JWT incluyen sujeto, correo, rol y expiracion.

## 14. Manejo de excepciones

Todas las respuestas de error tienen esta estructura:

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Stock insuficiente para SKU-ACEITE: disponible 3, solicitado 10.",
    "trace_id": "identificador-de-la-traza"
  }
}
```

| HTTP | Codigo | Significado |
|---|---|---|
| 401 | `AUTHENTICATION_REQUIRED` | Falta token, es invalido o expiro. |
| 402 | `PAYMENT_REJECTED` | La pasarela rechazo el cobro. |
| 403 | `FORBIDDEN` | El rol no tiene permiso o el pedido es de otro cliente. |
| 404 | `NOT_FOUND` | Producto o pedido inexistente. |
| 409 | `INSUFFICIENT_STOCK` | No hay existencias suficientes. |
| 409 | `CONFLICT` | Estado u operacion incompatible. |
| 422 | `VALIDATION_ERROR` | El cuerpo no cumple el contrato Pydantic. |
| 422 | `AMOUNT_LIMIT_EXCEEDED` | El total excede la precision monetaria de la base de datos. |
| 500 | `SIMULATED_FAILURE` | Fallo academico para demostrar rollback. |
| 500 | `INTERNAL_ERROR` | Error inesperado, sin exponer detalles internos al cliente. |

## 15. Observabilidad

### Logs

Los logs salen por stdout y tambien se envian a Loki:

```bash
docker compose logs -f api
```

En Grafana, abrir `Explore`, seleccionar Loki y usar:

```logql
{service_name="distribu-stock-api"}
```

Solo errores, filtrando los metadatos estructurados de OTLP:

```logql
{service_name="distribu-stock-api"} | severity_text="ERROR"
```

Los logs por stdout conservan el formato JSON completo. En Loki, el cuerpo contiene el mensaje y el contexto se consulta como metadatos estructurados.

### Metricas

En `Explore`, seleccionar Prometheus. Indicadores disponibles:

```promql
sum(orders_confirmed_total)
sum(orders_failed_total)
sum(rate(http_requests_total[5m]))
```

Si Grafana muestra una variacion del nombre por la conversion OTLP, usar el explorador de metricas y buscar `orders_confirmed`, `orders_failed`, `orders_confirmation_duration` o `http_requests`.

### Trazas

En `Explore`, seleccionar Tempo y buscar el servicio `distribu-stock-api`. La confirmacion genera el span `orders.confirm`, spans HTTP y spans de consultas SQLAlchemy.

Para correlacionar un error:

1. Ejecutar la confirmacion con `simulate_failure=true`.
2. Copiar el `trace_id` de la respuesta.
3. Buscar ese identificador en Tempo o filtrar los logs con `{service_name="distribu-stock-api"} | trace_id="TRACE_ID"`.

El dashboard `DistribuStock - Observabilidad` se aprovisiona automaticamente al abrir Grafana.

## 16. Relacion con los ejercicios previos

- La practica de tienda distribuida aporto la instrumentacion OpenTelemetry, Grafana LGTM, healthchecks y simulacion de escenarios.
- El deber de autenticacion aporto el patron de dependencias para proteger rutas y validar roles.
- Los ejercicios JWT aportaron la base para una autenticacion local sencilla y adecuada para Postman.
- Los ejercicios ACID aportaron los escenarios de fallo despues del debito, restricciones y concurrencia.
- Los ejercicios Pydantic aportaron validacion de contratos, logs estructurados y propagacion de contexto.
- La practica Compose aporto el uso de base de datos con volumen persistente.

La diferencia principal es que ahora la informacion se persiste, las operaciones se ejecutan dentro de transacciones reales y la estructura aplica SOLID de forma explicita.

## 17. Consideraciones de seguridad

- No versionar `.env` ni credenciales reales.
- Cambiar `JWT_SECRET_KEY` y las contrasenas antes de cualquier despliegue externo.
- Desactivar `DEMO_MODE` fuera del entorno academico para impedir fallos simulados.
- El pago es una simulacion y no procesa tarjetas reales.
- Los valores de demostracion no constituyen una configuracion de produccion.
- Con `APP_ENV=production`, la aplicacion rechaza arrancar si detecta la clave JWT academica, la contrasena academica de PostgreSQL, `DEMO_MODE=true` o `SEED_DEMO_DATA=true`.
- El esquema se crea con `create_all()` y no incluye migraciones. Si se modifica el modelo en el entorno academico, ejecutar `docker compose down -v` antes de volver a levantarlo para recrear el volumen.

## 18. Checklist de la exposicion

| Actividad | Evidencia |
|---|---|
| Mostrar configuracion Docker | `Dockerfile` y `docker-compose.yml`. |
| Levantar el sistema en vivo | `docker compose up --build -d` y `docker compose ps`. |
| Mostrar requisitos funcionales | Seccion 2 y endpoints de la seccion 9. |
| Demostracion funcional web | Interfaz en `/`: login, catalogo, carrito, confirmacion y administracion. |
| Autenticacion exitosa | Login de administrador o cliente. |
| Acceso valido protegido | `GET /api/v1/auth/me` con token. |
| Rechazo sin autenticacion | HTTP 401 en Postman o Swagger. |
| Demostrar ACID | `python scripts/demo_acid.py` y reinicio para durabilidad. |
| Demostrar excepciones | Respuestas 401, 403, 404, 409, 422 y 500 controlado. |
| Mostrar logs, metricas y trazas | Grafana, Loki, Prometheus y Tempo. |
| Explicar SOLID | Seccion 11 y comentarios del codigo fuente. |
| Explicar decisiones tecnicas | Seccion 5 y transaccion de `app/services/order_service.py`. |
