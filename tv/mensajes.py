# SPDX-License-Identifier: AGPL-3.0-or-later
"""Forma exacta de lo que envía el TV. Es la misma de la API de la app, más estricta."""

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Segundos = Annotated[int, Field(ge=0, le=172800)]
Paquete = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.]{1,150}$")]
Motivo = Literal["ninguno", "manual", "ciclo", "dormir", "total_tv", "app", "permiso"]
Version = Annotated[str, Field(pattern=r"^[0-9A-Za-z.+-]{1,20}$")]
Texto = Annotated[str, Field(min_length=1, max_length=150, pattern=r"^[^\x00-\x1f]+$")]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Total(Base):
    usado_s: Segundos
    limite_s: Segundos | None


class Ciclo(Base):
    activo: bool
    usado_s: Segundos
    restante_s: Segundos


class App(Base):
    paquete: Paquete
    nombre: Texto
    usado_s: Segundos
    limite_s: Segundos | None
    pausas: Annotated[int, Field(ge=0, le=100000)]


class Suceso(Base):
    id: UUID
    t: Annotated[int, Field(ge=0, le=4102444800)]
    tipo: Literal["bloqueo", "libre", "extra"]
    motivo: Motivo
    minutos: Annotated[int, Field(ge=-1, le=1440)]


class Persona(Base):
    """Un hijo, con el identificador fijo que le puso su TV. Los de antes son su propio nombre."""

    id: Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f]+$")]
    nombre: Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f]+$")]
    color: Annotated[int, Field(ge=0, le=7)]


class Tramo(Base):
    """Un rato con lo mismo en pantalla, o un bloqueo. No trae títulos ni canales."""

    desde: Annotated[int, Field(ge=0, le=4102444800)]
    hasta: Annotated[int, Field(ge=0, le=4102444800)]
    tipo: Literal["uso", "bloqueo"]
    app: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.]{1,150}$")]
    nombre: Texto
    # Vacío si no se sabe quién era; «*» es el padre.
    quien: Annotated[str, Field(max_length=40, pattern=r"^[^\x00-\x1f]*$")]

    @model_validator(mode="after")
    def _en_orden(self):
        if not 0 <= self.hasta - self.desde <= 172800:
            raise ValueError("un rato termina después de empezar")
        return self


class Resumen(Base):
    # 2: además, el historial con la etiqueta de cada hijo.
    esquema: Literal[1, 2]
    id: UUID
    enviado: Annotated[int, Field(ge=0, le=4102444800)]
    version: Version
    dia: dt.date
    app_actual: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.]{0,150}$")]
    bloqueo: Motivo
    tv: Total
    ciclo: Ciclo
    apps: Annotated[list[App], Field(max_length=300)]
    eventos: Annotated[list[Suceso], Field(max_length=200)]
    personas: Annotated[list[Persona], Field(max_length=50)] = []
    tramos: Annotated[list[Tramo], Field(max_length=200)] = []


class PedirVinculo(Base):
    clave: Annotated[str, Field(max_length=200)]
    modelo: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]
    version: Version


class Confirmar(Base):
    numero: Annotated[int, Field(ge=10, le=99)]
