#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba el panel ya iniciado, desde fuera, como lo usarían dos familias, sus TV y un atacante.

./pruebas/probar.sh        inicia una copia aparte en otros puertos, prueba y la borra
"""

import base64
import html
import http.cookiejar
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.twofactor.totp import TOTP

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from herramientas.tv_simulado import APPS, TvSimulado, resumen  # noqa: E402

BASE = os.environ["PANEL"]
CODIGO = os.environ["CODIGO_REGISTRO"]
TLS = ssl.create_default_context(cafile=os.environ["RAIZ"])
TLS.minimum_version = ssl.TLSVersion.TLSv1_2
urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=TLS)))
CLAVE = "Una-clave-larga-73"
hechas = malas = 0


def ok(cond, que):
    global hechas
    hechas += 1
    print(("  bien  " if cond else "  MAL   ") + que, flush=True)
    if not cond:
        global malas
        malas += 1
        if "SEGUIR" not in os.environ:
            sys.exit(1)


class Navegador:
    def __init__(self):
        self.extra = {}
        self.jar = http.cookiejar.CookieJar()
        self.o = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=TLS)
        )

    def _pedir(self, ruta, datos=None, cab=None):
        r = urllib.request.Request(
            urllib.parse.urljoin(BASE, ruta), datos, (cab or {}) | self.extra
        )
        try:
            f = self.o.open(r, timeout=20)
        except urllib.error.HTTPError as e:
            f = e
        self.codigo, self.url, self.cab = f.status, f.url, f.headers
        self.txt = f.read().decode()
        return self

    def ver(self, ruta):
        return self._pedir(ruta)

    def enviar(self, ruta, desde=None, **d):
        """Como un navegador: toma el testigo CSRF de la página que tiene el formulario."""
        if desde:
            self.ver(desde)
        m = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', self.txt)
        d["csrfmiddlewaretoken"] = m[1] if m else ""
        return self._pedir(ruta, urllib.parse.urlencode(d).encode(), {"Referer": BASE + "/"})

    def registrar(self, nombre, familia, correo, codigo=CODIGO, **mas):
        return self.enviar(
            "/cuenta/signup/",
            "/cuenta/signup/",
            nombre=nombre,
            familia=familia,
            email=correo,
            password1=CLAVE,
            password2=CLAVE,
            codigo=codigo,
            acepto="on",
            **mas,
        )

    def entrar(self, correo, clave=CLAVE):
        return self.enviar("/cuenta/login/", "/cuenta/login/", login=correo, password=clave)


def rechaza(f, *codigos):
    try:
        f()
    except urllib.error.HTTPError as e:
        return e.code in codigos
    except (urllib.error.URLError, ConnectionError):
        return 0 in codigos  # el servidor cortó la conexión
    return False


def en_panel(codigo):
    """Ejecuta Python dentro del contenedor, con el mismo rol de base de datos que el panel."""
    r = subprocess.run(
        ["docker", "compose", "exec", "-T", "panel", "python", "manage.py", "shell", "-c", codigo],
        capture_output=True,
        text=True,
    )
    return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else r.stderr


def vincular(nav, tv, nombre):
    c = tv.pedir()["codigo"]
    nav.enviar("/agregar", "/agregar", codigo=c)
    pagina = nav.url
    nav.enviar(pagina, nombre=nombre)
    e = tv.consultar()
    ok(
        f'class="numero">{e["numero"]}<' in nav.txt,
        f"{nombre}: el mismo número en el TV y el celular",
    )
    tv.confirmar(e["numero"])
    return e


a, b, x = Navegador(), Navegador(), Navegador()
print("Cuentas")
ok(x.ver("/").url.endswith("/cuenta/login/?next=/"), "sin cuenta no se ve nada")
x.registrar("Eva", "Intrusa", "eva@ejemplo.com", codigo="mal")
ok("código de registro no es correcto" in x.txt, "sin el código de registro no se crea la cuenta")
a.registrar("Carmen", "Familia Rojas", "carmen@ejemplo.com")
ok(a.codigo == 200 and "Agrega tu primer TV" in a.txt, "Carmen crea su familia")
b.registrar("Pedro", "Familia Soto", "pedro@ejemplo.com")
ok("Agrega tu primer TV" in b.txt, "Pedro crea la suya")
for c in a.jar:
    if "sesion" in c.name:
        ok(
            c.secure and c.name.startswith("__Host-") and c.has_nonstandard_attr("HttpOnly"),
            "la sesión viaja solo por HTTPS y no la lee JavaScript",
        )
ok("script-src 'self'" in a.cab["Content-Security-Policy"], "política de contenido estricta")
r = a._pedir("/mi-cuenta/soporte", b"csrfmiddlewaretoken=x", {"Referer": BASE + "/"})
ok(r.codigo == 403, "un formulario de otro sitio se rechaza (CSRF)")

print("Vincular")
ta, tb = TvSimulado(BASE), TvSimulado(BASE, "<script>alert(1)</script>")
ta.pedir()
ok(ta.consultar()["estado"] == "esperando", "el TV espera a que escriban el código")
ok(rechaza(lambda: ta.confirmar(50), 409), "el TV no puede confirmar sin cuenta")
a.enviar("/agregar", "/agregar", codigo="BBBB-CCCC")
ok("no existe o ya venció" in a.txt, "un código inventado no sirve")
e = vincular(a, ta, "Sala")
ok(e["correo"] == "carmen@ejemplo.com", "el TV muestra el correo de la cuenta")
vincular(b, tb, "Cuarto")
b.ver("/agregar")

tc = TvSimulado(BASE)
c = tc.pedir()["codigo"]
a.enviar("/agregar", "/agregar", codigo=c)
pagina = a.url
ok(
    b.ver(pagina).codigo == 404,
    "otra cuenta no puede seguir un código ajeno aunque sepa la dirección",
)
a.enviar(pagina, pagina, nombre="Cocina")
b.enviar("/agregar", "/agregar", codigo=c)
ok("no existe o ya venció" in b.txt, "un código ya usado no se puede tomar otra vez")
n = tc.consultar()["numero"]
raiz = x.ver("/raiz.crt").txt
ok(raiz == Path(os.environ["RAIZ"]).read_text(), "el TV recibe la raíz por la misma dirección")
ok('data-huella="/raiz.crt"' in a.txt, "la página muestra la huella del certificado")
ok(rechaza(lambda: tc.confirmar(10 + (n - 9) % 90), 409), "con otro número no se vincula")

print("Uso")
# El día del panel, no el de este equipo: con otra zona horaria, a cierta hora no coinciden.
hoy = datetime.now(ZoneInfo(os.environ.get("ZONA", "America/Lima"))).date()
ev = {
    "id": str(uuid.uuid4()),
    "t": int(time.time()),
    "tipo": "extra",
    "motivo": "manual",
    "minutos": 15,
}
ta.informar(resumen(hoy - timedelta(days=1), [30, 20, 10]))
ta.informar(resumen(hoy, [55, 40, 0], eventos=[ev]))
ta.informar(resumen(hoy, [55, 40, 0], eventos=[ev]))
tb.informar(resumen(hoy, [0, 0, 33], limite=None))
a.ver("/")
ok("Hoy, 1 h 35 min en 1 TV" in a.txt and "25 min" in a.txt, "Carmen ve el uso y lo que queda")
ok(a.txt.count("15 minutos más") == 1, "un suceso repetido se cuenta una vez")
ok("33 min" not in a.txt and "Cuarto" not in a.txt, "Carmen no ve nada de Pedro")
b.ver("/")
ok(
    "33 min" in b.txt and "1 h 35" not in b.txt and ">Sala<" not in b.txt,
    "Pedro no ve nada de Carmen",
)
b.ver(f"/tv/{tb.id}")
ok("<script>alert" not in b.txt and "&lt;script&gt;" in b.txt, "el modelo que dice el TV se escapa")
a.ver(f"/tv/{ta.id}?dias=31")
ok(a.codigo == 200 and "Promedio de 1 h 17 min" in a.txt, "detalle de 31 días con su promedio")

for motivo in "ninguno manual ciclo dormir total_tv app permiso".split():
    sucesos = [
        {**ev, "id": str(uuid.uuid4()), "tipo": t, "motivo": motivo, "minutos": m}
        for t, m in (("bloqueo", 0), ("libre", 0), ("extra", -1))
    ]
    r = resumen(hoy, [55, 40, 0], bloqueo=motivo, eventos=sucesos)
    r["apps"][0] |= {"nombre": "Pequeños Niños – Canción", "limite_s": 3600, "pausas": 3}
    r["ciclo"] = {"activo": True, "usado_s": 60, "restante_s": 10800}
    ok(ta.informar(r)["ok"], f"acepta el resumen de la app con el motivo «{motivo}»")
ok("Pequeños Niños – Canción" in a.ver("/").txt, "y muestra los nombres con tildes")

print("Historial por hijo")
r = ta.informar(resumen(hoy, [55, 40, 0]))
ok(r["esquema"] == 2, "el panel le dice al TV que entiende el historial")
ZONA = ZoneInfo(os.environ.get("ZONA", "America/Lima"))


def rato(dias, hora, minutos, quien, app=0, tipo="uso"):
    """Un rato de hace unos días, a esa hora del panel."""
    d = datetime.combine(hoy - timedelta(days=dias), datetime.min.time(), ZONA)
    t = int((d + timedelta(hours=hora)).timestamp())
    p, n = APPS[app] if tipo == "uso" else ("dormir", "dormir")
    return {
        "desde": t,
        "hasta": t + minutos * 60,
        "tipo": tipo,
        "app": p,
        "nombre": n,
        "quien": quien,
    }


def con_historial(tramos, personas):
    return resumen(hoy, [55, 40, 0]) | {"esquema": 2, "tramos": tramos, "personas": personas}


HIJOS = [
    {"id": "Mateo", "nombre": "Mateo", "color": 0},
    {"id": "*0a1b2c3d", "nombre": "Lucía", "color": 6},
]
RATOS = [
    rato(1, 9, 30, "Mateo"),
    rato(1, 10, 20, "*0a1b2c3d", 1),
    rato(1, 11, 5, ""),
    rato(1, 12, 45, "*", 1),
    rato(1, 21, 10, "Mateo", tipo="bloqueo"),
    rato(2, 9, 60, "*0a1b2c3d"),
]
ta.informar(con_historial(RATOS, HIJOS))
ta.informar(con_historial(RATOS, HIJOS))
ayer = f"/historial?dia={hoy - timedelta(days=1)}"
a.ver(ayer)
ok("1 h 40 min</h1>" in a.txt, "suma lo visto en el día, sin contar los bloqueos ni repetir")
ok(
    all(x in a.txt for x in ("Mateo", "Lucía", "Padre", "Sin identificar", "Fuera de horario")),
    "cada rato lleva su etiqueta, también los bloqueos",
)
de = {
    n: a.ver(ayer + "&quien=" + urllib.parse.quote(q)).txt
    for n, q in (("m", "p:Mateo"), ("l", "p:Lucía"), ("p", "padre"), ("s", "sin"))
}
ok(
    "30 min</h1>" in de["m"]
    and "20 min</h1>" in de["l"]
    and "45 min</h1>" in de["p"]
    and ", 5 min</h1>" in de["s"],
    "los filtros separan a cada hijo, al padre y lo que no se sabe",
)
ok(
    de["m"].count("<time") == 2 and "Netflix" not in de["m"],
    "y la lista muestra solo lo de esa etiqueta",
)
largo = [RATOS[0] | {"hasta": RATOS[0]["hasta"] + 600}]
HIJOS[0]["nombre"] = "Teo"
ta.informar(con_historial(largo, HIJOS))
a.ver(ayer + "&quien=p%3ATeo")
ok("40 min</h1>" in a.txt, "un rato en curso crece, y un cambio de nombre conserva su historial")
a.ver("/resumen?dias=7")
ok("Por hijo" in a.txt and "2 h 50 min" in a.txt, "el resumen compara a todos")
ok(a.txt.index("Lucía</span>") < a.txt.index("Teo</span>"), "de quien vio más a quien vio menos")
a.ver("/resumen?dias=7&quien=" + urllib.parse.quote("p:Lucía"))
ok("Solo lo de Lucía" in a.txt and "1 h 20 min" in a.txt, "y se puede imprimir el de uno solo")
for ruta in ("/historial", ayer, "/resumen?dias=31"):
    b.ver(ruta)
    ok("Lucía" not in b.txt and "Teo" not in b.txt, f"Pedro no ve a los hijos de Carmen: {ruta}")
ok(
    b.ver(f"{ayer}&tv={ta.id}").codigo == 200 and "Sala" not in b.txt,
    "ni pidiendo el TV de ella por su dirección",
)
malos = [
    con_historial([rato(1, 9, 30, "x\ny")], HIJOS),
    con_historial([rato(1, 9, 30, "x") | {"hasta": 5}], HIJOS),
    con_historial([rato(1, 9, 30, "x") | {"titulo": "no debe salir del TV"}], HIJOS),
    con_historial([rato(1, 9, 30, "x")] * 201, HIJOS),
    con_historial([], [{"id": "a", "nombre": "a", "color": 8}]),
]
ok(all(rechaza(lambda m=m: ta.informar(m), 422) for m in malos), "rechaza ratos mal formados")
x_ = "<script>alert(2)</script>"
tb.informar(con_historial([rato(1, 9, 30, "h")], [{"id": "h", "nombre": x_, "color": 1}]))
b.ver(ayer)
ok("<script>alert(2)" not in b.txt and "&lt;script&gt;" in b.txt, "el nombre de un hijo se escapa")
for ruta in ("/historial?dia=ayer", "/historial?dia=9999-99-99", "/resumen?dias=x&tv=y&quien=z"):
    ok(a.ver(ruta).codigo == 200, f"una dirección rara no falla: {ruta}")
v = en_panel(
    "from datetime import timedelta; from django.utils import timezone; from types import SimpleNamespace as N\n"
    "from tv.vistas import _dia_de; h = timezone.localdate(); y = h - timedelta(days=1); t = timezone.now()\n"
    "f = lambda dia, visto: str(_dia_de(N(estado=N(dia=dia), visto=visto), h) == y)\n"
    "print(f(y, t), f(y, t - timedelta(hours=1)), f(h, t))"
)
ok(v == "True False False", "de madrugada, un TV que aún vive el día anterior no sale en cero")

print("Conexión")
for ruta in ("/", "/v1/vinculos", "/raiz.crt"):
    x._pedir(ruta, cab={"Host": "192.168.1.99"})
    ok(
        x.codigo == 421 and "responde en localhost" in x.txt,
        f"con otra dirección, {ruta} dice cuál es la correcta",
    )
v = en_panel(
    "import json, time; from unittest.mock import patch\n"
    "from django.test import RequestFactory; from tv.api import pedir\n"
    f"d = json.dumps({{'clave': '{ta.publica()}', 'modelo': 'x', 'version': '3.47.10'}})\n"
    "t = time.time() // 600 * 600 + 1\n"
    "def p(s):\n"
    "  with patch('time.time', lambda: t + s):\n"
    "    r = RequestFactory().post('/v1/vinculos', d, 'application/json', REMOTE_ADDR='192.0.2.9')\n"
    "    return pedir(r).status_code\n"
    "print([p(0) for _ in range(11)][-2:], p(601))"
)
ok(v == "[200, 429] 200", "tras 10 códigos hay que esperar, y bastan 10 minutos")
# Varias páginas a la vez, para que el panel guarde más de una conexión con la base
with ThreadPoolExecutor(8) as grupo:
    list(grupo.map(lambda _: urllib.request.urlopen(BASE + "/salud", timeout=20).read(), range(40)))
subprocess.run(["docker", "compose", "restart", "-t", "5", "bd"], check=True, capture_output=True)
subprocess.run(["docker", "compose", "up", "-d", "--wait", "bd"], check=True, capture_output=True)
ok(
    not any(rechaza(lambda: ta.informar(resumen(hoy, [55, 40, 0])), 500) for _ in range(8)),
    "si la base se reinicia, el TV sigue enviando sin errores",
)

print("Una familia contra otra")
ok(b.ver(f"/tv/{ta.id}").codigo == 404, "Pedro no abre el TV de Carmen")
ok(
    b.enviar(f"/tv/{ta.id}/desvincular", "/agregar").codigo == 404,
    "Pedro no desvincula el TV de Carmen",
)
ok(b.ver("/operacion").codigo == 404, "la página de operación no existe para él")
v = en_panel(
    "from tv.models import *; print(Tv.objects.count(), Uso.objects.count(), "
    "Dia.objects.count(), Estado.objects.count(), Evento.objects.count(), "
    "Persona.objects.count(), Tramo.objects.count())"
)
ok(v == "0 0 0 0 0 0 0", "una consulta que olvida filtrar recibe cero filas")
v = en_panel(
    "from tv.models import *; from tv.seguridad import alcance; f=list(Familia.objects.order_by('pk'))\n"
    "with alcance(familia=f[1].pk): n=[t.nombre for t in Tv.objects.all()]\n"
    "print(n, Tv.objects.count())"
)
ok(v == "['Cuarto'] 0", "el permiso termina con la transacción y no pasa a la siguiente")
v = en_panel(
    "from tv.models import *; from tv.seguridad import alcance; from django.db import Error\n"
    "f=list(Familia.objects.order_by('pk'))\ntry:\n"
    "  with alcance(familia=f[1].pk):\n    Tv.objects.create(familia=f[0],nombre='x',modelo='x',version='1',clave=b'')\n"
    "  print('entro')\nexcept Error as e: print('row-level' in str(e))"
)
ok(v == "True", "tampoco se puede escribir en la familia de otro")
v = en_panel(
    "from tv.models import *; from django.db import Error\n"
    "try:\n  Auditoria.objects.all().delete(); print('borro')\nexcept Error: print('no')"
)
ok(v == "no", "el panel no puede borrar la auditoría")
v = en_panel(
    "from django.db import connection as c, Error\nk=c.cursor()\n"
    "try:\n  k.execute('ALTER TABLE tv_tv DISABLE ROW LEVEL SECURITY'); print('pudo')\n"
    "except Error: print('no')"
)
ok(v == "no", "el panel no puede apagar la seguridad por filas")

print("TV falsos")
viejo = resumen(hoy, [1, 0, 0])
cuerpo = json.dumps(viejo).encode()
cab = ta.cabeceras("/v1/tv/estado", cuerpo)


def crudo(cabeceras, datos=cuerpo, ruta="/v1/tv/estado"):
    r = urllib.request.Request(BASE + ruta, datos, {"Content-Type": "application/json"} | cabeceras)
    return urllib.request.urlopen(r, timeout=10).read()


crudo(cab)
ok(rechaza(lambda: crudo(cab), 409), "un envío copiado y repetido se rechaza")
cab = ta.cabeceras("/v1/tv/estado", cuerpo)
ok(
    rechaza(lambda: crudo(cab, cuerpo.replace(b"60", b"61", 1)), 401),
    "un envío alterado se rechaza",
)
ok(
    rechaza(lambda: crudo(ta.cabeceras("/v1/tv/estado", cuerpo), ruta="/v1/tv/desvincular"), 401),
    "una firma no sirve para otra acción",
)
ok(
    rechaza(
        lambda: crudo(ta.cabeceras("/v1/tv/estado", cuerpo, int(time.time() * 1000) - 900000)), 401
    ),
    "un envío de hace 15 minutos se rechaza",
)
ta.ms = int(time.time() * 1000)
falso = TvSimulado(BASE)
falso.id = ta.id
ok(rechaza(lambda: falso.informar(viejo), 401), "otro aparato no puede hacerse pasar por el TV")
ok(rechaza(lambda: crudo({}), 401), "sin firma no entra")
ok(rechaza(lambda: ta.informar(viejo | {"extra": 1}), 422), "un campo desconocido se rechaza")
ok(rechaza(lambda: ta.informar(viejo | {"dia": "2020-01-01"}), 422), "un día lejano se rechaza")
p384 = ec.generate_private_key(ec.SECP384R1())
otro = TvSimulado(BASE)
otro.clave = p384
ok(rechaza(otro.pedir, 422), "solo se aceptan claves P-256")
ok(rechaza(lambda: crudo({}, b"x" * 2_000_000), 413, 400, 401, 0), "un envío enorme se corta")

print("Personas y permisos")
a.enviar("/mi-cuenta/invitar", "/mi-cuenta", correo="luis@ejemplo.com", rol="lector")
enlace = html.unescape(re.search(r'id="enlace" value="([^"]+)"', a.txt)[1])
ok('id="enlace"' not in a.ver("/mi-cuenta").txt, "el enlace de invitación se muestra una vez")
luis = Navegador()
luis.ver(enlace)
ok("Te invitaron a Familia Rojas" in luis.txt, "Luis abre la invitación")
d = {"nombre": "Luis", "password1": CLAVE, "password2": CLAVE, "acepto": "on"}
luis.enviar("/cuenta/signup/", "/cuenta/signup/", email="otro@ejemplo.com", **d)
ok("Usa el correo al que llegó" in luis.txt, "la invitación solo vale para su correo")
luis.enviar("/cuenta/signup/", "/cuenta/signup/", email="luis@ejemplo.com", **d)
ok("Sala" in luis.txt and "Agregar TV</a>" in luis.txt, "Luis entra y ve los TV")
ok(luis.ver("/agregar").codigo == 403, "Luis solo mira: no agrega TV")
luis.ver("/mi-cuenta")
ok(luis.enviar(f"/tv/{ta.id}/desvincular").codigo == 403, "ni los desvincula")
ok(
    luis.enviar("/mi-cuenta/invitar", "/mi-cuenta", correo="z@z.com", rol="adulto").codigo == 403,
    "ni invita a otros",
)
ok(Navegador().ver(enlace).codigo == 404, "la invitación usada ya no sirve")

print("Segundo factor")
a.ver("/cuenta/2fa/totp/activate/")
if "reauthenticate" in a.url:
    a.enviar(a.url, password=CLAVE)
secreto = re.search(
    r'(?:id="authenticator_secret"|name="authenticator_secret")[^>]*value="([A-Z2-7]+)"', a.txt
)
secreto = secreto or re.search(r'value="([A-Z2-7]{16,})"', a.txt)


def totp():
    s = secreto[1]
    k = base64.b32decode(s + "=" * (-len(s) % 8))
    return (
        TOTP(k, 6, hashes.SHA1(), 30, enforce_key_length=False).generate(int(time.time())).decode()
    )  # noqa: S303


a.enviar(a.url, code=totp())
ok(a.codigo == 200, "Carmen activa el segundo factor")
v = en_panel(
    "from allauth.mfa.models import Authenticator as A; import json\n"
    "print([k.data['secret'][:5] for k in A.objects.filter(type='totp')])"
)
ok(v == "['gAAAA']", "su secreto queda cifrado en la base")
a2 = Navegador()
a2.entrar("carmen@ejemplo.com")
ok(
    "/2fa/authenticate" in a2.url and "Sala" not in a2.ver("/").txt,
    "la contraseña sola ya no alcanza",
)

print("Operación")
subprocess.run(
    [
        "docker",
        "compose",
        "exec",
        "-T",
        "panel",
        "python",
        "manage.py",
        "operador",
        "carmen@ejemplo.com",
    ],
    check=True,
    capture_output=True,
)
subprocess.run(
    [
        "docker",
        "compose",
        "exec",
        "-T",
        "panel",
        "python",
        "manage.py",
        "operador",
        "luis@ejemplo.com",
    ],
    check=True,
    capture_output=True,
)
ok("/2fa/" in luis.ver("/operacion").url, "sin segundo factor no se opera")
a.ver("/operacion")
ok(a.codigo == 200 and "pedro@ejemplo.com" in a.txt, "la operadora ve las cuentas")
ok("Disney" not in a.txt and "33 min" not in a.txt, "pero no el uso")
num = re.search(r'scope="row">(\d+)</th><td>pedro', a.txt)[1]
ok(a.ver(f"/operacion/{num}").codigo == 404, "sin permiso de la familia, el uso no se abre")
b.enviar("/mi-cuenta/soporte", "/mi-cuenta")
ok("Puede ver el uso hasta" in b.txt, "Pedro da permiso por 24 horas")
ok("Disney+" in a.ver(f"/operacion/{num}").txt, "ahora sí se ve")
ok(
    "operador vio el uso" in b.ver("/mi-cuenta/descargar").txt or "reauth" in b.url,
    "y Pedro lo puede comprobar en sus datos",
)
if "reauth" in b.url:
    b.enviar(b.url, password=CLAVE)
ok("operador vio el uso" in b.txt and "Familia Rojas" not in b.txt, "la descarga trae solo lo suyo")
a.enviar(f"/operacion/{num}/suspender", "/operacion")
if "reauth" in a.url:
    a.enviar(a.url, password=CLAVE)
    a.enviar(f"/operacion/{num}/suspender", "/operacion")
ok(b.ver("/").codigo == 403 and "suspendida" in b.txt, "una cuenta suspendida deja de entrar")
ok(rechaza(lambda: tb.informar(resumen(hoy, [1, 1, 1])), 403), "y sus TV dejan de enviar")
a.enviar(f"/operacion/{num}/suspender", "/operacion")
ok(b.ver("/").codigo == 200, "al reactivarla vuelve")

print("Ataques")
z = Navegador()
z.registrar("Eva", "Eva", "carmen@ejemplo.com", codigo="mal")
con = "registrado" in z.txt
z.registrar("Eva", "Eva", "nadie@ejemplo.com", codigo="mal")
ok(
    not con and "código de registro no es" in z.txt,
    "sin el código no se averigua qué correos existen",
)
nulo = TvSimulado(BASE)
ok(
    rechaza(
        lambda: nulo.enviar(
            "/v1/vinculos", {"clave": nulo.publica(), "modelo": "x", "version": "\0"}, False
        ),
        422,
    ),
    "un carácter nulo se rechaza sin error interno",
)
h = ta.cabeceras("/v1/tv/estado", cuerpo) | {"X-TVTimer-Hora": "9" * 400}
ok(rechaza(lambda: crudo(h), 401), "una hora gigante se rechaza sin error interno")
ta.ms = int(time.time() * 1000)
futuro = {**ev, "id": str(uuid.uuid4()), "t": 4102444800, "minutos": 999}
ta.informar(resumen(hoy, [55, 40, 0], eventos=[futuro]))
ok("999 minutos" not in a.ver("/").txt, "un suceso del año 2100 se ignora")
corte = None
for i in range(4):
    muchas = [
        {"paquete": f"x{i}.y{j}", "nombre": "x", "usado_s": 1, "limite_s": None, "pausas": 0}
        for j in range(300)
    ]
    if rechaza(lambda m=muchas: ta.informar(resumen(hoy, [55, 40, 0]) | {"apps": m}), 422):
        corte = i
        break
ok(corte, "un TV no puede llenar el disco con apps inventadas")

# Conexiones que mandan el cuerpo gota a gota para ocupar todos los hilos del panel
sitio = urllib.parse.urlparse(BASE)
lentas = []
for _ in range(40):
    c = TLS.wrap_socket(
        socket.create_connection((sitio.hostname, sitio.port), 10), server_hostname=sitio.hostname
    )
    cab = "".join(f"{k}: {v}\r\n" for k, v in ta.cabeceras("/v1/tv/estado", b"x").items())
    c.sendall(
        f"POST /v1/tv/estado HTTP/1.1\r\nHost: {sitio.netloc}\r\n{cab}"
        "Content-Length: 1000\r\n\r\n{".encode()
    )
    lentas.append(c)
time.sleep(2)
t = time.time()
try:
    urllib.request.urlopen(BASE + "/salud", timeout=8).read()
    ok(time.time() - t < 2, "40 conexiones lentas no detienen el panel")
except OSError:
    ok(False, "40 conexiones lentas no detienen el panel")
time.sleep(16)
cortadas = 0
for c in lentas:
    c.settimeout(1)
    try:
        cortadas += c.recv(500) == b"" or True
    except TimeoutError:
        pass
    except OSError:
        cortadas += 1
    c.close()
ok(cortadas == 40, "y el servidor las corta solo")

print("Irse")
tb.enviar("/v1/tv/desvincular", {})
ok(
    rechaza(lambda: tb.informar(resumen(hoy, [1, 1, 1])), 410),
    "el TV se desvincula solo y queda fuera",
)
b.enviar("/mi-cuenta/borrar", "/mi-cuenta/borrar", nombre="otra cosa")
ok("no coincide" in b.txt, "borrar pide escribir el nombre")
b.enviar("/mi-cuenta/borrar", nombre="Familia Soto")
ok("Se borró la cuenta" in b.txt, "Pedro borra su cuenta")
b.entrar("pedro@ejemplo.com")
ok("/cuenta/login" in b.url, "y ya no puede entrar")
for i in range(12):
    x.extra = {"X-Real-IP": f"203.0.113.{i}", "X-Forwarded-For": f"203.0.113.{i}"}
    x.entrar("carmen@ejemplo.com", "mala")
ok(
    x.codigo == 429 or "emasiados" in x.txt,
    "adivinar contraseñas se frena aunque finja otra dirección",
)
print(f"\n{hechas} comprobaciones, " + (f"{malas} MAL" if malas else "todas bien"))
sys.exit(bool(malas))
