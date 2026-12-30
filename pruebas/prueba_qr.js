// SPDX-License-Identifier: AGPL-3.0-or-later
// El código del QR llega a «Agregar TV» aunque antes haya que ingresar. Usa el panel.js real con
// lo mínimo de un navegador.   node pruebas/prueba_qr.js
"use strict";
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const guion = fs.readFileSync(path.join(__dirname, "../tv/static/tv/panel.js"), "utf8");

/** Abre una página de la misma pestaña y devuelve lo que quedó en el campo del código. */
function abrir(pestana, hash, conCampo, valor = "") {
  const campo = conCampo ? { value: valor, addEventListener() {} } : null;
  vm.runInNewContext(guion, {
    document: {
      querySelector: () => null,
      querySelectorAll: () => [],
      getElementById: (id) => (id === "codigo" ? campo : null),
    },
    location: { hash, pathname: "/agregar" },
    history: { replaceState() {} },
    sessionStorage: {
      getItem: (k) => pestana.get(k) ?? null,
      setItem: (k, v) => pestana.set(k, v),
      removeItem: (k) => pestana.delete(k),
    },
    window: {},
  });
  return campo?.value;
}

const p = new Map();
assert.equal(abrir(p, "#BCDFGHJK", true), "BCDF-GHJK", "con la sesión abierta");
abrir(p, "#BCDFGHJK", false); // la página de ingreso
abrir(p, "", false); // el segundo factor
assert.equal(abrir(p, "", true), "BCDF-GHJK", "después de ingresar");
assert.equal(abrir(p, "", true), "", "el código se usa una sola vez");
abrir(p, "#contenido", false); // el enlace «Ir al contenido»
assert.equal(abrir(p, "", true), "", "otro ancla no es un código");
abrir(p, "#BCDFGHJK", false);
assert.equal(abrir(p, "", true, "LMNP-QRST"), "LMNP-QRST", "no pisa lo que se escribió");
console.log("Código del QR: todo bien");
