# SPDX-License-Identifier: AGPL-3.0-or-later
"""API de los TV. Cada mensaje va firmado con ECDSA P-256; el servidor solo guarda claves públicas.

    base  = "v2", método, ruta, hora en ms, id y sha256 en hexadecimal del cuerpo, unidos con "\\n"
    firma = base64(ECDSA-SHA256(clave_privada_del_tv, base))

Cabeceras: X-TVTimer-Id, X-TVTimer-Hora y X-TVTimer-Firma. La hora debe ser mayor que la del mensaje
anterior: así un mensaje copiado no se puede repetir.
"""

import base64
import binascii
import hashlib
import logging
import secrets
import time
from datetime import UTC, datetime, timedelta
from functools import wraps
from uuid import UUID

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import load_der_public_key
from django.conf import settings
from django.core.mail import send_mail
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from pydantic import ValidationError

from .formularios import ALFABETO
from .mensajes import Confirmar, PedirVinculo, Resumen
from .models import Dia, Estado, Evento, Miembro, Persona, Rol, Tramo, Tv, Uso, Vinculo
from .seguridad import alcance, auditar, excedido, ip

log = logging.getLogger("tvtimer")
DESFASE_MS = 5 * 60 * 1000
MAX_APPS_DIA = 500
MAX_EVENTOS_DIA = 500
MAX_TRAMOS_DIA = 3000
MAX_PERSONAS = 100
# Lo más nuevo que entiende este panel; el TV envía el historial solo si ve un 2.
ESQUEMA = 2


class Rechazo(Exception):
    def __init__(self, codigo, motivo):
        self.codigo, self.motivo = codigo, motivo


def huella_codigo(codigo):
    return salted_hmac("tvtimer.vinculo", codigo, algorithm="sha256").hexdigest()


def ruta_api(f):
    """Errores en JSON, solo POST y sin CSRF: el TV se identifica con su firma, no con cookies."""

    @csrf_exempt
    @require_POST
    @wraps(f)
    def g(request, *a, **k):
        try:
            return JsonResponse(f(request, *a, **k))
        except Rechazo as e:
            # La hora ayuda al TV a saber si su reloj está mal.
            return JsonResponse(
                {"error": e.motivo, "hora_ms": int(time.time() * 1000)}, status=e.codigo
            )
        except ValidationError as e:
            campos = [".".join(map(str, x["loc"])) for x in e.errors()][:5]
            return JsonResponse({"error": "formato", "campos": campos}, status=422)

    return g


def leer_firma(request):
    try:
        ident = UUID(request.headers["X-TVTimer-Id"])
        hora = request.headers["X-TVTimer-Hora"]
        if not (hora.isascii() and hora.isdecimal() and len(hora) <= 15):
            raise ValueError
        ms = int(hora)
        firma = base64.b64decode(request.headers["X-TVTimer-Firma"], validate=True)
    except (KeyError, ValueError, binascii.Error):
        raise Rechazo(401, "firma") from None
    return ident, ms, firma


