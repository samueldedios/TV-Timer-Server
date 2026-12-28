# SPDX-License-Identifier: AGPL-3.0-or-later
import re
import secrets

from django import forms
from django.conf import settings
from django.utils import timezone

from . import invitaciones
from .models import Familia, Miembro, Rol
from .seguridad import auditar, excedido, ip

ALFABETO = "BCDFGHJKLMNPQRSTVWXZ"  # sin vocales ni letras que se confunden (RFC 8628, 6.1)


class Registro(forms.Form):
    """Campos que se suman a correo y contraseña al crear una cuenta."""

    nombre = forms.CharField(label="Tu nombre", max_length=60)
    familia = forms.CharField(label="Nombre de la familia", max_length=60, required=False)
    codigo = forms.CharField(
        label="Código de registro",
        max_length=40,
        required=False,
        help_text="Está en el archivo .env del servidor, o te lo da quien administra el servicio.",
    )
    acepto = forms.BooleanField(
        label="Soy madre, padre o tutor, y acepto que se guarde el tiempo de uso de mis TV.",
    )
    field_order = ["nombre", "familia", "email", "password1", "password2", "codigo", "acepto"]

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        from allauth.core import context

        self.pedido = context.request
        self.invitacion = invitaciones.en_sesion(self.pedido)
        if self.invitacion:
            del self.fields["familia"], self.fields["codigo"]
        else:
            self.fields["familia"].required = True
            if settings.MODO == "servicio" and settings.REGISTRO == "abierto":
                del self.fields["codigo"]
            else:
                self.fields["codigo"].required = True

    def clean_codigo(self):
        if excedido(f"registro:{ip(self.pedido)}", 10, 3600):
            raise forms.ValidationError("Demasiados intentos. Espera una hora.")
        c = self.cleaned_data["codigo"].strip()
        if not secrets.compare_digest(c.encode(), settings.CODIGO_REGISTRO.encode()):
            raise forms.ValidationError("El código de registro no es correcto.")
        return c

    def full_clean(self):
        super().full_clean()
        # Sin un código válido no se dice nada del correo: revelaría quién tiene cuenta.
        if "codigo" in self._errors:
            self._errors.pop("email", None)

    def clean(self):
        d = super().clean()
        correo = (d.get("email") or "").lower()
        if self.invitacion and correo and correo != self.invitacion.correo:
            self.add_error("email", "Usa el correo al que llegó la invitación.")
        return d

    def signup(self, request, user):
        user.nombre = self.cleaned_data["nombre"]
        user.consintio = timezone.now()
        user.save()
        if self.invitacion:
            f = self.invitacion.familia
            invitaciones.aceptar(self.invitacion, user)
            request.session.pop("invitacion", None)
        else:
            f = Familia.objects.create(nombre=self.cleaned_data["familia"])
            Miembro.objects.create(usuario=user, familia=f, rol=Rol.DUENO)
        auditar("cuenta creada", request, f, usuario=user)


class Codigo(forms.Form):
    codigo = forms.CharField(max_length=20)

    def clean_codigo(self):
        c = re.sub(r"[^A-Z]", "", self.cleaned_data["codigo"].upper())
        if len(c) != 8 or set(c) - set(ALFABETO):
            raise forms.ValidationError("El código tiene 8 letras. Revisa el que muestra el TV.")
        return c


class NombreTv(forms.Form):
    nombre = forms.CharField(max_length=30)


class Invitar(forms.Form):
    correo = forms.EmailField(
        widget=forms.EmailInput(attrs={"placeholder": "Correo de la persona"})
    )
    rol = forms.ChoiceField(choices=[(Rol.ADULTO, "Adulto"), (Rol.LECTOR, "Solo mira")])

    def clean_correo(self):
        return self.cleaned_data["correo"].lower()
