# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Dedios
import json
import secrets
from datetime import date, timedelta
from functools import wraps

from allauth.account.decorators import reauthentication_required
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.db.models import Count, Max, Q, Sum
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import invitaciones
from .api import huella_codigo
from .formularios import Codigo, Invitar, NombreTv
from .models import (
    Auditoria,
    Dia,
    Evento,
    Familia,
    Invitacion,
    Miembro,
    Persona,
    Rol,
    Tramo,
    Tv,
    Uso,
    Vinculo,
)
from .seguridad import alcance, auditar, excedido, ip

EDITAN = (Rol.DUENO, Rol.ADULTO)
# El TV envía cada minuto; pasado esto, se da por apagado o sin conexión.
VIVO = timedelta(minutes=3)
BLOQUEOS = {
    "manual": "Bloqueado por un adulto",
    "ciclo": "En pausa",
    "dormir": "Fuera de horario",
    "total_tv": "Tiempo terminado",
    "app": "App sin tiempo",
    "permiso": "Falta un permiso",
}
SUCESOS = {
    "manual": "Un adulto lo bloqueó.",
    "ciclo": "Empezó una pausa.",
    "dormir": "Terminó el horario permitido.",
    "total_tv": "Se terminó el tiempo del día.",
    "app": "Una app llegó a su límite.",
    "permiso": "Falta un permiso en el TV.",
}


def familiar(*roles):
    """Exige pertenecer a una familia activa y limita la base de datos a sus filas."""

    def decorar(f):
        @login_required
        @wraps(f)
        def g(request, *a, **k):
            m = Miembro.objects.select_related("familia").filter(usuario=request.user).first()
            if not m:
                if request.user.es_operador:
                    return redirect("operacion")
                return render(
                    request,
                    "tv/aviso.html",
                    {
                        "titulo": "Aún no tienes una familia",
                        "texto": "Pide a quien administra la cuenta que te invite.",
                    },
                    status=403,
                )
            if m.familia.suspendida:
                return render(
                    request,
                    "tv/aviso.html",
                    {
                        "titulo": "Esta cuenta está suspendida",
                        "texto": "Escribe a quien opera el servicio. Los TV siguen protegidos.",
                    },
                    status=403,
                )
            if roles and m.rol not in roles:
                return render(
                    request,
                    "tv/aviso.html",
                    {
                        "titulo": "No tienes permiso para esto",
                        "texto": "Puede hacerlo quien administra la cuenta.",
                    },
                    status=403,
                )
            request.miembro, request.familia = m, m.familia
            with alcance(familia=m.familia_id):
                return f(request, *a, **k)

        return g

    return decorar


def operador(f):
    """Solo operadores con segundo factor activo. Para el resto, la página no existe."""

    @login_required
    @wraps(f)
    def g(request, *a, **k):
        if not request.user.es_operador:
            raise Http404
        if not is_mfa_enabled(request.user):
            messages.warning(request, "Para operar el servicio, activa primero el segundo factor.")
            return redirect("mfa_index")
        return f(request, *a, **k)

    return g


def _dia_de(tv, hoy):
    """El día que vive el TV. Hasta la 3.49 empezaba a las 4:00: de madrugada aún era ayer."""
    e = getattr(tv, "estado", None)
    vivo = tv.visto and timezone.now() - tv.visto < VIVO
    return e.dia if e and vivo and e.dia == hoy - timedelta(days=1) else hoy


def _tarjeta(tv, hoy):
    e = getattr(tv, "estado", None)
    d = {"tv": tv, "usado": 0, "limite": None, "pct": 0}
    if e and e.dia == _dia_de(tv, hoy):
        d["usado"], d["limite"] = e.usado, e.limite
    elif e:
        d["limite"] = e.limite
    if d["limite"] is not None:
        d["pct"] = 100 if d["usado"] >= d["limite"] else 100 * d["usado"] // d["limite"]
        d["queda"] = max(0, d["limite"] - d["usado"])
    d["vivo"] = bool(tv.visto and timezone.now() - tv.visto < VIVO)
    d["bloqueo"] = BLOQUEOS.get(e.bloqueo) if e and d["vivo"] else None
    d["app"] = e.app_nombre if e and d["vivo"] else ""
    return d


