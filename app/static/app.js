/*
 * Cliente web de DistribuStock.
 *
 * La interfaz no duplica reglas de negocio: valida lo basico para mejorar la
 * experiencia, pero el backend sigue siendo la autoridad sobre stock,
 * autenticacion, autorizacion y transacciones.
 */

const STORAGE_KEYS = {
  token: "distribustock.token",
  user: "distribustock.user",
  cart: "distribustock.cart",
};

const VIEW_CONTENT = {
  catalog: {
    eyebrow: "Operacion",
    title: "Catalogo y pedidos",
    subtitle: "Selecciona productos para preparar un pedido.",
  },
  orders: {
    eyebrow: "Seguimiento",
    title: "Historial de pedidos",
    subtitle: "Consulta, confirma o cancela tus operaciones.",
  },
  admin: {
    eyebrow: "Configuracion",
    title: "Administracion",
    subtitle: "Gestiona el catalogo y las entradas de inventario.",
  },
};

const state = {
  token: sessionStorage.getItem(STORAGE_KEYS.token),
  user: readStoredJson(STORAGE_KEYS.user, null),
  cart: readStoredJson(STORAGE_KEYS.cart, {}),
  products: [],
  orders: [],
  currentView: "catalog",
};

let healthTimer = null;

const moneyFormatter = new Intl.NumberFormat("es-EC", {
  style: "currency",
  currency: "USD",
});

function readStoredJson(key, fallback) {
  try {
    const value = sessionStorage.getItem(key);
    return value ? JSON.parse(value) : fallback;
  } catch {
    return fallback;
  }
}

function storeJson(key, value) {
  sessionStorage.setItem(key, JSON.stringify(value));
}

function byId(id) {
  return document.getElementById(id);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function initials(value) {
  return String(value || "US")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function formatMoney(value) {
  return moneyFormatter.format(Number(value || 0));
}

function formatDate(value) {
  if (!value) return "Sin fecha";
  return new Intl.DateTimeFormat("es-EC", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function notify(message, type = "info", traceId = "") {
  const region = byId("toast-region");
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;

  const text = document.createElement("span");
  text.textContent = message;
  toast.appendChild(text);

  if (traceId) {
    const trace = document.createElement("small");
    trace.textContent = `Trace ID: ${traceId}`;
    toast.appendChild(trace);
  }

  region.appendChild(toast);
  window.setTimeout(() => toast.remove(), 6000);
}

function reportError(error, fallback = "No se pudo completar la operacion.") {
  const message = error instanceof Error && error.message ? error.message : fallback;
  notify(message, "error", error?.traceId || "");
}

async function api(path, options = {}) {
  const { method = "GET", body, authenticated = true } = options;
  const headers = { Accept: "application/json" };

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (authenticated && state.token) {
    headers.Authorization = `Bearer ${state.token}`;
  }

  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("No se pudo conectar con la API. Verifica que los contenedores esten activos.");
  }

  const raw = await response.text();
  let payload = null;
  if (raw) {
    try {
      payload = JSON.parse(raw);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && authenticated && path !== "/api/v1/auth/login") {
      expireSession();
    }
    const apiError = payload?.error;
    const error = new Error(
      apiError?.message || `La solicitud termino con estado ${response.status}.`,
    );
    error.status = response.status;
    error.traceId = apiError?.trace_id || "";
    throw error;
  }

  return payload;
}

function expireSession() {
  sessionStorage.removeItem(STORAGE_KEYS.token);
  sessionStorage.removeItem(STORAGE_KEYS.user);
  state.token = null;
  state.user = null;
  showLogin();
}

function showLogin() {
  byId("app-shell").classList.add("hidden");
  byId("login-view").classList.remove("hidden");
}

function showApplication() {
  byId("login-view").classList.add("hidden");
  byId("app-shell").classList.remove("hidden");

  const name = state.user?.full_name || "Usuario";
  byId("user-name").textContent = name;
  byId("user-role").textContent = state.user?.role || "CLIENTE";
  byId("user-avatar").textContent = initials(name);
  byId("admin-nav").classList.toggle("hidden", state.user?.role !== "ADMIN");
}

function setView(viewName) {
  if (viewName === "admin" && state.user?.role !== "ADMIN") {
    return;
  }

  state.currentView = viewName;
  document.querySelectorAll(".view").forEach((view) => {
    view.classList.toggle("hidden", view.id !== `view-${viewName}`);
  });
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.view === viewName);
  });

  const content = VIEW_CONTENT[viewName];
  byId("view-eyebrow").textContent = content.eyebrow;
  byId("view-title").textContent = content.title;
  byId("view-subtitle").textContent = content.subtitle;
}

