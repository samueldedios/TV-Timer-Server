# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Dedios
"""Configuración del panel. Todo lo que cambia entre instalaciones viene del archivo .env."""

import ipaddress
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(nombre, defecto=None, opciones=None):
    valor = os.environ.get(nombre) or defecto
    if valor is None:
        raise ImproperlyConfigured(f"Falta {nombre} en .env. Ejecuta ./preparar.sh")
    if opciones and valor not in opciones:
        raise ImproperlyConfigured(f"{nombre} debe ser uno de: {', '.join(opciones)}")
    return valor


SECRET_KEY = env("CLAVE_SECRETA")
if len(SECRET_KEY) < 40:
    raise ImproperlyConfigured("CLAVE_SECRETA es demasiado corta. Ejecuta ./preparar.sh")
DEBUG = False

# casa: una sola familia y registro cerrado. servicio: muchas familias.
MODO = env("MODO", "casa", ("casa", "servicio"))
# En modo servicio: codigo (hace falta el código de registro) o abierto.
REGISTRO = env("REGISTRO", "codigo", ("codigo", "abierto"))
CODIGO_REGISTRO = env("CODIGO_REGISTRO")
# publico: Let's Encrypt. propio: certificado creado por Caddy. proxy: lo pone otro servidor
# delante. no: http en la red de casa.
HTTPS = env("HTTPS", "propio", ("publico", "propio", "proxy", "no"))
SEGURO = HTTPS != "no"
DIRECCION = env("DIRECCION")
_normal = "443" if SEGURO else "80"
# Detrás de otro proxy, el puerto que ven las personas es el de ese proxy.
PUERTO = _normal if HTTPS == "proxy" else env(f"PUERTO_HTTP{'S' if SEGURO else ''}", _normal)
_puerto = "" if PUERTO == _normal else f":{PUERTO}"
ORIGEN = f"{'https' if SEGURO else 'http'}://{DIRECCION}{_puerto}"

ALLOWED_HOSTS = [DIRECCION, "localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [ORIGEN]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.humanize",
    "django.contrib.messages",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "tv",
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "allauth.usersessions",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "tv.seguridad.Cabeceras",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "allauth.usersessions.middleware.UserSessionsMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
ROOT_URLCONF = "panel.urls"
WSGI_APPLICATION = "panel.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env("BD_SERVIDOR", "bd"),
        "PORT": env("BD_PUERTO", "5432"),
        "NAME": "panel",
        # El panel entra con un rol sin propiedad sobre las tablas; solo «migrar» usa el dueño.
        "USER": env("BD_USUARIO", "panel_app"),
        "PASSWORD": env("BD_CLAVE"),
        # Cada hilo guarda su conexión y la comprueba antes de usarla: si la base se reinicia, la
        # cambia sola. Con el grupo de psycopg, el TV recibía un error por cada conexión cortada.
        "CONN_MAX_AGE": 600,
        "CONN_HEALTH_CHECKS": True,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# Memoria del propio proceso: basta porque hay un solo proceso con varios hilos (ver Dockerfile).
# Con las 300 entradas que trae Django, un atacante con muchas direcciones borraría los contadores.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 100_000},
    }
}

# Sesiones y transporte
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SEGURO
SESSION_COOKIE_NAME = "__Host-sesion" if SEGURO else "sesion"
CSRF_COOKIE_NAME = "__Host-csrf" if SEGURO else "csrf"
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 14 * 86400
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000 if HTTPS == "publico" else 0
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100

# Cuentas
AUTH_USER_MODEL = "tv.Usuario"
AUTHENTICATION_BACKENDS = ["allauth.account.auth_backends.AuthenticationBackend"]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "inicio"
ACCOUNT_LOGOUT_REDIRECT_URL = "account_login"
ACCOUNT_ADAPTER = "tv.cuentas.Cuentas"
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_SIGNUP_FORM_CLASS = "tv.formularios.Registro"
ACCOUNT_SESSION_REMEMBER = True
ACCOUNT_REAUTHENTICATION_REQUIRED = True
ACCOUNT_CHANGE_EMAIL = True
ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = True
ALLAUTH_TRUSTED_CLIENT_IP_HEADER = "X-Real-IP"
USERSESSIONS_TRACK_ACTIVITY = False


def _es_ip(d):
    try:
        return bool(ipaddress.ip_address(d))
    except ValueError:
        return False


# Las llaves de acceso (huella o rostro) exigen HTTPS y un nombre: con una IP no funcionan.
LLAVES = SEGURO and not _es_ip(DIRECCION)
MFA_ADAPTER = "tv.cuentas.SegundoFactor"
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"] + (["webauthn"] if LLAVES else [])
MFA_PASSKEY_LOGIN_ENABLED = LLAVES
MFA_TOTP_ISSUER = "TV Timer"
# Sin servidor de correo no hay cómo verificar la dirección, y el segundo factor igual importa.
MFA_ALLOW_UNVERIFIED_EMAIL = not bool(os.environ.get("CORREO_SERVIDOR"))

# Correo: opcional en casa, obligatorio para un servicio abierto.
EMAIL_HOST = os.environ.get("CORREO_SERVIDOR", "")
CON_CORREO = bool(EMAIL_HOST)
if CON_CORREO:
    EMAIL_PORT = int(env("CORREO_PUERTO", "587"))
    EMAIL_HOST_USER = os.environ.get("CORREO_USUARIO", "")
    EMAIL_HOST_PASSWORD = os.environ.get("CORREO_CLAVE", "")
    EMAIL_USE_SSL = EMAIL_PORT == 465
    EMAIL_USE_TLS = not EMAIL_USE_SSL
    EMAIL_TIMEOUT = 10
    DEFAULT_FROM_EMAIL = env("CORREO_REMITENTE")
else:
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
if REGISTRO == "abierto" and MODO == "servicio" and not CON_CORREO:
    raise ImproperlyConfigured("REGISTRO=abierto necesita CORREO_SERVIDOR para verificar correos")
ACCOUNT_EMAIL_VERIFICATION = "mandatory" if CON_CORREO else "none"
ACCOUNT_EMAIL_NOTIFICATIONS = CON_CORREO

# Idioma y fechas
LANGUAGE_CODE = "es"
LANGUAGES = [("es", "Español")]
LOCALE_PATHS = [BASE_DIR / "panel" / "locale"]  # trato de «tú» en las páginas de ingreso
TIME_ZONE = env("ZONA", "America/Lima")
USE_TZ = True

STATIC_URL = "/est/"
STATIC_ROOT = BASE_DIR / "est"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"linea": {"format": "%(levelname)s %(name)s %(message)s"}},
    "handlers": {"consola": {"class": "logging.StreamHandler", "formatter": "linea"}},
    "root": {"handlers": ["consola"], "level": "INFO"},
}

# Límites propios
MAX_TV = 20
VINCULO_MINUTOS = 10
