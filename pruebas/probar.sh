#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Inicia el panel en otra carpeta, con otros puertos y datos propios; lo prueba y lo borra.
# No toca una instalación que ya exista en este equipo.
set -euo pipefail
raiz=$(cd "$(dirname "$0")/.." && pwd)
dir=$(mktemp -d)
export COMPOSE_PROJECT_NAME=tv-timer-prueba
terminar() {
    e=$?
    if ((e != 0)); then docker compose --project-directory "$dir" logs --tail 40 || true; fi
    docker compose --project-directory "$dir" down -v >/dev/null 2>&1 || true
    rm -rf "${dir:?}"
    exit "$e"
}
trap terminar EXIT
tar -C "$raiz" --exclude=.env --exclude=./copias --exclude=.git -c . | tar -C "$dir" -x
cd "$dir"
./preparar.sh localhost --https propio --modo servicio >/dev/null
sed -i 's/^PUERTO_HTTP=.*/PUERTO_HTTP=18080/; s/^PUERTO_HTTPS=.*/PUERTO_HTTPS=18443/' .env
[[ ${SIN_CONSTRUIR:-} ]] || docker compose build --quiet
docker compose up -d --wait --quiet-pull bd panel web copias >up.log 2>&1 || { cat up.log; docker compose ps -a; exit 1; }
docker compose cp web:/data/caddy/pki/authorities/local/root.crt raiz.crt >up.log 2>&1 || { cat up.log; docker compose ps -a; exit 1; }
CODIGO_REGISTRO=$(sed -n 's/^CODIGO_REGISTRO=//p' .env)
ZONA=$(sed -n 's/^ZONA=//p' .env)
export ZONA CODIGO_REGISTRO PANEL=https://localhost:18443 RAIZ=$dir/raiz.crt
"${PYTHON:-python3}" pruebas/prueba_panel.py
for m in propio publico proxy no; do
    docker compose exec -T web caddy validate --config "/etc/caddy/$m.caddy" --adapter caddyfile >up.log 2>&1 || { cat up.log; exit 1; }
done
echo "Los cuatro modos de entrada tienen una configuración válida"

echo "Copias"
docker compose exec -T copias copias hacer
docker compose exec -T copias copias limpiar
buena=$(cd copias && ls panel-*.gpg)
python3 - "copias/$buena" copias/panel-alterada.dump.gpg <<'P'
import sys
d = bytearray(open(sys.argv[1], "rb").read())
d[len(d) // 2] ^= 1
open(sys.argv[2], "wb").write(d)
P
! docker compose exec -T copias copias restaurar panel-alterada.dump.gpg >/dev/null 2>&1 || { echo "MAL: aceptó una copia alterada"; exit 1; }
echo "Una copia alterada se rechaza"
docker compose exec -T bd psql -qU postgres -d panel -c "UPDATE tv_familia SET nombre='cambiado'"
docker compose stop -t 5 panel >/dev/null 2>&1
docker compose exec -T copias copias restaurar "$buena"
[[ $(docker compose exec -T bd psql -qAtU postgres -d panel -c "SELECT string_agg(nombre, ',') FROM tv_familia") == "Familia Rojas" ]]
[[ $(docker compose exec -T bd psql -qAtU postgres -d panel -c "SELECT count(*) FROM pg_class WHERE relforcerowsecurity") == 7 ]]
docker compose up -d --wait bd panel web copias >up.log 2>&1 || { cat up.log; docker compose ps -a; exit 1; }
curl -fsS --cacert raiz.crt "$PANEL/salud"
echo; echo "La copia cifrada se restauró con su seguridad por filas y el panel volvió a iniciar"
