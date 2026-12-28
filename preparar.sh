#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Crea .env con claves nuevas. No cambia un .env que ya existe.
set -euo pipefail
cd "$(dirname "$0")"

uso() {
    cat <<'T'
Uso: ./preparar.sh DIRECCION [--https publico|propio|proxy|no] [--modo casa|servicio] [--zona America/Lima]

  DIRECCION          Dominio o IP que escribirás en el navegador, sin http://
  --https propio     Certificado creado aquí, para la red de casa (lo normal)
  --https publico    Certificado de Let's Encrypt: dominio propio y puertos 80 y 443 abiertos
  --https proxy      Ya tienes otro proxy o túnel que pone HTTPS. Agrega --proxy IP
  --https no         Sin cifrar. Solo dentro de casa
  --modo casa        Una sola familia (lo normal)
  --modo servicio    Muchas familias, cada una con su cuenta

Ejemplos:
  ./preparar.sh 192.168.88.20
  ./preparar.sh panel.midominio.com --https publico --modo servicio
T
}

direccion="" proxy="" https=propio modo=casa zona=$(cat /etc/timezone 2>/dev/null || true)
# Una VM nueva suele venir en Etc/UTC, y con esa hora el día cambiaría a las 7 de la noche en Perú.
[[ $zona == */* && $zona != Etc/* ]] || zona=America/Lima
while (($#)); do
    case $1 in
    --https) https=${2:-}; shift 2 ;;
    --modo) modo=${2:-}; shift 2 ;;
    --proxy) proxy=${2:-}; shift 2 ;;
    --zona) zona=${2:-}; shift 2 ;;
    -h | --help) uso; exit ;;
    -*) echo "Opción desconocida: $1" >&2; uso >&2; exit 2 ;;
    *) direccion=$1; shift ;;
    esac
done
[[ $direccion ]] || { uso >&2; exit 2; }
fallo() { echo "$1" >&2; exit 1; }
[[ ! -e .env ]] || fallo "Ya existe .env. Bórralo solo si quieres empezar de cero: tiene las claves de tus datos."
[[ $direccion =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || fallo "Escribe solo el dominio o la IP, sin http:// ni puerto."
[[ $https =~ ^(publico|propio|proxy|no)$ ]] || fallo "--https debe ser publico, propio, proxy o no."
[[ $modo =~ ^(casa|servicio)$ ]] || fallo "--modo debe ser casa o servicio."
[[ $zona =~ ^[A-Za-z_]+/[A-Za-z_/+-]+$ ]] || fallo "La zona horaria se escribe como America/Lima."
es_ip='^[0-9]+(\.[0-9]+){3}$'
[[ $https != publico || ! $direccion =~ $es_ip ]] || fallo "Let's Encrypt necesita un dominio, no una IP. Usa --https propio."
[[ $modo != servicio || $https != no ]] || fallo "Un servicio para otras familias necesita HTTPS."

if [[ $https == proxy ]]; then
    [[ $proxy =~ ^[0-9]+(\.[0-9]+){3}(/[0-9]+)?$ ]] || fallo "Con --https proxy indica --proxy y la IP de ese equipo."
    [[ $proxy == */* ]] || proxy+=/32
fi

clave() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
codigo=$(clave 5)
umask 077
cat >.env <<T
# Creado por preparar.sh. Guarda una copia fuera de este equipo: sin CLAVE_COPIAS no se pueden
# abrir las copias, y sin CLAVE_SECRETA nadie puede usar su segundo factor.

DIRECCION=${direccion,,}
HTTPS=$https
MODO=$modo
ZONA=$zona
PUERTO_HTTP=80
PUERTO_HTTPS=443

# Se pide al crear una cuenta. En modo servicio, REGISTRO=abierto lo quita (exige correo).
REGISTRO=codigo
CODIGO_REGISTRO=$codigo

CLAVE_SECRETA=$(clave 32)
CLAVE_COPIAS=$(clave 32)
BD_CLAVE_ADMIN=$(clave 24)
BD_CLAVE_DUENO=$(clave 24)
BD_CLAVE_APP=$(clave 24)

# Días que se conservan el uso de los TV y las copias, y dueño de la carpeta de copias
DIAS_USO=180
DIAS_COPIAS=14
PROPIETARIO=$(stat -c %u:%g .)

# Correo para avisos y para recuperar la contraseña. Opcional en casa.
CORREO_SERVIDOR=
CORREO_PUERTO=587
CORREO_USUARIO=
CORREO_CLAVE=
CORREO_REMITENTE=

# Con HTTPS=proxy: dirección del proxy que está delante
PROXY_CONFIABLE=${proxy:-127.0.0.1/32}
T
mkdir -p copias
((EUID)) || chown --reference=. copias
[[ $https == no ]] && e=http || e=https
cat <<T
Listo: se creó .env

1. Inicia:              docker compose up -d --build
2. Abre:                $e://${direccion,,}
3. Código de registro:  $codigo

Zona horaria: $zona. Si no es la tuya, cambia ZONA en .env antes de iniciar.
T
