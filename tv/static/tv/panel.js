// SPDX-License-Identifier: AGPL-3.0-or-later
"use strict";

// Trae solo la parte que cambia. Sin JavaScript la página funciona igual al recargar.
const vivo = document.querySelector("[data-refrescar]");
if (vivo) {
  setInterval(async () => {
    if (document.hidden || document.getElementById("vivo").contains(document.activeElement)) return;
    try {
      const r = await fetch(location.href, { redirect: "error" });
      if (!r.ok) return;
      const nuevo = new DOMParser().parseFromString(await r.text(), "text/html").getElementById("vivo");
      if (nuevo) document.getElementById("vivo").replaceWith(nuevo);
    } catch { /* sin red: se intenta en la próxima vuelta */ }
  }, vivo.dataset.refrescar * 1000);
}

const imprimir = document.querySelector("[data-imprimir]");
if (imprimir) {
  imprimir.hidden = false;
  imprimir.addEventListener("click", () => print());
}

for (const f of document.querySelectorAll("form[data-confirmar]"))
  f.addEventListener("submit", (e) => { if (!confirm(f.dataset.confirmar)) e.preventDefault(); });

// Quien apunta la cámara al QR sin haber entrado pasa antes por el ingreso, que pierde lo que va
// tras «#»: el código espera en esta pestaña hasta llegar a «Agregar TV».
const codigo = document.getElementById("codigo");
const delQr = /^#[A-Za-z]{8}$/.test(location.hash) && location.hash;
if (delQr && !codigo) sessionStorage.setItem("codigo", delQr);
if (codigo) {
  const poner = (t) => {
    const v = t.toUpperCase().replace(/[^A-Z]/g, "").slice(0, 8);
    codigo.value = v.length > 4 ? v.slice(0, 4) + "-" + v.slice(4) : v;
  };
  codigo.addEventListener("input", () => poner(codigo.value));
  const traido = delQr || sessionStorage.getItem("codigo");
  sessionStorage.removeItem("codigo");
  if (traido) {
    if (!codigo.value) poner(traido);
    history.replaceState(null, "", location.pathname);
  }
}

const espera = document.querySelector("[data-esperar]");
if (espera) {
  const reloj = setInterval(async () => {
    try {
      const d = await (await fetch(espera.dataset.esperar)).json();
      if (d.listo || d.vencido) { clearInterval(reloj); location.reload(); }
    } catch { /* se intenta otra vez */ }
  }, 2000);
}

// Con certificado propio, el TV muestra estos mismos 16 caracteres (RedPanel.huella en la app).
const huella = document.querySelector("[data-huella]");
if (huella && window.crypto?.subtle) {
  (async () => {
    const pem = await (await fetch(huella.dataset.huella)).text();
    const der = Uint8Array.from(atob(pem.replace(/-----[^-]+-----|\s/g, "")), (c) => c.charCodeAt(0));
    const h = new Uint8Array(await crypto.subtle.digest("SHA-256", der));
    const hex = Array.from(h.slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("").toUpperCase();
    huella.querySelector("b").textContent = hex.match(/.{4}/g).join(" ");
    huella.hidden = false;
  })().catch(() => { /* el número y el correo siguen a la vista */ });
}