def _apps(q, tope=8):
    filas = list(q.values("app").annotate(s=Sum("segundos"), n=Max("nombre")).order_by("-s")[:tope])
    mayor = filas[0]["s"] if filas else 1
    return [{"nombre": x["n"], "s": x["s"], "pct": max(1, 100 * x["s"] // mayor)} for x in filas]


def _suceso(e):
    if e.tipo == "extra":
        texto = (
            "Un adulto dio tiempo sin límite."
            if e.minutos < 0
            else (f"Un adulto dio {e.minutos} minutos más.")
        )
    elif e.tipo == "libre":
        texto = "Se quitó el bloqueo."
    else:
        texto = SUCESOS.get(e.motivo, "Se bloqueó.")
    return {"momento": e.momento, "tv": e.tv.nombre, "texto": texto}


def _sucesos(q, tope=8):
    return [_suceso(e) for e in q.select_related("tv").order_by("-momento")[:tope]]


@familiar()
@require_GET
def inicio(request):
    hoy = timezone.localdate()
    lista = list(Tv.objects.select_related("estado").order_by("creado"))
    tvs = [_tarjeta(t, hoy) for t in lista]
    de_hoy = Q(pk__in=[])
    for t in lista:
        de_hoy |= Q(tv=t, dia=_dia_de(t, hoy))
    return render(
        request,
        "tv/inicio.html",
        {
            "tvs": tvs,
            "total": sum(t["usado"] for t in tvs),
            "apps": _apps(Uso.objects.filter(de_hoy)),
            "sucesos": _sucesos(Evento.objects.all()),
            "edita": request.miembro.rol in EDITAN,
            "seccion": "inicio",
        },
    )


def _grafico(tv, n):
    """Barras por día como coordenadas SVG, sin JavaScript."""
    hoy = timezone.localdate()
    datos = {d.dia: d for d in Dia.objects.filter(tv=tv, dia__gt=hoy - timedelta(days=n))}
    dias = [hoy - timedelta(days=n - 1 - i) for i in range(n)]
    mayor = max(
        [d.segundos for d in datos.values()] + [d.limite or 0 for d in datos.values()] + [3600]
    )
    paso, ancho = 480 / n, min(44, 480 / n * 0.7)
    cada = 1 if n <= 7 else 6 if n <= 31 else 15
    barras = []
    for i, dia in enumerate(dias):
        s = datos[dia].segundos if dia in datos else 0
        alto = 168 * s / mayor
        x = i * paso + (paso - ancho) / 2
        rotulo = "hoy" if i == n - 1 else ""
        if not rotulo and i % cada == 0 and (n - 1 - i) * paso > 30:
            rotulo = (
                "lun mar mié jue vie sáb dom".split()[dia.weekday()] if n <= 7 else f"{dia:%d/%m}"
            )
        barras.append(
            {
                "x": f"{x:.1f}",
                "y": f"{200 - alto:.1f}",
                "w": f"{ancho:.1f}",
                "h": f"{alto:.1f}",
                "cx": f"{x + ancho / 2:.1f}",
                "rotulo": rotulo,
                "dia": dia,
                "s": s,
                "hoy": i == n - 1,
            }
        )
    ultimo = datos[max(datos)] if datos else None
    limite = ultimo.limite if ultimo else None
    usados = [d.segundos for d in datos.values() if d.segundos]
    return {
        "barras": barras,
        "limite": limite,
        "limite_y": f"{200 - 168 * limite / mayor:.1f}" if limite else None,
        "promedio": sum(usados) // len(usados) if usados else 0,
        "con_uso": len(usados),
    }


@familiar()
@require_GET
def detalle(request, pk):
    tv = get_object_or_404(Tv.objects.select_related("estado"), pk=pk)
    n = {"31": 31, "90": 90}.get(request.GET.get("dias"), 7)
    desde = timezone.localdate() - timedelta(days=n - 1)
    return render(
        request,
        "tv/detalle.html",
        {
            "t": _tarjeta(tv, timezone.localdate()),
            "g": _grafico(tv, n),
            "n": n,
            "rangos": (7, 31, 90),
            "apps": _apps(Uso.objects.filter(tv=tv, dia__gte=desde)),
            "sucesos": _sucesos(Evento.objects.filter(tv=tv)),
            "edita": request.miembro.rol in EDITAN,
            "seccion": "inicio",
        },
    )


# --- Historial ----------------------------------------------------------------------------------

PADRE, NADIE = "*", ""
# Los del pañuelo o el moño de cada hijo en el TV (Ingreso.COLORES en la app).
COLORES = (
    "#3E8EDB",
    "#35B6C8",
    "#3FB573",
    "#F2C230",
    "#F08A3C",
    "#E5484D",
    "#FF6F9F",
    "#9B6BE0",
)
GRIS = "#7C8F9C"
SEGUIDO = timedelta(minutes=10)
FIJOS = {PADRE: ("padre", "Padre"), NADIE: ("sin", "Sin identificar")}


class Gente:
    """Las etiquetas de una familia. Un hijo con el mismo nombre en dos TV es una sola."""

    def __init__(self):
        self.de = {}
        for p in Persona.objects.order_by("pk"):
            self.de[p.tv_id, p.ident] = {
                "clave": f"p:{p.nombre}",
                "nombre": p.nombre,
                "color": COLORES[p.color % len(COLORES)],
            }

    def ver(self, tv, quien):
        if quien in FIJOS:
            clave, nombre = FIJOS[quien]
            return {"clave": clave, "nombre": nombre, "color": GRIS}
        return self.de.get((tv, quien)) or {"clave": f"p:{quien}", "nombre": quien, "color": GRIS}

    def filtrar(self, clave):
        """La condición que deja solo lo de una etiqueta; vacía, todo."""
        for quien, (fija, _) in FIJOS.items():
            if clave == fija:
                return Q(quien=quien)
        if not clave.startswith("p:"):
            return Q()
        q = Q(quien=clave[2:])
        for (tv, quien), p in self.de.items():
            if p["clave"] == clave:
                q |= Q(tv=tv, quien=quien)
            elif quien == clave[2:]:
                # El identificador de este coincide con el nombre de otro: no es el mismo.
                q &= ~Q(tv=tv, quien=quien)
        return q

    def etiquetas(self, tramos):
        """Las que aparecen en esos ratos: primero los hijos, por su nombre."""
        r = {}
        for tv, quien in tramos.order_by().values_list("tv", "quien").distinct():
            p = self.ver(tv, quien)
            r[p["clave"]] = p
        return sorted(r.values(), key=lambda p: (not p["clave"].startswith("p:"), p["nombre"]))


def _pedido(request):
    """El TV y la etiqueta que se eligieron, comunes al historial y al resumen."""
    tvs = list(Tv.objects.order_by("creado"))
    tv = next((t for t in tvs if str(t.pk) == request.GET.get("tv")), None)
    return tvs, tv, request.GET.get("quien", "")[:42], Gente()


def _seguidos(tramos, gente):
    """Junta los cortes breves de una misma app y persona. Del más reciente al más antiguo."""
    r, ultimo = [], {}
    for x in tramos:
        fin, a = x.desde + timedelta(seconds=x.segundos), ultimo.get(x.tv_id)
        igual = a and (a["app"], a["quien"], a["bloqueo"]) == (x.app, x.quien, x.bloqueo)
        if igual and x.desde - a["fin"] < SEGUIDO:
            a["segundos"] += x.segundos
            a["fin"] = fin
            continue
        a = {
            "app": x.app,
            "quien": x.quien,
            "bloqueo": x.bloqueo,
            "fin": fin,
            "segundos": x.segundos,
            "desde": x.desde,
            "tv": x.tv.nombre,
            "texto": BLOQUEOS.get(x.app, "Bloqueado") if x.bloqueo else x.nombre,
            "persona": gente.ver(x.tv_id, x.quien),
        }
        ultimo[x.tv_id] = a
        r.append(a)
    return sorted(r, key=lambda a: a["desde"], reverse=True)


@familiar()
@require_GET
def historial(request):
    tvs, tv, clave, gente = _pedido(request)
    hoy = timezone.localdate()
    try:
        dia = min(hoy, date.fromisoformat(request.GET.get("dia", "")))
    except ValueError:
        dia = hoy
    del_dia = Tramo.objects.filter(dia=dia, **({"tv": tv} if tv else {}))
    q = del_dia.filter(gente.filtrar(clave)).select_related("tv").order_by("desde")
    return render(
        request,
        "tv/historial.html",
        {
            "tvs": tvs,
            "tv": tv,
            "quien": clave,
            "etiquetas": gente.etiquetas(del_dia),
            "dia": dia,
            "hoy": hoy,
            "antes": dia - timedelta(days=1),
            "despues": dia + timedelta(days=1) if dia < hoy else None,
            "ratos": _seguidos(q, gente),
            "total": q.filter(bloqueo=False).aggregate(s=Sum("segundos"))["s"] or 0,
            "nunca": not Tramo.objects.exists(),
            "seccion": "historial",
        },
    )


@familiar()
@require_GET
def resumen(request):
    """Una hoja para imprimir o guardar como PDF desde el navegador. Termina ayer."""
    tvs, tv, clave, gente = _pedido(request)
    n = {"31": 31, "90": 90}.get(request.GET.get("dias"), 7)
    fin = timezone.localdate() - timedelta(days=1)
    desde = fin - timedelta(days=n - 1)
    periodo = Tramo.objects.filter(dia__range=(desde, fin), **({"tv": tv} if tv else {}))
    q = periodo.filter(gente.filtrar(clave))
    uso = q.filter(bloqueo=False)
    total = uso.aggregate(s=Sum("segundos"))["s"] or 0

    personas = {}
    for x in periodo.values("tv", "quien", "bloqueo").annotate(s=Sum("segundos"), n=Count("id")):
        p = gente.ver(x["tv"], x["quien"])
        d = personas.setdefault(p["clave"], {**p, "s": 0, "bloqueos": 0})
        if x["bloqueo"]:
            d["bloqueos"] += x["n"]
        else:
            d["s"] += x["s"]
    personas = sorted(personas.values(), key=lambda p: -p["s"])
    todo = sum(p["s"] for p in personas)
    for p in personas:
        p["pct"] = 100 * p["s"] // max(1, personas[0]["s"])
        p["parte"] = round(100 * p["s"] / max(1, todo))

    dias = dict(uso.values_list("dia").annotate(s=Sum("segundos")).order_by())
    mayor = max(dias.values(), default=1)
    motivos = q.filter(bloqueo=True).values("app").annotate(n=Count("id")).order_by("-n")
    return render(
        request,
        "tv/resumen.html",
        {
            "tvs": tvs,
            "tv": tv,
            "quien": clave,
            "elegida": next((p for p in personas if p["clave"] == clave), None),
            "etiquetas": gente.etiquetas(periodo),
            "n": n,
            "rangos": (7, 31, 90),
            "desde": desde,
            "fin": fin,
            "total": total,
            "promedio": total // len(dias) if dias else 0,
            "con_uso": len(dias),
            "personas": personas,
            "apps": _apps(uso, 10),
            "dias": [
                {"dia": d, "s": dias[d], "pct": 100 * dias[d] // max(1, mayor)}
                for d in sorted(dias, reverse=True)
            ],
            "motivos": [{"texto": BLOQUEOS.get(x["app"], x["app"]), "n": x["n"]} for x in motivos],
            "seccion": "historial",
        },
    )


@familiar(*EDITAN)
@require_POST
def desvincular(request, pk):
    tv = get_object_or_404(Tv, pk=pk)
    auditar("TV desvinculado", request, request.familia, tv.nombre)
    messages.success(request, f"«{tv.nombre}» ya no está en tu cuenta.")
    tv.delete()
    return redirect("inicio")


# --- Agregar un TV ------------------------------------------------------------------------------


@familiar(*EDITAN)
def agregar(request):
    form = Codigo(request.POST or None)
    if request.method == "POST" and form.is_valid():
        # Por persona: adivinar un código de 8 letras con 10 intentos cada 10 minutos es inviable.
        if excedido(f"codigo:{request.user.pk}", 10, 600):
            form.add_error("codigo", "Demasiados intentos. Espera 10 minutos.")
        else:
            v = Vinculo.objects.filter(
                codigo=huella_codigo(form.cleaned_data["codigo"]),
                vence__gt=timezone.now(),
                familia__isnull=True,
            ).first()
            if v:
                request.session["vinculo"] = str(v.pk)
                return redirect("agregar_tv", v.pk)
            form.add_error("codigo", "Ese código no existe o ya venció. Pide otro en el TV.")
    return render(request, "tv/agregar.html", {"form": form, "seccion": "agregar"})


def _mi_vinculo(request, pk):
    # Solo quien escribió el código puede seguir: conocer el identificador no alcanza.
    if request.session.get("vinculo") != str(pk):
        raise Http404
    return get_object_or_404(Vinculo, pk=pk)


@familiar(*EDITAN)
def agregar_tv(request, pk):
    v = _mi_vinculo(request, pk)
    if v.vence < timezone.now() and not v.tv:
        messages.error(request, "El código venció. Pide otro en el TV.")
        return redirect("agregar")
    if v.familia_id and v.usuario_id != request.user.pk:
        raise Http404
    form = NombreTv(request.POST or None, initial={"nombre": "Sala"})
    if request.method == "POST" and not v.familia_id and form.is_valid():
        if Tv.objects.count() >= settings.MAX_TV:
            messages.error(request, f"Una cuenta admite hasta {settings.MAX_TV} TV.")
            return redirect("inicio")
        # La condición evita que dos cuentas tomen el mismo código a la vez.
        tomado = Vinculo.objects.filter(pk=pk, familia__isnull=True).update(
            familia=request.familia,
            usuario=request.user,
            nombre=form.cleaned_data["nombre"],
            numero=10 + secrets.randbelow(90),
        )
        if not tomado:
            raise Http404
        return redirect("agregar_tv", pk)
    propio = settings.HTTPS == "propio"
    return render(
        request,
        "tv/agregar_tv.html",
        {"v": v, "form": form, "seccion": "agregar", "propio": propio},
    )


@familiar(*EDITAN)
@require_GET
def agregar_estado(request, pk):
    v = _mi_vinculo(request, pk)
    return JsonResponse({"listo": bool(v.tv), "vencido": v.vence < timezone.now() and not v.tv})


# --- Mi cuenta ----------------------------------------------------------------------------------


@familiar()
@require_GET
def cuenta(request):
    from allauth.usersessions.models import UserSession

    f = request.familia
    return render(
        request,
        "tv/cuenta.html",
        {
            "familia": f,
            "miembros": Miembro.objects.filter(familia=f).select_related("usuario").order_by("pk"),
            "invitaciones": Invitacion.objects.filter(familia=f, vence__gt=timezone.now()),
            "enlace": request.session.pop("enlace_invitacion", None),
            "form": Invitar(),
            "dueno": request.miembro.rol == Rol.DUENO,
            "mfa": is_mfa_enabled(request.user),
            "sesiones": UserSession.objects.filter(user=request.user).count(),
            "seccion": "cuenta",
            "modo": settings.MODO,
        },
    )


@familiar(Rol.DUENO)
@require_POST
def invitar(request):
    form = Invitar(request.POST)
    if excedido(f"invitar:{request.familia.pk}", 20, 86400):
        messages.error(request, "Hoy ya enviaste muchas invitaciones. Prueba mañana.")
    elif form.is_valid():
        d = form.cleaned_data
        # No se dice si ese correo ya tiene cuenta: sería una forma de averiguarlo.
        request.session["enlace_invitacion"] = invitaciones.crear(
            request.familia, d["correo"], d["rol"]
        )
        auditar("invitación", request, request.familia, f"{d['correo']} como {d['rol']}")
    else:
        messages.error(request, "Revisa el correo de la invitación.")
    return redirect("cuenta")


@familiar(Rol.DUENO)
@require_POST
def quitar(request, pk):
    m = get_object_or_404(Miembro, pk=pk, familia=request.familia)
    if m.rol == Rol.DUENO:
        raise Http404
    auditar("persona quitada", request, request.familia, m.usuario.email)
    m.delete()
    return redirect("cuenta")


@familiar(Rol.DUENO)
@require_POST
def soporte(request):
    f = request.familia
    f.soporte_hasta = None if f.permite_soporte else timezone.now() + timedelta(hours=24)
    f.save(update_fields=["soporte_hasta"])
    auditar("permiso de soporte", request, f, "24 horas" if f.soporte_hasta else "retirado")
    return redirect("cuenta")


@familiar(Rol.DUENO)
@reauthentication_required
@require_GET
def descargar(request):
    f = request.familia
    datos = {
        "familia": f.nombre,
        "generado": timezone.now(),
        "personas": [
            {"nombre": m.usuario.nombre, "correo": m.usuario.email, "rol": m.rol}
            for m in Miembro.objects.filter(familia=f).select_related("usuario")
        ],
        "tv": list(Tv.objects.values("id", "nombre", "modelo", "version", "creado", "visto")),
        "dias": list(Dia.objects.order_by("dia").values("tv", "dia", "segundos", "limite")),
        "uso": list(Uso.objects.order_by("dia").values("tv", "dia", "app", "nombre", "segundos")),
        "eventos": list(
            Evento.objects.order_by("momento").values("tv", "momento", "tipo", "motivo", "minutos")
        ),
        "hijos": list(Persona.objects.values("tv", "ident", "nombre", "color")),
        "historial": list(
            Tramo.objects.order_by("desde").values(
                "tv", "desde", "segundos", "bloqueo", "app", "nombre", "quien"
            )
        ),
        "registro": list(
            Auditoria.objects.filter(familia=f.pk)
            .order_by("momento")
            .values("momento", "accion", "correo", "detalle")
        ),
    }
    auditar("datos descargados", request, f)
    r = HttpResponse(
        json.dumps(datos, default=str, ensure_ascii=False, indent=1),
        content_type="application/json; charset=utf-8",
    )
    r["Content-Disposition"] = 'attachment; filename="tv-timer.json"'
    return r


@familiar(Rol.DUENO)
@reauthentication_required
def borrar(request):
    f, u = request.familia, request.user
    if request.method == "POST" and request.POST.get("nombre", "").strip() == f.nombre:
        auditar("cuenta borrada", request, f)
        f.delete()  # se lleva TV, uso, eventos, invitaciones y pertenencias
        logout(request)
        u.delete()
        messages.success(request, "Se borró la cuenta y todo el historial de sus TV.")
        return redirect("account_login")
    return render(
        request,
        "tv/borrar.html",
        {"familia": f, "seccion": "cuenta", "mal": request.method == "POST"},
    )


def invitacion(request, token):
    if excedido(f"invitacion:{ip(request)}", 30, 3600):
        raise Http404
    i = invitaciones.buscar(token)
    if not i:
        return render(
            request,
            "tv/aviso.html",
            {
                "titulo": "Esta invitación ya no sirve",
                "texto": "Venció o ya se usó. Pide otra a tu familia.",
            },
            status=404,
        )
    if not request.user.is_authenticated:
        request.session["invitacion"] = token
        return render(request, "tv/invitacion.html", {"i": i})
    if request.user.email != i.correo or Miembro.objects.filter(usuario=request.user).exists():
        return render(
            request,
            "tv/aviso.html",
            {
                "titulo": "La invitación es para otra cuenta",
                "texto": "Ya perteneces a una familia, o la invitación llegó a otro correo.",
            },
            status=403,
        )
    if request.method == "POST":
        auditar("invitación aceptada", request, i.familia)
        invitaciones.aceptar(i, request.user)
        request.session.pop("invitacion", None)
        return redirect("inicio")
    return render(request, "tv/invitacion.html", {"i": i})


# --- Operación del servicio ---------------------------------------------------------------------


@operador
@require_GET
def operacion(request):
    ahora, q = timezone.now(), request.GET.get("q", "").strip()
    familias = Familia.objects.order_by("-creada")
    if q:
        porcorreo = Miembro.objects.filter(usuario__email__icontains=q).values("familia")
        familias = (
            familias.filter(pk=int(q))
            if q.isdecimal() and len(q) < 10
            else (familias.filter(pk__in=porcorreo))
        )
    familias = list(familias[:100])
    correos = dict(
        Miembro.objects.filter(rol=Rol.DUENO, familia__in=familias).values_list(
            "familia", "usuario__email"
        )
    )
    with alcance(operador=True):
        por = {
            x["familia"]: x
            for x in Tv.objects.values("familia").annotate(
                n=Count("id"), visto=Max("visto"), rechazos=Sum("rechazos")
            )
        }
        versiones = list(Tv.objects.values("version").annotate(n=Count("id")).order_by("-n")[:8])
        total_tv = Tv.objects.count()
    filas = []
    for f in familias:
        t = por.get(f.pk, {"n": 0, "visto": None, "rechazos": 0})
        mal = ""
        if f.suspendida:
            mal = "Suspendida"
        elif t["rechazos"]:
            mal = "Firma rechazada"
        elif t["n"] and (not t["visto"] or ahora - t["visto"] > timedelta(days=2)):
            mal = "Sin conexión"
        filas.append(
            {
                "f": f,
                "correo": correos.get(f.pk, ""),
                "tv": t["n"],
                "visto": t["visto"],
                "mal": mal,
                "estado": mal or ("Al día" if t["n"] else "Sin TV"),
            }
        )
    filas.sort(key=lambda x: not x["mal"])
    mayor = versiones[0]["n"] if versiones else 1
    return render(
        request,
        "tv/operacion.html",
        {
            "filas": filas,
            "revisar": sum(bool(x["mal"]) for x in filas),
            "cuentas": Familia.objects.count(),
            "total_tv": total_tv,
            "versiones": [{**v, "pct": 100 * v["n"] // mayor} for v in versiones],
            "registro": Auditoria.objects.exclude(accion__in=("ingreso", "salida")).order_by(
                "-momento"
            )[:12],
            "q": q,
        },
    )


@operador
@require_GET
def operacion_uso(request, pk):
    f = get_object_or_404(Familia, pk=pk)
    if not f.permite_soporte:
        raise Http404
    auditar("operador vio el uso", request, f, "con permiso de la familia")
    hoy = timezone.localdate()
    with alcance(familia=f.pk):
        return render(
            request,
            "tv/operacion_uso.html",
            {
                "f": f,
                "tvs": [_tarjeta(t, hoy) for t in Tv.objects.select_related("estado")],
                "apps": _apps(Uso.objects.filter(dia=hoy)),
                "sucesos": _sucesos(Evento.objects.all(), 20),
            },
        )


@operador
@reauthentication_required
@require_POST
def suspender(request, pk):
    f = get_object_or_404(Familia, pk=pk)
    f.suspendida = not f.suspendida
    f.save(update_fields=["suspendida"])
    auditar("cuenta suspendida" if f.suspendida else "cuenta reactivada", request, f)
    return redirect("operacion")


@require_GET
def salud(request):
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return JsonResponse({"ok": True})