def comprobar(request, clave, ident, ms, firma):
    if abs(ms - time.time() * 1000) > DESFASE_MS:
        raise Rechazo(401, "hora")
    base = "\n".join(
        ("v2", request.method, request.path, str(ms), str(ident))
        + (hashlib.sha256(request.body).hexdigest(),)
    )
    try:
        load_der_public_key(bytes(clave)).verify(firma, base.encode(), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise Rechazo(401, "firma") from None


# --- Vincular -----------------------------------------------------------------------------------


@ruta_api
def pedir(request):
    # El TV dice «espera unos minutos»: con una ventana de una hora, ese aviso no se cumplía.
    if excedido(f"vinculo:{ip(request)}", 10, 60 * settings.VINCULO_MINUTOS):
        raise Rechazo(429, "espera")
    m = PedirVinculo.model_validate_json(request.body)
    try:
        der = base64.b64decode(m.clave, validate=True)
        clave = load_der_public_key(der)
    except (ValueError, binascii.Error, UnsupportedAlgorithm):
        raise Rechazo(422, "clave") from None
    if not isinstance(clave, ec.EllipticCurvePublicKey) or clave.curve.name != "secp256r1":
        raise Rechazo(422, "clave")
    ahora = timezone.now()
    Vinculo.objects.filter(vence__lt=ahora - timedelta(hours=1)).delete()
    if Vinculo.objects.filter(vence__gt=ahora).count() >= 5000:
        raise Rechazo(429, "espera")
    codigo = "".join(secrets.choice(ALFABETO) for _ in range(8))
    v = Vinculo.objects.create(
        codigo=huella_codigo(codigo),
        clave=der,
        modelo=m.modelo,
        version=m.version,
        vence=ahora + timedelta(minutes=settings.VINCULO_MINUTOS),
    )
    return {
        "id": str(v.id),
        "codigo": f"{codigo[:4]}-{codigo[4:]}",
        "vence_s": settings.VINCULO_MINUTOS * 60,
        "entrar_en": settings.ORIGEN,
        # Tras «#» el código no llega a los registros del servidor.
        "qr": f"{settings.ORIGEN}/agregar#{codigo}",
    }


def _vinculo(request):
    ident, ms, firma = leer_firma(request)
    v = Vinculo.objects.select_related("familia", "usuario").filter(id=ident).first()
    if not v or v.vence < timezone.now():
        raise Rechazo(410, "vencido")
    comprobar(request, v.clave, ident, ms, firma)
    if not Vinculo.objects.filter(id=ident, ultimo_ms__lt=ms).update(ultimo_ms=ms):
        raise Rechazo(409, "repetido")
    return v


@ruta_api
def consultar(request):
    v = _vinculo(request)
    if v.tv:
        return {"estado": "listo", "tv": str(v.tv)}
    if not v.familia:
        return {"estado": "esperando"}
    return {
        "estado": "confirmar",
        "familia": v.familia.nombre,
        "correo": v.usuario.email,
        "numero": v.numero,
        "nombre": v.nombre,
    }


@ruta_api
def confirmar(request):
    """El TV llama aquí solo después de comprobar el PIN del adulto."""
    v = _vinculo(request)
    m = Confirmar.model_validate_json(request.body)
    if v.tv:
        return {"tv": str(v.tv)}
    if not v.familia or v.familia.suspendida:
        raise Rechazo(409, "sin cuenta")
    if m.numero != v.numero:
        raise Rechazo(409, "numero")
    # Quien lo pidió puede haber perdido el permiso mientras tanto.
    if not Miembro.objects.filter(
        usuario=v.usuario, familia=v.familia, rol__in=(Rol.DUENO, Rol.ADULTO)
    ).exists():
        raise Rechazo(409, "sin cuenta")
    with alcance(familia=v.familia_id):
        if Tv.objects.count() >= settings.MAX_TV:
            raise Rechazo(409, "demasiados")
        tv = Tv.objects.create(
            id=v.id,
            familia=v.familia,
            nombre=v.nombre,
            modelo=v.modelo,
            version=v.version,
            clave=bytes(v.clave),
            ultimo_ms=v.ultimo_ms,
        )
        Vinculo.objects.filter(id=v.id).update(tv=tv.id)
        auditar("TV vinculado", request, v.familia, tv.nombre, usuario=v.usuario)
    if settings.CON_CORREO:
        send_mail(
            f"Se vinculó un TV a {v.familia.nombre}",
            f"«{tv.nombre}» ({tv.modelo}) ya aparece en tu cuenta.\n\n"
            f"Si no fuiste tú, entra a {settings.ORIGEN} y desvincúlalo.",
            None,
            [v.usuario.email],
            fail_silently=True,
        )
    return {"tv": str(tv.id)}


# --- TV vinculado -------------------------------------------------------------------------------


def _tv(request):
    ident, ms, firma = leer_firma(request)
    with alcance(tv=ident):
        tv = Tv.objects.select_related("familia").filter(id=ident).first()
        if not tv:
            raise Rechazo(410, "desvinculado")
        if tv.familia.suspendida:
            raise Rechazo(403, "suspendida")
    try:
        comprobar(request, tv.clave, ident, ms, firma)
        with alcance(tv=ident):
            if not Tv.objects.filter(id=ident, ultimo_ms__lt=ms).update(ultimo_ms=ms):
                raise Rechazo(409, "repetido")
    except Rechazo:
        if not excedido(f"rechazo:{ident}", 5, 60):
            with alcance(tv=ident):
                Tv.objects.filter(id=ident).update(rechazos=F("rechazos") + 1)
        raise
    return tv


@ruta_api
def estado(request):
    tv = _tv(request)
    if excedido(f"estado:{tv.id}", 60, 60):
        raise Rechazo(429, "espera")
    m = Resumen.model_validate_json(request.body)
    if abs((m.dia - timezone.localdate()).days) > 7:
        raise Rechazo(422, "dia")
    f, nombres = tv.familia_id, {a.paquete: a.nombre for a in m.apps}
    with alcance(familia=f):
        Tv.objects.filter(id=tv.id).update(visto=timezone.now(), version=m.version, rechazos=0)
        Estado.objects.update_or_create(
            tv_id=tv.id,
            defaults={
                "familia_id": f,
                "dia": m.dia,
                "app": m.app_actual,
                "app_nombre": nombres.get(m.app_actual, m.app_actual),
                "bloqueo": m.bloqueo,
                "usado": m.tv.usado_s,
                "limite": m.tv.limite_s,
                "ciclo_restante": m.ciclo.restante_s if m.ciclo.activo else None,
            },
        )
        Dia.objects.bulk_create(
            [
                Dia(
                    tv_id=tv.id,
                    familia_id=f,
                    dia=m.dia,
                    segundos=m.tv.usado_s,
                    limite=m.tv.limite_s,
                )
            ],
            update_conflicts=True,
            unique_fields=["tv", "dia"],
            update_fields=["segundos", "limite"],
        )
        # Por paquete: si el TV repitiera uno, el mismo INSERT tocaría dos veces una fila.
        usos = {a.paquete: a for a in m.apps if a.usado_s}
        ya = set(Uso.objects.filter(tv_id=tv.id, dia=m.dia).values_list("app", flat=True))
        if len(ya | usos.keys()) > MAX_APPS_DIA:
            raise Rechazo(422, "demasiadas apps")
        Uso.objects.bulk_create(
            [
                Uso(
                    tv_id=tv.id, familia_id=f, dia=m.dia, app=p, nombre=a.nombre, segundos=a.usado_s
                )
                for p, a in usos.items()
            ],
            update_conflicts=True,
            unique_fields=["tv", "dia", "app"],
            update_fields=["segundos", "nombre"],
        )
        ahora = timezone.now()
        recientes = Evento.objects.filter(tv_id=tv.id, recibido__gt=ahora - timedelta(days=1))
        eventos = [
            e
            for e in m.eventos[: max(0, MAX_EVENTOS_DIA - recientes.count())]
            if abs(e.t - ahora.timestamp()) < 40 * 86400 and e.t < ahora.timestamp() + 86400
        ]
        Evento.objects.bulk_create(
            [
                Evento(
                    tv_id=tv.id,
                    familia_id=f,
                    ident=e.id,
                    momento=datetime.fromtimestamp(e.t, UTC),
                    tipo=e.tipo,
                    motivo=e.motivo,
                    minutos=e.minutos,
                )
                for e in eventos
            ],
            ignore_conflicts=True,
        )
        _historial(tv, m, ahora)
    return {"ok": True, "nombre": tv.nombre, "esquema": ESQUEMA}


def _historial(tv, m, ahora):
    """Guarda los ratos vistos. El que sigue en curso llega varias veces, cada vez más largo."""
    f = tv.familia_id
    ya = set(Persona.objects.filter(tv_id=tv.id).values_list("ident", flat=True))
    personas = {p.id: p for p in m.personas}
    if len(ya | personas.keys()) > MAX_PERSONAS:
        raise Rechazo(422, "demasiadas personas")
    Persona.objects.bulk_create(
        [
            Persona(tv_id=tv.id, familia_id=f, ident=i, nombre=p.nombre, color=p.color)
            for i, p in personas.items()
        ],
        update_conflicts=True,
        unique_fields=["tv", "ident"],
        update_fields=["nombre", "color"],
    )
    # Uno por inicio: dos iguales en el mismo INSERT tocarían dos veces una fila.
    tramos = {}
    for x in m.tramos:
        if ahora.timestamp() - 40 * 86400 < x.desde and x.hasta < ahora.timestamp() + 86400:
            desde = datetime.fromtimestamp(x.desde, UTC)
            tramos[desde] = Tramo(
                tv_id=tv.id,
                familia_id=f,
                dia=timezone.localdate(desde),
                desde=desde,
                segundos=x.hasta - x.desde,
                bloqueo=x.tipo == "bloqueo",
                app=x.app,
                nombre=x.nombre,
                quien=x.quien,
            )
    for dia in {x.dia for x in tramos.values()}:
        guardados = set(Tramo.objects.filter(tv_id=tv.id, dia=dia).values_list("desde", flat=True))
        nuevos = {x.desde for x in tramos.values() if x.dia == dia}
        if len(guardados | nuevos) > MAX_TRAMOS_DIA:
            raise Rechazo(422, "demasiados ratos")
    Tramo.objects.bulk_create(
        tramos.values(),
        update_conflicts=True,
        unique_fields=["tv", "desde"],
        update_fields=["segundos", "bloqueo", "app", "nombre", "quien"],
    )


@ruta_api
def soltar(request):
    tv = _tv(request)
    with alcance(familia=tv.familia_id):
        Tv.objects.filter(id=tv.id).delete()
        auditar("TV desvinculado", request, tv.familia_id, f"{tv.nombre}, desde el TV")
    return {"ok": True}
