#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Un TV de mentira para probar el panel sin tocar el TV real.

    docker compose exec -it panel python herramientas/tv_simulado.py

Pide un código, espera a que lo escribas en el panel, confirma como si fuera el PIN y envía una
semana de uso inventado. Guarda su clave solo en memoria: al cerrarlo, el TV queda sin conexión.
"""

import argparse
import base64
import hashlib
import json
import random
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, timedelta

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

# La versión de TV Timer que se imita
VERSION = "3.47.10"

APPS = [
    ("com.google.android.youtube.tv", "YouTube"),
    ("com.netflix.ninja", "Netflix"),
    ("com.disney.disneyplus", "Disney+"),
]


class TvSimulado:
    def __init__(self, servidor, modelo="TV simulado"):
        self.servidor, self.modelo = servidor.rstrip("/"), modelo
        self.clave = ec.generate_private_key(ec.SECP256R1())
        self.id, self.ms = None, 0

    def publica(self):
        der = self.clave.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
        return base64.b64encode(der).decode()

    def cabeceras(self, ruta, cuerpo, ms=None):
        self.ms = ms or max(self.ms + 1, int(time.time() * 1000))
        base = "\n".join(
            ("v2", "POST", ruta, str(self.ms), self.id, hashlib.sha256(cuerpo).hexdigest())
        )
        firma = self.clave.sign(base.encode(), ec.ECDSA(hashes.SHA256()))
        return {
            "X-TVTimer-Id": self.id,
            "X-TVTimer-Hora": str(self.ms),
            "X-TVTimer-Firma": base64.b64encode(firma).decode(),
        }

    def enviar(self, ruta, datos, firmar=True):
        cuerpo = json.dumps(datos).encode()
        cab = {"Content-Type": "application/json"} | (
            self.cabeceras(ruta, cuerpo) if firmar else {}
        )
        r = urllib.request.Request(self.servidor + ruta, cuerpo, cab)  # noqa: S310
        with urllib.request.urlopen(r, timeout=10) as f:  # noqa: S310
            return json.load(f)

    def pedir(self):
        r = self.enviar(
            "/v1/vinculos",
            {"clave": self.publica(), "modelo": self.modelo, "version": VERSION},
            False,
        )
        self.id = r["id"]
        return r

    def consultar(self):
        return self.enviar("/v1/vinculos/consultar", {})

    def confirmar(self, numero):
        return self.enviar("/v1/vinculos/confirmar", {"numero": numero})

    def informar(self, resumen):
        return self.enviar("/v1/tv/estado", resumen)


def resumen(dia, minutos, limite=120, bloqueo="ninguno", eventos=()):
    """minutos: lista en el orden de APPS"""
    total = sum(minutos) * 60
    return {
        "esquema": 1,
        "id": str(uuid.uuid4()),
        "enviado": int(time.time()),
        "version": VERSION,
        "dia": str(dia),
        "app_actual": APPS[0][0],
        "bloqueo": bloqueo,
        "tv": {"usado_s": total, "limite_s": None if limite is None else limite * 60},
        "ciclo": {"activo": False, "usado_s": 0, "restante_s": 0},
        "apps": [
            {"paquete": p, "nombre": n, "usado_s": m * 60, "limite_s": None, "pausas": 0}
            for (p, n), m in zip(APPS, minutos, strict=False)
        ],
        "eventos": list(eventos),
    }


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--servidor", default="http://127.0.0.1:8000")
    tv = TvSimulado(a.parse_args().servidor)
    r = tv.pedir()
    print(f"\n  Código: {r['codigo']}\n  Escríbelo en {r['entrar_en']}/agregar\n", flush=True)
    while (e := tv.consultar())["estado"] == "esperando":
        time.sleep(3)
    print(f"  Cuenta: {e['correo']}, {e['familia']}\n  Número: {e['numero']}")
    input("  Si coincide con el de la página, pulsa Enter (en el TV real aquí va el PIN) ")
    tv.confirmar(e["numero"])
    azar = random.Random(7)  # noqa: S311
    for n in range(6, 0, -1):
        tv.informar(resumen(date.today() - timedelta(days=n), [azar.randint(5, 40) for _ in APPS]))
    minutos = [20, 15, 10]
    evento = {
        "id": str(uuid.uuid4()),
        "t": int(time.time()),
        "tipo": "extra",
        "motivo": "manual",
        "minutos": 15,
    }
    print("  Vinculado. Envía cada minuto; Ctrl+C para apagarlo.")
    try:
        while True:
            tv.informar(resumen(date.today(), minutos, eventos=[evento]))
            time.sleep(60)
            minutos[0] += 1
    except KeyboardInterrupt:
        print("\n  TV simulado apagado.")
    except urllib.error.HTTPError as x:
        print(f"\n  El panel respondió {x.code}: {x.read().decode()}")


if __name__ == "__main__":
    main()
