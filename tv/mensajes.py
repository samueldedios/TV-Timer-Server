# SPDX-License-Identifier: AGPL-3.0-or-later
"""Forma exacta de lo que envía el TV. Es la misma de la API de la app, más estricta."""

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Segundos = Annotated[int, Field(ge=0, le=172800)]
Paquete = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.]{1,150}$")]
Motivo = Literal["ninguno", "manual", "ciclo", "dormir", "total_tv", "app", "permiso"]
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


class Resumen(Base):
    esquema: Literal[1]
    id: UUID
    enviado: Annotated[int, Field(ge=0, le=4102444800)]
    version: Annotated[str, Field(max_length=20)]
    dia: dt.date
    app_actual: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.]{0,150}$")]
    bloqueo: Motivo
    tv: Total
    ciclo: Ciclo
    apps: Annotated[list[App], Field(max_length=300)]
    eventos: Annotated[list[Suceso], Field(max_length=200)]


class PedirVinculo(Base):
    clave: Annotated[str, Field(max_length=200)]
    modelo: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]
    version: Annotated[str, Field(min_length=1, max_length=20)]


class Confirmar(Base):
    numero: Annotated[int, Field(ge=10, le=99)]