function productStockBadge(product) {
  if (product.stock === 0) {
    return '<span class="stock-badge empty">Sin stock</span>';
  }
  if (product.stock <= 3) {
    return `<span class="stock-badge low">${product.stock} disponibles</span>`;
  }
  return `<span class="stock-badge">${product.stock} disponibles</span>`;
}

function productCard(product) {
  const disabled = product.stock === 0 ? "disabled" : "";
  return `
    <article class="product-card">
      <div class="product-top">
        <span class="product-monogram">${escapeHtml(initials(product.name))}</span>
        ${productStockBadge(product)}
      </div>
      <h3>${escapeHtml(product.name)}</h3>
      <p class="product-sku">SKU: ${escapeHtml(product.sku)}</p>
      <p class="product-price">${formatMoney(product.price)}</p>
      <div class="product-actions">
        <input
          id="quantity-${product.id}"
          type="number"
          min="1"
          max="${Math.min(product.stock, 10000)}"
          value="1"
          aria-label="Cantidad de ${escapeHtml(product.name)}"
          ${disabled}
        >
        <button
          class="button button-primary"
          type="button"
          data-add-product="${product.id}"
          ${disabled}
        >Agregar</button>
      </div>
    </article>
  `;
}

function renderProducts() {
  const search = byId("product-search").value.trim().toLowerCase();
  const visibleProducts = state.products.filter((product) => (
    product.name.toLowerCase().includes(search)
    || product.sku.toLowerCase().includes(search)
  ));

  byId("product-grid").innerHTML = visibleProducts.map(productCard).join("");
  byId("empty-products").classList.toggle("hidden", visibleProducts.length > 0);
  byId("stat-products").textContent = String(state.products.length);
  byId("stat-stock").textContent = String(
    state.products.reduce((total, product) => total + product.stock, 0),
  );
}

function saveCart() {
  storeJson(STORAGE_KEYS.cart, state.cart);
}

function renderCart() {
  const availableIds = new Set(state.products.map((product) => String(product.id)));
  for (const [productId, quantity] of Object.entries(state.cart)) {
    if (!availableIds.has(productId) || Number(quantity) <= 0) {
      delete state.cart[productId];
    }
  }

  const entries = Object.entries(state.cart);
  let total = 0;
  let count = 0;

  if (entries.length === 0) {
    byId("cart-items").innerHTML = '<div class="cart-empty">Agrega productos para preparar un pedido.</div>';
  } else {
    byId("cart-items").innerHTML = entries.map(([productId, rawQuantity]) => {
      const product = state.products.find((item) => String(item.id) === productId);
      const quantity = Math.min(Number(rawQuantity), product.stock);
      state.cart[productId] = quantity;
      const subtotal = Number(product.price) * quantity;
      total += subtotal;
      count += quantity;

      return `
        <article class="cart-item">
          <div class="cart-item-header">
            <strong>${escapeHtml(product.name)}</strong>
            <span>${formatMoney(subtotal)}</span>
          </div>
          <div class="cart-item-controls">
            <input
              type="number"
              min="1"
              max="${Math.min(product.stock, 10000)}"
              value="${quantity}"
              data-cart-quantity="${product.id}"
              aria-label="Cantidad de ${escapeHtml(product.name)} en el pedido"
            >
            <button class="remove-item" type="button" data-remove-product="${product.id}">
              Quitar
            </button>
          </div>
        </article>
      `;
    }).join("");
  }

  if (entries.length === 0) {
    total = 0;
    count = 0;
  }

  byId("cart-total").textContent = formatMoney(total);
  byId("stat-cart").textContent = String(count);
  byId("create-order-button").disabled = entries.length === 0;
  saveCart();
}

