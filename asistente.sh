#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Asistente en consola. Sin instalar: pregunta lo necesario e instala. Ya instalado: menú para
# revisar, actualizar, copiar y cambiar ajustes.
# Uso: sudo ./asistente.sh
set -euo pipefail
cd "$(dirname "$0")"

if [[ -t 1 && -z ${NO_COLOR:-} && ${TERM:-dumb} != dumb ]]; then
    N=$'\e[1m' T=$'\e[2m' A=$'\e[34;1m' V=$'\e[32m' M=$'\e[33m' R=$'\e[31m' F=$'\e[0m'
else
    N="" T="" A="" V="" M="" R="" F=""
fi
bien() { printf '  %s✓%s %s\n' "$V" "$F" "$1"; }
ojo() { printf '  %s!%s %s\n' "$M" "$F" "$1"; }
mal() { printf '  %s✗ %s%s\n' "$R" "$1" "$F"; }
nota() { printf '  %s%s%s\n' "$T" "$1" "$F"; }
titulo() { printf '\n%s%s%s\n\n' "$A" "$1" "$F"; }

[[ $EUID == 0 ]] || { mal "Ejecuta: sudo ./asistente.sh"; exit 1; }
[[ -t 0 ]] || { mal "El asistente necesita una terminal. Para instalar sin preguntas usa ./instalar.sh DIRECCION"; exit 1; }

instalando="" hijo=""
salir() {
    printf '\n'
    [[ -z $hijo ]] || kill "$hijo" 2>/dev/null || true
    if [[ $instalando ]]; then
        ojo "Instalación interrumpida. Ejecuta de nuevo el asistente para continuar."
    else
        nota "Saliste del asistente."
    fi
    exit 130
}
trap salir INT

# --- Preguntas ----------------------------------------------------------------------------------
# Todas dejan la respuesta en RESP. Enter acepta lo que está entre corchetes.

leer() { read -r "$@" || salir; }

preguntar() { # texto, valor por defecto, función que valida e imprime el motivo si no sirve
    local motivo
    while :; do
        printf '  %s%s: ' "$1" "${2:+ [$N$2$F]}"
        leer RESP
        RESP=${RESP:-$2}
        [[ ${3:-} ]] || return 0
        if motivo=$("$3" "$RESP"); then return 0; fi
        mal "$motivo"
    done
}

elegir() { # número por defecto, opciones... ; deja en RESP el número
    local def=$1 i=0 o
    shift
    for o; do
        i=$((i + 1))
        printf '  %s%d%s  %s\n' "$N" "$i" "$F" "$o"
    done
    printf '\n'
    while :; do
        printf '  Elige una opción [%s%s%s]: ' "$N" "$def" "$F"
        leer RESP
        RESP=${RESP:-$def}
        [[ $RESP =~ ^[0-9]{1,2}$ ]] && ((10#$RESP >= 1 && 10#$RESP <= $#)) && { RESP=$((10#$RESP)); return; }
        mal "Escribe un número del 1 al $#."
    done
}

confirmar() { # texto, s o n por defecto
    while :; do
        printf '  %s [%s]: ' "$1" "$([[ $2 == s ]] && echo S/n || echo s/N)"
        leer RESP
        case ${RESP:-$2} in
        [sS] | [sS][iíIÍ]) return 0 ;;
        [nN] | [nN][oO]) return 1 ;;
        *) mal "Responde s o n." ;;
        esac
    done
}

# --- Validaciones -------------------------------------------------------------------------------

