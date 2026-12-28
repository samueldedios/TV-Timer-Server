# SPDX-License-Identifier: AGPL-3.0-or-later
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import Invitacion, Miembro


def _huella(token):
    return hashlib.sha256(token.encode()).hexdigest()


def crear(familia, correo, rol):
    """Devuelve el enlace. Solo se guarda su huella, así que no se puede volver a mostrar."""
    token = secrets.token_urlsafe(32)
    Invitacion.objects.filter(familia=familia, correo=correo).delete()
    Invitacion.objects.create(
        familia=familia,
        correo=correo,
        rol=rol,
        huella=_huella(token),
        vence=timezone.now() + timedelta(days=3),
    )
    enlace = settings.ORIGEN + reverse("invitacion", args=[token])
    if settings.CON_CORREO:
        send_mail(
            f"Te invitaron a {familia.nombre} en TV Timer",
            f"Abre este enlace para entrar. Vence en 3 días:\n\n{enlace}\n\n"
            "Si no conoces a esta familia, ignora el mensaje.",
            None,
            [correo],
            fail_silently=True,
        )
    return enlace


def buscar(token):
    return (
        Invitacion.objects.select_related("familia")
        .filter(huella=_huella(token), vence__gt=timezone.now(), familia__suspendida=False)
        .first()
    )


def en_sesion(request):
    token = request.session.get("invitacion")
    return buscar(token) if token else None


def aceptar(invitacion, usuario):
    Miembro.objects.create(usuario=usuario, familia=invitacion.familia, rol=invitacion.rol)
    invitacion.delete()
