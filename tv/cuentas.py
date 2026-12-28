# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adaptadores de allauth: quién puede registrarse y cómo se guarda el segundo factor."""

import base64
import hashlib

from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.adapter import DefaultMFAAdapter
from cryptography.fernet import Fernet
from django.conf import settings

from .models import Usuario
from .seguridad import ip


class Cuentas(DefaultAccountAdapter):
    def get_client_ip(self, request):
        return ip(request)  # la misma que usan los límites propios

    def is_open_for_signup(self, request):
        from .invitaciones import en_sesion

        if en_sesion(request):
            return True
        if settings.MODO == "servicio":
            return True
        return not Usuario.objects.exists()  # en casa, solo la primera persona


class SegundoFactor(DefaultMFAAdapter):
    """Cifra los secretos TOTP: una copia robada de la base no permite generar códigos."""

    @property
    def _caja(self):
        k = hashlib.sha256(b"tvtimer-mfa:" + settings.SECRET_KEY.encode()).digest()
        return Fernet(base64.urlsafe_b64encode(k))

    def encrypt(self, text):
        return self._caja.encrypt(text.encode()).decode()

    def decrypt(self, encrypted_text):
        return self._caja.decrypt(encrypted_text.encode()).decode()
