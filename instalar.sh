#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Deja listo el servidor en una VM nueva con Debian 12 o 13, o Ubuntu LTS (22.04, 24.04 o 26.04):
# instala Docker, crea .env e inicia todo.
# Uso: sudo ./instalar.sh DIRECCION [opciones de preparar.sh]
# Sin DIRECCION, en una terminal, abre el asistente.
set -euo pipefail
# Una VM recién creada suele estar actualizándose sola: espera su turno en vez de fallar.
apt_() { apt-get -o DPkg::Lock::Timeout=600 -y -q "$@"; }
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "Ejecuta con sudo." >&2; exit 1; }
if [[ ! -e .env && $# == 0 && -t 0 ]]; then exec ./asistente.sh; fi
[[ -e .env || $# -gt 0 ]] || { ./preparar.sh --help; exit 2; }
# shellcheck disable=SC1091
. /etc/os-release
case "$ID-$VERSION_ID" in
debian-12 | debian-13 | ubuntu-22.04 | ubuntu-24.04 | ubuntu-26.04) ;;
*)
    echo "Este instalador admite Debian 12 y 13, y Ubuntu 22.04, 24.04 y 26.04 LTS." >&2
    echo "En otro sistema, instala Docker y usa ./preparar.sh" >&2
    exit 1
    ;;
esac

# Las líneas con «==>» son las que muestra el asistente mientras espera.
if ! docker compose version >/dev/null 2>&1; then
    echo "==> Docker desde su repositorio oficial"
    export DEBIAN_FRONTEND=noninteractive
    apt_ update
    apt_ install ca-certificates curl
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/"$ID"/gpg -o /etc/apt/keyrings/docker.asc
    cat >/etc/apt/sources.list.d/docker.sources <<T
Types: deb
URIs: https://download.docker.com/linux/$ID
Suites: $VERSION_CODENAME
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
T
    apt_ update
    apt_ install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

echo "==> Parches de seguridad del sistema"
export DEBIAN_FRONTEND=noninteractive
apt_ update
apt_ install unattended-upgrades iproute2 >/dev/null
[[ -e .env ]] || ./preparar.sh "$@"
dato() { sed -n "s/^$1=//p" .env; }

# Hasta la 1.1.0, con sudo la carpeta quedaba de otro usuario y las copias no se podían guardar.
mkdir -p copias
chown "$(dato PROPIETARIO)" copias

ocupados() { ss -Hltnp "( sport = :$(dato PUERTO_HTTP) or sport = :$(dato PUERTO_HTTPS) )"; }
if [[ ! $(docker compose ps -q web) && $(ocupados) ]]; then
    echo "Otro programa ya usa el puerto $(dato PUERTO_HTTP) o $(dato PUERTO_HTTPS):" >&2
    ocupados >&2
    echo "Detenlo, o cambia PUERTO_HTTP y PUERTO_HTTPS en .env, y ejecuta de nuevo ./instalar.sh" >&2
    exit 1
fi

echo "==> Descarga y construcción (es lo que más tarda)"
docker compose build
echo "==> Inicio de los servicios"
# Segundo intento por si un puerto recién liberado aún no está disponible.
docker compose up -d --wait bd panel web copias || {
    ocupados >&2
    sleep 10
    docker compose up -d --wait bd panel web copias
}
echo
docker compose ps --format 'table {{.Service}}\t{{.Status}}'
echo
case $(dato HTTPS) in
no) url="http://$(dato DIRECCION):$(dato PUERTO_HTTP)" ;;
proxy) url="https://$(dato DIRECCION)" ;;
*) url="https://$(dato DIRECCION):$(dato PUERTO_HTTPS)" ;;
esac
[[ $url == http://* ]] && url=${url%:80} || url=${url%:443}
echo "Abre en el navegador:  $url"
echo "Código de registro:    $(dato CODIGO_REGISTRO)"
