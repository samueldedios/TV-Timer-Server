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

for (const f of document.querySelectorAll("form[data-confirmar]"))
  f.addEventListener("submit", (e) => { if (!confirm(f.dataset.confirmar)) e.preventDefault(); });

const codigo = document.getElementById("codigo");
if (codigo) {
  const poner = (t) => {
    const v = t.toUpperCase().replace(/[^A-Z]/g, "").slice(0, 8);
    codigo.value = v.length > 4 ? v.slice(0, 4) + "-" + v.slice(4) : v;
  };
  codigo.addEventListener("input", () => poner(codigo.value));
  if (location.hash.length === 9) {
    poner(location.hash);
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
