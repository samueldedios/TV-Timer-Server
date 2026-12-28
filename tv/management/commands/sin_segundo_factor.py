# SPDX-License-Identifier: AGPL-3.0-or-later
from allauth.mfa.models import Authenticator
from django.core.management.base import BaseCommand, CommandError

from tv.models import Usuario
from tv.seguridad import auditar


class Command(BaseCommand):
    help = "Quita el segundo factor a quien perdió su celular y sus códigos de recuperación"

    def add_arguments(self, p):
        p.add_argument("correo")

    def handle(self, *a, **o):
        u = Usuario.objects.filter(email=o["correo"].lower()).first()
        if not u:
            raise CommandError("No hay una cuenta con ese correo.")
        n, _ = Authenticator.objects.filter(user=u).delete()
        auditar("segundo factor retirado", usuario=u, detalle="desde el servidor")
        self.stdout.write(f"Listo. Se quitaron {n} métodos de {u.email}.")
