#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Deja listo el panel en una VM nueva con Debian 12 o 13: instala Docker, crea .env e inicia todo.
# Uso: sudo ./instalar.sh DIRECCION [opciones de preparar.sh]
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "Ejecuta con sudo." >&2; exit 1; }
[[ -e .env || $# -gt 0 ]] || { ./preparar.sh --help; exit 2; }
# shellcheck disable=SC1091
. /etc/os-release
[[ $ID == debian ]] || { echo "Este instalador es para Debian. En otro sistema, instala Docker y usa ./preparar.sh" >&2; exit 1; }

if ! docker compose version >/dev/null 2>&1; then
    echo "Instalando Docker desde su repositorio oficial..."
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q
    apt-get install -y -q ca-certificates curl
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
    cat >/etc/apt/sources.list.d/docker.sources <<T
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: $VERSION_CODENAME
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
T
    apt-get update -q
    apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

# Parches de seguridad automáticos del sistema
apt-get install -y -q unattended-upgrades >/dev/null
[[ -e .env ]] || ./preparar.sh "$@"
docker compose up -d --build --wait bd panel web copias
echo
docker compose ps --format 'table {{.Service}}\t{{.Status}}'
echo
dato() { sed -n "s/^$1=//p" .env; }
[[ $(dato HTTPS) == no ]] && e=http || e=https
echo "Abre en el navegador:  $e://$(dato DIRECCION)"
echo "Código de registro:    $(dato CODIGO_REGISTRO)"
