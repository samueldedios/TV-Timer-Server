# SPDX-License-Identifier: AGPL-3.0-or-later
import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


class Usuarios(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        u = self.model(email=self.normalize_email(email).lower(), **extra)
        u.set_password(password)
        u.save(using=self._db)
        return u


class Usuario(AbstractBaseUser):
    email = models.EmailField("correo", unique=True)
    nombre = models.CharField(max_length=60)
    is_active = models.BooleanField(default=True)
    es_operador = models.BooleanField(default=False)
    # Cuándo declaró ser madre, padre o tutor y aceptó el uso de los datos.
    consintio = models.DateTimeField(null=True)
    creado = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "email"
    objects = Usuarios()

    def __str__(self):
        return self.nombre or self.email


class Familia(models.Model):
    nombre = models.CharField(max_length=60)
    suspendida = models.BooleanField(default=False)
    # Hasta cuándo el operador puede ver el uso, porque la familia lo permitió.
    soporte_hasta = models.DateTimeField(null=True)
    creada = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.nombre

    @property
    def permite_soporte(self):
        return bool(self.soporte_hasta and self.soporte_hasta > timezone.now())


class Rol(models.TextChoices):
    DUENO = "dueno", "Administra la cuenta"
    ADULTO = "adulto", "Adulto"
    LECTOR = "lector", "Solo mira"


class Miembro(models.Model):
    """Una persona pertenece a una sola familia."""

    usuario = models.OneToOneField(Usuario, models.CASCADE)
    familia = models.ForeignKey(Familia, models.CASCADE)
    rol = models.CharField(max_length=10, choices=Rol)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["familia"], condition=models.Q(rol="dueno"), name="un_dueno_por_familia"
            )
        ]


class Invitacion(models.Model):
    familia = models.ForeignKey(Familia, models.CASCADE)
    correo = models.EmailField()
    rol = models.CharField(max_length=10, choices=Rol)
    huella = models.CharField(max_length=64, unique=True)
    vence = models.DateTimeField()


class Vinculo(models.Model):
    """Un TV que pidió código y todavía no pertenece a nadie."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    codigo = models.CharField(max_length=64, unique=True)  # HMAC, nunca el código
    clave = models.BinaryField()
    modelo = models.CharField(max_length=80)
    version = models.CharField(max_length=20)
    creado = models.DateTimeField(default=timezone.now)
    vence = models.DateTimeField()
    ultimo_ms = models.BigIntegerField(default=0)
    # Se llenan cuando un adulto escribe el código en su cuenta.
    familia = models.ForeignKey(Familia, models.CASCADE, null=True)
    usuario = models.ForeignKey(Usuario, models.CASCADE, null=True)
    nombre = models.CharField(max_length=30, blank=True)
    numero = models.PositiveSmallIntegerField(null=True)
    tv = models.UUIDField(null=True)


# Las tablas que siguen tienen seguridad por filas: ver migrations/0002_filas.py


class Tv(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    familia = models.ForeignKey(Familia, models.CASCADE)
    nombre = models.CharField(max_length=30)
    modelo = models.CharField(max_length=80)
    version = models.CharField(max_length=20)
    clave = models.BinaryField()
    ultimo_ms = models.BigIntegerField(default=0)
    visto = models.DateTimeField(null=True)
    rechazos = models.PositiveIntegerField(default=0)
    creado = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.nombre


class Estado(models.Model):
    """Lo último que dijo el TV. Aparte de Tv para que el operador no vea la app en pantalla."""

    tv = models.OneToOneField(Tv, models.CASCADE, primary_key=True)
    familia = models.ForeignKey(Familia, models.CASCADE)
    dia = models.DateField()
    app = models.CharField(max_length=150, blank=True)
    app_nombre = models.CharField(max_length=150, blank=True)
    bloqueo = models.CharField(max_length=12)
    usado = models.PositiveIntegerField()
    limite = models.PositiveIntegerField(null=True)
    ciclo_restante = models.PositiveIntegerField(null=True)


class Dia(models.Model):
    tv = models.ForeignKey(Tv, models.CASCADE)
    familia = models.ForeignKey(Familia, models.CASCADE)
    dia = models.DateField()
    segundos = models.PositiveIntegerField()
    limite = models.PositiveIntegerField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tv", "dia"], name="un_dia_por_tv")]


class Uso(models.Model):
    tv = models.ForeignKey(Tv, models.CASCADE)
    familia = models.ForeignKey(Familia, models.CASCADE)
    dia = models.DateField()
    app = models.CharField(max_length=150)
    nombre = models.CharField(max_length=150)
    segundos = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tv", "dia", "app"], name="un_uso_por_app")]


class Evento(models.Model):
    tv = models.ForeignKey(Tv, models.CASCADE)
    familia = models.ForeignKey(Familia, models.CASCADE)
    ident = models.UUIDField()
    momento = models.DateTimeField()
    recibido = models.DateTimeField(default=timezone.now)
    tipo = models.CharField(max_length=10)
    motivo = models.CharField(max_length=12)
    minutos = models.IntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tv", "ident"], name="un_evento_por_id")]
        indexes = [models.Index(fields=["familia", "-momento"])]


class Persona(models.Model):
    """Un hijo, como lo conoce cada TV. En el panel, los que se llaman igual son el mismo."""

    tv = models.ForeignKey(Tv, models.CASCADE)
    familia = models.ForeignKey(Familia, models.CASCADE)
    ident = models.CharField(max_length=40)
    nombre = models.CharField(max_length=40)
    color = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tv", "ident"], name="una_persona_por_tv")]


class Tramo(models.Model):
    """Un rato con lo mismo en pantalla, o un bloqueo, con quién inició."""

    tv = models.ForeignKey(Tv, models.CASCADE)
    familia = models.ForeignKey(Familia, models.CASCADE)
    dia = models.DateField()
    desde = models.DateTimeField()
    segundos = models.PositiveIntegerField()
    bloqueo = models.BooleanField()
    app = models.CharField(max_length=150)
    nombre = models.CharField(max_length=150)
    quien = models.CharField(max_length=40, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tv", "desde"], name="un_tramo_por_inicio")]
        indexes = [models.Index(fields=["familia", "dia"])]


class Auditoria(models.Model):
    """Solo se agrega: el rol del panel no puede modificarla ni borrarla. Sin claves foráneas para
    que sobreviva al borrado de una cuenta."""

    momento = models.DateTimeField(default=timezone.now, db_index=True)
    accion = models.CharField(max_length=40)
    familia = models.BigIntegerField(null=True, db_index=True)
    usuario = models.BigIntegerField(null=True)
    correo = models.EmailField(blank=True)
    ip = models.CharField(max_length=45, blank=True)
    detalle = models.CharField(max_length=300, blank=True)
