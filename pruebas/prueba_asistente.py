#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Maneja el asistente como una persona, en una terminal de mentira. Borra lo que instala.

sudo python3 pruebas/prueba_asistente.py      (en una copia sin .env; necesita pexpect)
"""

import http.server
import os
import pathlib
import subprocess
import sys
import threading

import pexpect

RAIZ = pathlib.Path(__file__).resolve().parent.parent
os.chdir(RAIZ)
if pathlib.Path(".env").exists():
    sys.exit("Ya hay una instalación aquí: esta prueba la borraría.")
HTTP, HTTPS = os.environ.get("P_HTTP", "18080"), os.environ.get("P_HTTPS", "18443")


def abrir():
    p = pexpect.spawn(
        "./asistente.sh",
        encoding="utf-8",
        timeout=20,
        dimensions=(50, 110),
        env={**os.environ, "NO_COLOR": "1"},
    )
    p.logfile_read = sys.stdout
    return p


def r(p, espera, respuesta, **k):
    p.expect_exact(espera, **k)
    p.sendline(respuesta)


def env():
    pares = (x.split("=", 1) for x in open(".env").read().splitlines() if "=" in x and x[0] != "#")
    return dict(pares)


# Como al clonar con un usuario normal y ejecutar con sudo
os.chown(".", 1000, 1000)
if pathlib.Path("copias").exists():
    os.chown("copias", 1000, 1000)

# Los puertos normales ocupados, para ver que lo detecta y propone otros
ocupados = []
for n in (80, 443):
    try:
        ocupados.append(
            http.server.HTTPServer(("127.0.0.1", n), http.server.BaseHTTPRequestHandler)
        )
    except OSError:
        pass  # ya lo usa otro programa, que sirve igual
for s in ocupados:
    threading.Thread(target=s.serve_forever, daemon=True).start()

try:
    # Salir a la mitad no deja nada
    p = abrir()
    p.expect_exact("Elige una opción")
    p.sendintr()
    p.expect_exact("Saliste del asistente")
    p.expect(pexpect.EOF)
    assert not pathlib.Path(".env").exists()

    # Respuestas malas, volver atrás, correo con caracteres difíciles e instalar
    p = abrir()
    r(p, "Elige una opción", "7")
    r(p, "Escribe un número del 1 al 2", "2")
    r(p, "Elige una opción [2]", "1")
    r(p, "IP o nombre", "http://malo")
    r(p, "sin http:// ni puerto", "localhost.localdomain")
    r(p, "Otro puerto para HTTP", "443")
    r(p, "El puerto 443 lo usa", HTTP)
    r(p, "Otro puerto para HTTPS", HTTPS)
    r(p, "Zona horaria", "America/Inventada")
    r(p, "Esa zona no existe", "America/Lima")
    r(p, "correo ahora? [S/n]", "")
    r(p, "Servidor SMTP", "smtp.invalid")
    r(p, "Puerto [587]", "")
    r(p, "Usuario", "ana@ejemplo.com")
    r(p, "Contraseña", "it's")
    r(p, "comilla simple", 'a$b#c "d" é')
    r(p, "remitente [ana@ejemplo.com]", "")
    r(p, "sin código de registro?", "n")
    p.expect_exact("varias familias")
    r(p, "Elige una opción", "2")  # cambiar las respuestas
    r(p, "Elige una opción", "1")
    r(p, "Elige una opción [1]", "1")
    r(p, "IP o nombre", "localhost")
    r(p, "Otro puerto para HTTP", HTTP)
    r(p, "Otro puerto para HTTPS", HTTPS)
    r(p, "Zona horaria [America/Lima]", "")
    r(p, "correo ahora? [s/N]", "s")
    r(p, "Servidor SMTP [smtp.invalid]", "")
    r(p, "Puerto [587]", "")
    r(p, "Usuario [ana@ejemplo.com]", "")
    r(p, "Contraseña", 'a$b#c "d" é')
    r(p, "remitente", "")
    p.expect_exact("una familia")
    r(p, "Elige una opción", "1")
    p.expect_exact("✓ Servidor instalado y en marcha", timeout=900)
    p.expect_exact(f"https://localhost:{HTTPS}")
    r(p, "correo de prueba?", "s")
    r(p, "envío la prueba?", "ana@ejemplo.com")
    p.expect_exact("No se pudo enviar", timeout=60)
    p.expect(pexpect.EOF)
    p.close()
    assert p.exitstatus == 0
    e = env()
    assert (e["MODO"], e["HTTPS"], e["ZONA"], e["REGISTRO"]) == (
        "casa", "propio", "America/Lima", "codigo")  # fmt: skip
    assert pathlib.Path(".env").stat().st_mode & 0o777 == 0o600
    clave = subprocess.run(
        ["docker", "compose", "exec", "-T", "panel", "printenv", "CORREO_CLAVE"],
        capture_output=True, text=True, check=True).stdout.rstrip("\n")  # fmt: skip
    assert clave == 'a$b#c "d" é', clave

    # El menú, ya instalado
    p = abrir()
    p.expect_exact("✓ panel")
    r(p, "Elige una opción [9]", "1")
    p.expect_exact(e["CODIGO_REGISTRO"])
    r(p, "Elige una opción [9]", "2")
    p.expect_exact("✓ Copia guardada", timeout=60)
    r(p, "Elige una opción [9]", "3")
    r(p, "Elige una opción [1]", "1")
    r(p, "Escribe RESTAURAR", "no")
    p.expect_exact("No se cambió nada")
    r(p, "Elige una opción [9]", "3")
    r(p, "Elige una opción [1]", "1")
    r(p, "Escribe RESTAURAR", "RESTAURAR")
    p.expect_exact("✓ Copia restaurada", timeout=60)
    p.expect_exact("✓ Cambios aplicados", timeout=90)
    r(p, "Elige una opción [9]", "5")
    r(p, "Elige una opción [4]", "2")
    r(p, "Correo de la cuenta", "nadie@ejemplo.com")
    p.expect_exact("No hay una cuenta con ese correo", timeout=30)
    r(p, "Elige una opción [9]", "8")
    p.expect_exact("✓ Servidor reiniciado", timeout=90)
    r(p, "Elige una opción [9]", "")
    p.expect(pexpect.EOF)
    print("\nAsistente: todo bien")
finally:
    subprocess.run(["docker", "compose", "down", "-v"], capture_output=True)
    for f in [".env", *pathlib.Path("copias").glob("panel-*")]:
        pathlib.Path(f).unlink(missing_ok=True)