function statusLabel(status) {
  return {
    PENDING: "Pendiente",
    CONFIRMED: "Confirmado",
    CANCELLED: "Cancelado",
  }[status] || status;
}

function paymentLabel(method) {
  return { cash: "Efectivo", card: "Tarjeta" }[method] || method;
}

function orderCard(order) {
  const statusClass = order.status.toLowerCase();
  const items = order.items.map((item) => {
    const product = state.products.find((entry) => entry.id === item.product_id);
    const name = product?.name || `Producto ${item.product_id}`;
    return `
      <li>
        <span>${escapeHtml(name)} x ${item.quantity}</span>
        <strong>${formatMoney(item.subtotal)}</strong>
      </li>
    `;
  }).join("");

  const pendingActions = order.status === "PENDING" ? `
    <select id="payment-${order.id}" class="payment-select" aria-label="Metodo de pago">
      <option value="cash">Efectivo</option>
      <option value="card">Tarjeta</option>
    </select>
    <label class="simulate-option">
      <input id="simulate-${order.id}" type="checkbox">
      Simular fallo
    </label>
    <button class="button button-primary" type="button" data-confirm-order="${order.id}">
      Confirmar y pagar
    </button>
  ` : "";

  const cancelAction = order.status !== "CANCELLED" ? `
    <button class="button button-danger" type="button" data-cancel-order="${order.id}">
      ${order.status === "CONFIRMED" ? "Cancelar y reembolsar" : "Cancelar"}
    </button>
  ` : "";

  const paymentDetail = order.payment
    ? `${paymentLabel(order.payment.method)} - ${escapeHtml(order.payment.status)}`
    : "Sin pago registrado";

  return `
    <article class="order-card">
      <header class="order-header">
        <div>
          <h3 class="order-code">${escapeHtml(order.code)}</h3>
          <span class="order-date">${formatDate(order.created_at)}</span>
        </div>
        <span class="order-status ${statusClass}">${statusLabel(order.status)}</span>
      </header>
      <div class="order-body">
        <ul class="order-items">${items}</ul>
        <div class="order-total">
          <span>Total</span>
          <strong>${formatMoney(order.total)}</strong>
          <small>${paymentDetail}</small>
        </div>
      </div>
      <footer class="order-actions">
        ${pendingActions}
        ${cancelAction}
      </footer>
    </article>
  `;
}

function renderOrders() {
  byId("orders-list").innerHTML = state.orders.map(orderCard).join("");
  byId("empty-orders").classList.toggle("hidden", state.orders.length > 0);
}

function populateStockProducts() {
  const select = byId("stock-product");
  if (!select) return;
  select.innerHTML = state.products.map((product) => (
    `<option value="${product.id}">${escapeHtml(product.name)} - ${escapeHtml(product.sku)}</option>`
  )).join("");
}

async function refreshData() {
  const [products, orders] = await Promise.all([
    api("/api/v1/products", { authenticated: false }),
    api("/api/v1/orders"),
  ]);

  state.products = products;
  state.orders = orders;
  renderProducts();
  renderCart();
  renderOrders();
  populateStockProducts();
}

async function checkApiHealth() {
  const status = byId("api-status");
  try {
    const health = await api("/health", { authenticated: false });
    status.className = `status-pill ${health.status === "ok" ? "status-online" : "status-offline"}`;
    status.textContent = health.status === "ok" ? "API conectada" : "API degradada";
  } catch {
    status.className = "status-pill status-offline";
    status.textContent = "API sin conexion";
  }
}

