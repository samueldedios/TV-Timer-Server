# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import include, path

from tv import api, vistas

urlpatterns = [
    path("", vistas.inicio, name="inicio"),
    path("tv/<uuid:pk>", vistas.detalle, name="detalle"),
    path("tv/<uuid:pk>/desvincular", vistas.desvincular, name="desvincular"),
    path("historial", vistas.historial, name="historial"),
    path("resumen", vistas.resumen, name="resumen"),
    path("agregar", vistas.agregar, name="agregar"),
    path("agregar/<uuid:pk>", vistas.agregar_tv, name="agregar_tv"),
    path("agregar/<uuid:pk>/estado", vistas.agregar_estado, name="agregar_estado"),
    path("mi-cuenta", vistas.cuenta, name="cuenta"),
    path("mi-cuenta/invitar", vistas.invitar, name="invitar"),
    path("mi-cuenta/quitar/<int:pk>", vistas.quitar, name="quitar"),
    path("mi-cuenta/soporte", vistas.soporte, name="soporte"),
    path("mi-cuenta/descargar", vistas.descargar, name="descargar"),
    path("mi-cuenta/borrar", vistas.borrar, name="borrar"),
    path("invitacion/<str:token>", vistas.invitacion, name="invitacion"),
    path("operacion", vistas.operacion, name="operacion"),
    path("operacion/<int:pk>", vistas.operacion_uso, name="operacion_uso"),
    path("operacion/<int:pk>/suspender", vistas.suspender, name="suspender"),
    path("cuenta/", include("allauth.urls")),
    path("v1/vinculos", api.pedir),
    path("v1/vinculos/consultar", api.consultar),
    path("v1/vinculos/confirmar", api.confirmar),
    path("v1/tv/estado", api.estado),
    path("v1/tv/desvincular", api.soltar),
    path("salud", vistas.salud),
]
