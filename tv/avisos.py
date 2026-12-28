# SPDX-License-Identifier: AGPL-3.0-or-later
"""Registro de ingresos y aviso por correo cuando alguien entra desde un equipo nuevo."""

import hashlib

from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.core.mail import send_mail
from django.dispatch import receiver

from .models import Auditoria
from .seguridad import auditar, excedido, ip


@receiver(user_logged_in)
def entro(sender, request, user, **kw):
    navegador = request.headers.get("User-Agent", "")[:200]
    equipo = hashlib.sha256(navegador.encode()).hexdigest()[:12]
    antes = Auditoria.objects.filter(accion="ingreso", usuario=user.pk)
    nuevo = antes.exists() and not antes.filter(detalle=equipo).exists()
    auditar("ingreso", request, detalle=equipo, usuario=user)
    if nuevo and settings.CON_CORREO:
        send_mail(
            "Nuevo ingreso a tu cuenta de TV Timer",
            f"Entraron a tu cuenta desde un equipo nuevo.\n\nDirección: {ip(request)}\n"
            f"Navegador: {navegador}\n\nSi no fuiste tú, cambia tu contraseña en {settings.ORIGEN}",
            None,
            [user.email],
            fail_silently=True,
        )


@receiver(user_logged_out)
def salio(sender, request, user, **kw):
    if user:
        auditar("salida", request, usuario=user)


@receiver(user_login_failed)
def fallo(sender, credentials, request=None, **kw):
    # Con tope: un ataque de contraseñas no debe llenar el disco.
    if request and not excedido(f"fallo:{ip(request)}", 20, 3600):
        auditar("ingreso fallido", request)