es_ip() {
    local p
    [[ $1 =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || return 1
    for p in ${1//./ }; do ((10#$p <= 255)) || return 1; done
}
v_ip() { es_ip "$1" || { echo "Una IP se escribe como 192.168.88.20"; return 1; }; }
v_dominio() {
    # shellcheck disable=SC2015
    ! es_ip "$1" && [[ $1 =~ ^([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}$ ]] ||
        { echo "Escribe solo el dominio, como panel.midominio.com, sin https://"; return 1; }
}
v_direccion() {
    if [[ $1 =~ ^[0-9.]+$ ]]; then v_ip "$1"
    elif [[ ! $1 =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]]; then echo "Escribe una IP o un nombre, sin http:// ni puerto."; return 1; fi
}
v_zona() { [[ $1 =~ ^[A-Za-z_]+/[A-Za-z_/+-]+$ && -f /usr/share/zoneinfo/$1 ]] || { echo "Esa zona no existe. Ejemplos: America/Lima, America/Bogota, Europe/Madrid"; return 1; }; }
v_correo() { [[ $1 =~ ^[^[:space:]@\'\"\$]+@[^[:space:]@\'\"\$]+\.[A-Za-z]{2,}$ ]] || { echo "Revisa el correo."; return 1; }; }
v_servidor() { [[ $1 =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])$ ]] || { echo "Escribe solo el servidor, como smtp.ejemplo.com"; return 1; }; }
v_texto() { [[ $1 && $1 != *[\'\\]* ]] || { echo "No puede quedar vacío ni llevar comilla simple o barra invertida."; return 1; }; }
v_puerto() {
    local quien
    if [[ ! $1 =~ ^[1-9][0-9]{0,4}$ ]] || (($1 > 65535)); then echo "Un puerto va del 1 al 65535."; return 1; fi
    quien=$(quien_usa "$1")
    if [[ $quien ]]; then echo "El puerto $1 lo usa $quien."; return 1; fi
}

# --- Archivo .env -------------------------------------------------------------------------------

dato() { sed -n "s/^$1=//p" .env; }
poner() { # clave, valor. El valor pasa por el entorno: así no importa qué caracteres tenga.
    local tmp
    tmp=$(mktemp .env.XXXXXX)
    CLAVE=$1 VALOR=$2 awk 'index($0, ENVIRON["CLAVE"] "=") == 1 { print ENVIRON["CLAVE"] "=" ENVIRON["VALOR"]; next } { print }' .env >"$tmp"
    chmod --reference=.env "$tmp"
    chown --reference=.env "$tmp"
    mv "$tmp" .env
}

quien_usa() { # nombre del programa que ocupa un puerto, o nada
    command -v ss >/dev/null || return 0
    ss -Hltnp "sport = :$1" 2>/dev/null | sed -n '1{s/.*users:(("\([^"]*\)".*/\1/;s/^LISTEN.*/otro programa/;p}'
}

pedir_correo() { # llena c_* ; devuelve 1 si no se quiere correo
    nota "Lo da tu proveedor de correo. En Gmail se usa una contraseña de aplicación."
    preguntar "Servidor SMTP" "${c_servidor:-}" v_servidor && c_servidor=$RESP
    nota "587 es lo normal; 465 si tu proveedor lo pide."
    while :; do
        preguntar "Puerto" "${c_puerto:-587}"
        [[ $RESP =~ ^[1-9][0-9]{0,4}$ ]] && break
        mal "Escribe solo el número."
    done
    c_puerto=$RESP
    preguntar "Usuario" "${c_usuario:-}" v_texto && c_usuario=$RESP
    local m c=""
    while :; do
        printf '  Contraseña (no se ve al escribir): '
        leer -s c
        printf '\n'
        if m=$(v_texto "$c"); then break; fi
        mal "$m"
    done
    c_clave=$c
    preguntar "Correo que verán como remitente" "$([[ $c_usuario == *@* ]] && echo "$c_usuario")" v_correo && c_remitente=$RESP
}
guardar_correo() {
    poner CORREO_SERVIDOR "$c_servidor"
    poner CORREO_PUERTO "$c_puerto"
    # Entre comillas simples Docker Compose no interpreta «$» ni «#»
    poner CORREO_USUARIO "'$c_usuario'"
    poner CORREO_CLAVE "'$c_clave'"
    poner CORREO_REMITENTE "$c_remitente"
}
probar_correo() {
    local log
    log=$(mktemp)
    preguntar "¿A qué correo envío la prueba?" "" v_correo
    if docker compose exec -T panel python manage.py sendtestemail "$RESP" >"$log" 2>&1; then
        bien "Enviado. Revisa la bandeja de $RESP, también en spam."
    else
        mal "No se pudo enviar: $(tail -n 1 "$log")"
        nota "Corrige los datos en «Configurar el correo»."
    fi
    rm -f "$log"
}

url() {
    case $(dato HTTPS) in
    no) RESP="http://$(dato DIRECCION):$(dato PUERTO_HTTP)" && RESP=${RESP%:80} ;;
    proxy) RESP="https://$(dato DIRECCION)" ;;
    *) RESP="https://$(dato DIRECCION):$(dato PUERTO_HTTPS)" && RESP=${RESP%:443} ;;
    esac
    printf '%s' "$RESP"
}

con_espera() { # texto que se muestra, comando... ; guarda la salida y la enseña solo si falla
    local texto=$1 log pid i=0 g='|/-' fase="Un momento" nueva
    shift
    log=$(mktemp)
    "$@" >"$log" 2>&1 </dev/null &
    pid=$!
    hijo=$pid
    while kill -0 "$pid" 2>/dev/null; do
        nueva=$(sed -n 's/^==> //p' "$log" | tail -n 1)
        if [[ $nueva && $nueva != "$fase" ]]; then
            printf '\r\e[K'
            [[ $fase == "Un momento" ]] || bien "$fase"
            fase=$nueva
        fi
        printf '\r\e[K  %s %s' "${g:i++%3:1}" "$fase"
        sleep 0.3
    done
    printf '\r\e[K'
    hijo=""
    if wait "$pid"; then
        bien "$texto"
        rm -f "$log"
        return 0
    fi
    mal "$texto: no se pudo terminar. Últimas líneas:"
    tail -n 15 "$log" | sed 's/^/    /'
    mv "$log" instalacion.log
    chmod 600 instalacion.log
    nota "El detalle quedó en instalacion.log"
    return 1
}

# --- Instalación --------------------------------------------------------------------------------

revisar_equipo() {
    titulo "1 de 5  Revisar el equipo"
    local mb gb falla=""
    # shellcheck disable=SC1091
    . /etc/os-release
    case "$ID-$VERSION_ID" in
    debian-12 | debian-13 | ubuntu-22.04 | ubuntu-24.04 | ubuntu-26.04) bien "Sistema: $PRETTY_NAME" ;;
    *) mal "Sistema: $PRETTY_NAME. Se necesita Debian 12 o 13, o Ubuntu 22.04, 24.04 o 26.04 LTS."; falla=1 ;;
    esac
    case $(uname -m) in
    x86_64 | aarch64) bien "Procesador: $(uname -m), $(nproc) núcleos" ;;
    *) mal "Procesador: $(uname -m). Se necesita uno de 64 bits."; falla=1 ;;
    esac
    mb=$(awk '/MemTotal/ { print int($2 / 1024) }' /proc/meminfo)
    if ((mb >= 900)); then bien "Memoria: $mb MB"; else ojo "Memoria: $mb MB. Se recomienda 1 GB."; fi
    gb=$(df -Pk . | awk 'NR == 2 { print int($4 / 1048576) }')
    if ((gb >= 8)); then bien "Disco libre: $gb GB"
    elif ((gb >= 4)); then ojo "Disco libre: $gb GB. Se recomiendan 8 GB."
    else mal "Disco libre: $gb GB. Se necesitan al menos 4 GB."; falla=1; fi
    if docker compose version >/dev/null 2>&1; then bien "Docker ya está instalado"; else nota "Docker no está: lo instalaré desde su repositorio oficial."; fi
    [[ -z $falla ]] || { printf '\n'; mal "Corrige lo marcado y vuelve a empezar."; exit 1; }
}

elegir_uso() {
    titulo "2 de 5  ¿Quién lo usará?"
    elegir 1 "Mi familia ${T}(una sola cuenta; puedes invitar a otras personas)$F" \
        "Varias familias ${T}(cada una con su cuenta separada, como un servicio)$F"
    [[ $RESP == 1 ]] && modo=casa || modo=servicio
}

elegir_entrada() {
    local mia ip
    titulo "3 de 5  ¿Cómo se entrará?"
    mia=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' || true)
    [[ $mia ]] || mia=$(hostname -I 2>/dev/null | awk '{ print $1 }')
    local ops=("Dentro de mi red, sin dominio ${T}(certificado propio)$F"
        "Con mi dominio, desde Internet ${T}(certificado de Let's Encrypt)$F"
        "Ya tengo un proxy o un túnel que pone HTTPS")
    [[ $modo == servicio ]] || ops+=("Dentro de mi red y sin cifrar ${T}(solo para probar)$F")
    elegir "$([[ $modo == casa ]] && echo 1 || echo 2)" "${ops[@]}"
    proxy=""
    case $RESP in
    1)
        https=propio
        nota "Esta máquina debe tener una IP fija; resérvala en tu router."
        preguntar "IP o nombre de esta máquina" "$mia" v_direccion
        nota "Con una IP no se puede entrar con huella o rostro; con un nombre, sí."
        ;;
    2)
        https=publico
        nota "El dominio debe apuntar a tu IP pública, y el router enviar aquí los puertos 80 y 443."
        preguntar "Dominio" "${direccion:-}" v_dominio
        ip=$(getent ahostsv4 "$RESP" | awk 'NR == 1 { print $1 }' || true)
        if [[ $ip ]]; then bien "$RESP apunta a $ip"
        else ojo "$RESP todavía no apunta a ninguna IP. Sin eso no habrá certificado."; fi
        ;;
    3)
        https=proxy
        preguntar "IP del proxy" "${proxy:-}" v_ip && proxy=$RESP
        nota "El proxy debe enviar X-Forwarded-For y X-Forwarded-Proto."
        preguntar "Dominio que escribirán las personas" "${direccion:-}" v_dominio
        ;;
    4)
        https=no
        ojo "La contraseña y los datos viajarán sin cifrar por tu red."
        preguntar "IP o nombre de esta máquina" "$mia" v_direccion
        ;;
    esac
    direccion=${RESP,,}
    p_http=80 p_https=443
    local u80 u443
    u80=$(quien_usa 80) u443=$(quien_usa 443)
    if [[ $https == publico && ($u80 || $u443) ]]; then
        ojo "Los puertos 80 y 443 deben estar libres. Ahora los usa: ${u80:-$u443}."
        nota "Detén ese programa, o vuelve y elige «Ya tengo un proxy»."
        confirmar "¿Volver a elegir?" s && { elegir_entrada; return; }
        exit 1
    fi
    if [[ $u80 ]]; then
        ojo "El puerto 80 lo usa $u80."
        preguntar "Otro puerto para HTTP" 8080 v_puerto && p_http=$RESP
    fi
    if [[ $u443 ]]; then
        ojo "El puerto 443 lo usa $u443."
        preguntar "Otro puerto para HTTPS" 8443 v_puerto && p_https=$RESP
    fi
}