function startHealthChecks() {
  checkApiHealth();
  if (healthTimer === null) {
    healthTimer = window.setInterval(checkApiHealth, 30000);
  }
}

function addProductToCart(productId) {
  const product = state.products.find((item) => item.id === Number(productId));
  if (!product || product.stock <= 0) return;

  const input = byId(`quantity-${product.id}`);
  const requested = Number.parseInt(input?.value || "1", 10);
  const quantity = Math.max(1, Number.isFinite(requested) ? requested : 1);
  const current = Number(state.cart[product.id] || 0);
  const next = Math.min(current + quantity, product.stock, 10000);

  if (next <= current) {
    notify("La cantidad solicitada alcanza el stock disponible.", "info");
    return;
  }

  state.cart[product.id] = next;
  renderCart();
  notify(`${product.name} agregado al pedido.`, "success");
}

async function createOrder() {
  const items = Object.entries(state.cart).map(([productId, quantity]) => ({
    product_id: Number(productId),
    quantity: Number(quantity),
  }));
  if (items.length === 0) return;

  const button = byId("create-order-button");
  button.disabled = true;
  button.textContent = "Creando pedido...";
  try {
    const order = await api("/api/v1/orders", {
      method: "POST",
      body: { items },
    });
    state.cart = {};
    saveCart();
    await refreshData();
    setView("orders");
    notify(`Pedido ${order.code} creado. Puedes confirmarlo cuando estes listo.`, "success");
  } catch (error) {
    reportError(error, "No se pudo crear el pedido.");
  } finally {
    button.textContent = "Crear pedido";
    button.disabled = Object.keys(state.cart).length === 0;
  }
}

async function confirmOrder(orderId, button) {
  const paymentMethod = byId(`payment-${orderId}`)?.value || "cash";
  const simulateFailure = byId(`simulate-${orderId}`)?.checked || false;

  button.disabled = true;
  button.textContent = "Procesando...";
  try {
    const order = await api(`/api/v1/orders/${orderId}/confirm`, {
      method: "POST",
      body: {
        payment_method: paymentMethod,
        simulate_failure: simulateFailure,
      },
    });
    await refreshData();
    notify(`Pedido ${order.code} confirmado correctamente.`, "success");
  } catch (error) {
    await refreshData();
    reportError(error, "No se pudo confirmar el pedido.");
  } finally {
    button.disabled = false;
    button.textContent = "Confirmar y pagar";
  }
}

async function cancelOrder(orderId, button) {
  const accepted = window.confirm(
    "Se cancelara el pedido. Si ya estaba confirmado, se devolvera el stock y se reembolsara el pago.",
  );
  if (!accepted) return;

  button.disabled = true;
  try {
    const order = await api(`/api/v1/orders/${orderId}/cancel`, { method: "POST" });
    await refreshData();
    notify(`Pedido ${order.code} cancelado.`, "success");
  } catch (error) {
    reportError(error, "No se pudo cancelar el pedido.");
  } finally {
    button.disabled = false;
  }
}

async function handleLogin(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = byId("login-button");
  const errorLabel = byId("login-error");
  const data = new FormData(form);

  button.disabled = true;
  button.textContent = "Ingresando...";
  errorLabel.textContent = "";

  try {
    const token = await api("/api/v1/auth/login", {
      method: "POST",
      authenticated: false,
      body: {
        email: data.get("email"),
        password: data.get("password"),
      },
    });
    state.token = token.access_token;
    sessionStorage.setItem(STORAGE_KEYS.token, state.token);

    state.user = await api("/api/v1/auth/me");
    storeJson(STORAGE_KEYS.user, state.user);
    showApplication();
    setView("catalog");
    await refreshData();
    notify("Sesion iniciada correctamente.", "success");
  } catch (error) {
    errorLabel.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Ingresar";
  }
}

function logout() {
  sessionStorage.removeItem(STORAGE_KEYS.token);
  sessionStorage.removeItem(STORAGE_KEYS.user);
  sessionStorage.removeItem(STORAGE_KEYS.cart);
  state.token = null;
  state.user = null;
  state.cart = {};
  showLogin();
}

