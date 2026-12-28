# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aislamiento entre familias, cabeceras, límites de uso y auditoría."""

import ipaddress
import time
from contextlib import contextmanager

from django.core.cache import cache
from django.db import connection, transaction

CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; "
    "frame-ancestors 'none'"
)


class Cabeceras:
    def __init__(self, siguiente):
        self.siguiente = siguiente

    def __call__(self, request):
        r = self.siguiente(request)
        r["Content-Security-Policy"] = CSP
        r["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if not request.path.startswith("/est/"):
            r["Cache-Control"] = "no-store"
        return r


@contextmanager
def alcance(familia=None, tv=None, operador=False):
    """Abre una transacción y dice a PostgreSQL qué filas puede ver.

    Los valores duran solo esa transacción (SET LOCAL), así que no pasan a la siguiente petición
    cuando la conexión vuelve al grupo. Fuera de aquí, las tablas con datos de TV devuelven cero
    filas. No se debe anidar: cada llamada reemplaza a la anterior.
    """
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute(
                "SELECT set_config('app.familia', %s, true), set_config('app.tv', %s, true),"
                " set_config('app.operador', %s, true)",
                [str(familia or ""), str(tv or ""), "si" if operador else ""],
            )
        yield


def ip(request):
    """La dirección que pone Caddy, que descarta la que envíe el cliente.

    En IPv6 una sola conexión dispone de miles de millones de direcciones: se cuenta su red /64.
    """
    d = request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR", "")
    try:
        a = ipaddress.ip_address(d.partition("%")[0])
    except ValueError:
        return ""
    if a.version == 6 and not a.ipv4_mapped:
        return str(ipaddress.ip_network((a, 64), strict=False).network_address)
    return str(a.ipv4_mapped if a.version == 6 else a)


def excedido(clave, maximo, segundos):
    """True si «clave» ya se usó «maximo» veces en la ventana actual."""
    k = f"limite:{clave}:{int(time.time() // segundos)}"
    cache.add(k, 0, segundos)
    try:
        return cache.incr(k) > maximo
    except ValueError:  # venció justo entre las dos llamadas
        return False


def auditar(accion, request=None, familia=None, detalle="", usuario=None):
    from .models import Auditoria

    u = usuario or (request.user if request and request.user.is_authenticated else None)
    Auditoria.objects.create(
        accion=accion,
        familia=getattr(familia, "pk", familia),
        usuario=getattr(u, "pk", None),
        correo=getattr(u, "email", ""),
        ip=ip(request) if request else "",
        detalle=detalle[:300],
    )