elegir_ajustes() {
    local z
    titulo "4 de 5  Hora y correo"
    z=$(cat /etc/timezone 2>/dev/null || true)
    [[ $z == */* && $z != Etc/* ]] || z=America/Lima
    nota "Decide a qué hora cambia el día en los reportes."
    preguntar "Zona horaria" "${zona:-$z}" v_zona && zona=$RESP
    printf '\n'
    correo="" registro=codigo
    nota "El correo sirve para avisos y para recuperar la contraseña. Se puede configurar después."
    if confirmar "¿Configurar el correo ahora?" "$([[ $modo == servicio ]] && echo s || echo n)"; then
        pedir_correo
        correo=si
        if [[ $modo == servicio ]]; then
            printf '\n'
            if confirmar "¿Permitir que cualquiera cree su cuenta sin código de registro?" n; then registro=abierto; fi
        fi
    fi
}

resumen() {
    local h
    case $https in
    propio) h="certificado propio" ;;
    publico) h="certificado de Let's Encrypt" ;;
    proxy) h="lo pone el proxy $proxy" ;;
    no) h="${M}sin cifrar$F" ;;
    esac
    titulo "5 de 5  Revisar y confirmar"
    fila() { printf '  %s%*s%s\n' "$1" $((15 - ${#1})) "" "$2"; } # printf %-15s cuenta mal las tildes
    fila "Uso" "$([[ $modo == casa ]] && echo "una familia" || echo "varias familias")"
    fila "Dirección" "$direccion"
    fila "HTTPS" "$h"
    fila "Puertos" "$p_http y $p_https"
    fila "Zona horaria" "$zona"
    fila "Correo" "$([[ $correo ]] && echo "$c_servidor" || echo "sin configurar")"
    fila "Registro" "$([[ $registro == codigo ]] && echo "con código" || echo "abierto")"
    printf '\n'
}

instalar() {
    printf '\n%sTV Timer Server%s  asistente de instalación\n' "$N" "$F"
    nota "Enter acepta lo que está entre corchetes. Ctrl+C sale sin cambiar nada."
    revisar_equipo
    while :; do
        elegir_uso
        elegir_entrada
        elegir_ajustes
        resumen
        elegir 1 "Instalar" "Cambiar las respuestas" "Salir"
        case $RESP in 1) break ;; 3) salir ;; esac
    done

    instalando=si
    local ops=("$direccion" --https "$https" --modo "$modo" --zona "$zona")
    [[ $https == proxy ]] && ops+=(--proxy "$proxy")
    ./preparar.sh "${ops[@]}" >/dev/null
    poner PUERTO_HTTP "$p_http"
    poner PUERTO_HTTPS "$p_https"
    poner REGISTRO "$registro"
    [[ -z $correo ]] || guardar_correo
    titulo "Instalando"
    nota "Tarda unos minutos. No cierres esta ventana."
    terminar_instalacion
}

terminar_instalacion() {
    con_espera "Servidor instalado y en marcha" ./instalar.sh || exit 1
    instalando=""
    titulo "Listo"
    printf '  Abre en el navegador   %s%s%s\n' "$N" "$(url)" "$F"
    [[ $(dato REGISTRO) == abierto ]] || printf '  Código de registro     %s%s%s\n' "$N" "$(dato CODIGO_REGISTRO)" "$F"
    printf '\n'
    if [[ $(dato HTTPS) == propio ]]; then
        local p
        p=$(dato PUERTO_HTTP)
        nota "El navegador avisará del certificado. Para evitarlo, instala en cada equipo"
        nota "http://$(dato DIRECCION)$([[ $p == 80 ]] || echo ":$p")/raiz.crt"
    fi
    ojo "Guarda el archivo $PWD/.env en otro equipo: sin él no se abren las copias."
    if [[ $(dato CORREO_SERVIDOR) ]]; then
        printf '\n'
        confirmar "¿Enviar un correo de prueba?" s && probar_correo
    fi
    printf '\n'
    nota "Para administrarlo después: sudo ./asistente.sh"
}

# --- Administración -----------------------------------------------------------------------------

aplicar() { con_espera "Cambios aplicados" docker compose up -d --wait bd panel web copias || true; }

restaurar() {
    local lista
    mapfile -t lista < <(find copias -maxdepth 1 -name 'panel-*.dump.gpg' -printf '%f\n' | sort -r | head -n 9)
    ((${#lista[@]})) || { ojo "No hay copias en la carpeta copias."; return; }
    titulo "Restaurar una copia"
    elegir 1 "${lista[@]}" "Cancelar"
    ((RESP <= ${#lista[@]})) || return 0
    local f=${lista[RESP - 1]}
    ojo "Se reemplazan todas las cuentas y el historial por los de $f."
    preguntar "Escribe RESTAURAR para seguir" ""
    [[ $RESP == RESTAURAR ]] || { nota "No se cambió nada."; return; }
    con_espera "Copia de lo que hay ahora" docker compose exec -T copias copias hacer || return 0
    docker compose stop -t 10 panel >/dev/null 2>&1
    con_espera "Copia restaurada" docker compose exec -T copias copias restaurar "$f" || true
    aplicar
}

actualizar() {
    chown "$(dato PROPIETARIO)" copias
    con_espera "Copia de seguridad" docker compose exec -T copias copias hacer || return 0
    if [[ -d .git ]]; then
        # Con sudo, git rechaza una carpeta de otro usuario: se ejecuta como su dueño.
        con_espera "Última versión descargada" runuser -u "$(stat -c %U .)" -- git pull --ff-only || return 0
    else
        ojo "Esta carpeta no viene de git: solo se reconstruye."
    fi
    con_espera "Servidor actualizado" docker compose up -d --build --wait bd panel web copias || true
}

personas() {
    titulo "Personas"
    elegir 4 "Poner otra contraseña" "Quitar un segundo factor perdido" "Dar acceso de operador" "Volver"
    local o=$RESP
    [[ $o != 4 ]] || return 0
    preguntar "Correo de la cuenta" "" v_correo
    case $o in
    1) docker compose exec panel python manage.py changepassword "$RESP" || true ;;
    2) docker compose exec -T panel python manage.py sin_segundo_factor "$RESP" || true ;;
    3) docker compose exec -T panel python manage.py operador "$RESP" || true ;;
    esac
}

menu() {
    while :; do
        titulo "TV Timer Server  $(url)"
        docker compose ps -a --format '{{.Service}} {{.State}} {{.Health}}' | while read -r s e h; do
            [[ $s == migrar ]] && continue
            if [[ $e == running && $h != unhealthy ]]; then bien "$s"; else mal "$s: $e $h"; fi
        done
        printf '\n'
        elegir 9 "Ver la dirección y el código de registro" "Hacer una copia ahora" "Restaurar una copia" \
            "Actualizar" "Personas y contraseñas" "Configurar el correo" "Ver los últimos errores" \
            "Reiniciar" "Salir"
        case $RESP in
        1)
            printf '\n'
            bien "$(url)"
            bien "Código de registro: $(dato CODIGO_REGISTRO)"
            ;;
        2) con_espera "Copia guardada en $PWD/copias" docker compose exec -T copias copias hacer || true ;;
        3) restaurar ;;
        4) actualizar ;;
        5) personas ;;
        6)
            titulo "Correo"
            c_servidor=$(dato CORREO_SERVIDOR) c_puerto=$(dato CORREO_PUERTO) c_usuario=$(dato CORREO_USUARIO)
            c_usuario=${c_usuario//\'/}
            pedir_correo
            guardar_correo
            aplicar
            confirmar "¿Enviar un correo de prueba?" s && probar_correo
            ;;
        7)
            printf '\n'
            docker compose logs --since 24h --no-color 2>&1 | grep -iE 'error|fatal|critical|traceback' | tail -n 20 || nota "Sin errores en las últimas 24 horas."
            ;;
        8) con_espera "Servidor reiniciado" docker compose restart bd panel web copias || true ;;
        9) exit 0 ;;
        esac
    done
}

if [[ ! -e .env ]]; then
    instalar
elif ! docker compose version >/dev/null 2>&1 || [[ ! $(docker compose ps -aq web 2>/dev/null) ]]; then
    ojo "Hay una instalación sin terminar en esta carpeta."
    confirmar "¿Continuarla?" s || exit 0
    instalando=si
    terminar_instalacion
else
    menu
fi
