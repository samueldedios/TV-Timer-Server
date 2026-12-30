# SPDX-License-Identifier: AGPL-3.0-or-later
from django import template
from django.conf import settings
from django.utils import timezone

register = template.Library()


@register.simple_tag
def hay_correo():
    return settings.CON_CORREO


@register.simple_tag(takes_context=True)
def con(context, **cambios):
    """La consulta de esta página con unos valores cambiados; None quita uno."""
    q = context["request"].GET.copy()
    for k, v in cambios.items():
        q.pop(k, None)
        if v is not None:
            q[k] = str(v)
    return q.urlencode()


@register.filter
def dura(segundos):
    """5700 → «1 h 35 min»"""
    m = int(segundos or 0) // 60
    h, m = divmod(m, 60)
    if not h:
        return f"{m} min"
    return f"{h} h {m} min" if m else f"{h} h"


@register.filter
def hace(momento):
    if not momento:
        return "nunca"
    s = max(0, int((timezone.now() - momento).total_seconds()))
    if s < 90:
        return "hace un momento"
    for corte, uno, singular, plural in (
        (3600, 60, "minuto", "minutos"),
        (86400, 3600, "hora", "horas"),
        (float("inf"), 86400, "día", "días"),
    ):
        if s < corte:
            n = s // uno
            return f"hace {n} {singular if n == 1 else plural}"
