const toast = document.querySelector("#toast");
let toastTimer;
let statsErrorShown = false;

function showToast(message, type) {
  clearTimeout(toastTimer);
  toast.textContent = message;
  toast.className = `toast toast--${type} toast--visible`;
  toastTimer = setTimeout(() => {
    toast.classList.remove("toast--visible");
  }, 4000);
}

function setBusy(form, busy) {
  const button = form.querySelector("button[type='submit']");
  button.disabled = busy;
  button.textContent = busy ? "Enviando…" : button.dataset.label;
}

document.querySelectorAll("form button[type='submit']").forEach((button) => {
  button.dataset.label = button.textContent;
});

function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

async function readJson(response) {
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || "Error desconocido");
  }
  return data;
}

async function send(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  const data = await readJson(response);
  return data.accepted_count ?? 1;
}

document.querySelector("#single-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = formData(form);
  data.processing_ms = Number(data.processing_ms);
  setBusy(form, true);
  try {
    await send("/api/orders", data);
    showToast("Pedido enviado correctamente.", "success");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(form, false);
  }
});

document.querySelector("#batch-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = formData(form);
  data.count = Number(data.count);
  data.processing_ms = Number(data.processing_ms);
  data.error_every = Number(data.error_every);
  setBusy(form, true);
  try {
    const accepted = await send("/api/orders/batch", data);
    showToast(`Lote enviado: ${accepted} pedidos aceptados.`, "success");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(form, false);
  }
});

async function refreshStats() {
  if (document.hidden) {
    return;
  }
  try {
    const response = await fetch("/api/stats");
    const data = await readJson(response);
    const ready = data.queues["orders.ready"] || {};
    const dead = data.queues["orders.dead"] || {};
    document.querySelector("#ready").textContent = ready.ready ?? "?";
    document.querySelector("#unacked").textContent = ready.unacked ?? "?";
    document.querySelector("#consumers").textContent = ready.consumers ?? "?";
    document.querySelector("#dead").textContent = dead.total ?? "?";
    statsErrorShown = false;
  } catch (_) {
    if (!statsErrorShown) {
      showToast("No se pudo consultar el estado de RabbitMQ.", "error");
      statsErrorShown = true;
    }
  }
}

refreshStats();
setInterval(refreshStats, 1000);
