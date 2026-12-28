# SPDX-License-Identifier: AGPL-3.0-or-later
from django.core.management.base import BaseCommand, CommandError

from tv.models import Usuario
from tv.seguridad import auditar


class Command(BaseCommand):
    help = "Da o quita a una cuenta existente el acceso a /operacion"

    def add_arguments(self, p):
        p.add_argument("correo")
        p.add_argument("--quitar", action="store_true")

    def handle(self, *a, **o):
        u = Usuario.objects.filter(email=o["correo"].lower()).first()
        if not u:
            raise CommandError("No hay una cuenta con ese correo. Créala primero en la página.")
        u.es_operador = not o["quitar"]
        u.save(update_fields=["es_operador"])
        auditar("operador agregado" if u.es_operador else "operador quitado", usuario=u)
        self.stdout.write(
            f"Listo. {u.email} "
            + (
                "entra a /operacion cuando active el segundo factor."
                if u.es_operador
                else "ya no opera."
            )
        )