async function handleProductForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);

  try {
    const product = await api("/api/v1/products", {
      method: "POST",
      body: {
        sku: String(data.get("sku")).trim(),
        name: String(data.get("name")).trim(),
        price: Number(data.get("price")),
        stock: Number(data.get("stock")),
      },
    });
    form.reset();
    await refreshData();
    notify(`Producto ${product.name} creado correctamente.`, "success");
  } catch (error) {
    reportError(error, "No se pudo crear el producto.");
  }
}

async function handleStockForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const productId = data.get("product_id");

  try {
    const product = await api(`/api/v1/products/${productId}/stock`, {
      method: "POST",
      body: {
        quantity: Number(data.get("quantity")),
        reason: String(data.get("reason")).trim(),
      },
    });
    form.reset();
    byId("stock-product").value = String(product.id);
    await refreshData();
    notify(`Stock de ${product.name} actualizado a ${product.stock} unidades.`, "success");
  } catch (error) {
    reportError(error, "No se pudo reponer el stock.");
  }
}

function bindEvents() {
  byId("login-form").addEventListener("submit", handleLogin);
  byId("logout-button").addEventListener("click", logout);
  byId("create-order-button").addEventListener("click", createOrder);
  byId("refresh-orders-button").addEventListener("click", async () => {
    try {
      await refreshData();
      notify("Pedidos actualizados.", "success");
    } catch (error) {
      reportError(error, "No se pudieron actualizar los pedidos.");
    }
  });
  byId("product-form").addEventListener("submit", handleProductForm);
  byId("stock-form").addEventListener("submit", handleStockForm);
  byId("product-search").addEventListener("input", renderProducts);

  document.addEventListener("click", (event) => {
    const demoButton = event.target.closest("[data-demo-user]");
    if (demoButton) {
      const admin = demoButton.dataset.demoUser === "admin";
      byId("login-email").value = admin ? "admin@distribu.local" : "cliente@distribu.local";
      byId("login-password").value = admin ? "Admin1234!" : "Cliente1234!";
      byId("login-error").textContent = "";
      return;
    }

    const viewButton = event.target.closest("[data-view]");
    if (viewButton) {
      setView(viewButton.dataset.view);
      return;
    }

    const addButton = event.target.closest("[data-add-product]");
    if (addButton) {
      addProductToCart(addButton.dataset.addProduct);
      return;
    }

    const removeButton = event.target.closest("[data-remove-product]");
    if (removeButton) {
      delete state.cart[removeButton.dataset.removeProduct];
      renderCart();
      return;
    }

    const confirmButton = event.target.closest("[data-confirm-order]");
    if (confirmButton) {
      confirmOrder(confirmButton.dataset.confirmOrder, confirmButton);
      return;
    }

    const cancelButton = event.target.closest("[data-cancel-order]");
    if (cancelButton) {
      cancelOrder(cancelButton.dataset.cancelOrder, cancelButton);
    }
  });

  document.addEventListener("change", (event) => {
    const input = event.target.closest("[data-cart-quantity]");
    if (!input) return;

    const productId = input.dataset.cartQuantity;
    const product = state.products.find((item) => String(item.id) === productId);
    if (!product) return;

    const requested = Number.parseInt(input.value, 10);
    const quantity = Math.max(1, Number.isFinite(requested) ? requested : 1);
    state.cart[productId] = Math.min(quantity, product.stock, 10000);
    renderCart();
  });
}

async function initialize() {
  bindEvents();
  startHealthChecks();

  if (!state.token) {
    showLogin();
    return;
  }

  try {
    state.user = await api("/api/v1/auth/me");
    storeJson(STORAGE_KEYS.user, state.user);
    showApplication();
    setView(state.currentView);
    await refreshData();
  } catch {
    showLogin();
  }
}

document.addEventListener("DOMContentLoaded", initialize);
