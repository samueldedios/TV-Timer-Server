#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copias cifradas y limpieza. Uso: copias vigilar | hacer | limpiar | restaurar ARCHIVO
set -eu
DIR=/copias
export GNUPGHOME=/tmp/gpg
(umask 077 && mkdir -p "$GNUPGHOME")
# GnuPG cifra y además detecta si alguien cambió la copia. La clave entra por stdin, no como
# argumento, para que no se vea en la lista de procesos.
gpg_() { printf '%s' "$CLAVE_COPIAS" | gpg --batch --yes --quiet --no-tty --pinentry-mode loopback --passphrase-fd 0 "$@"; }

hacer() {
    f="$DIR/panel-$(date +%Y%m%d-%H%M%S).dump.gpg"
    trap 'rm -f /tmp/copia /tmp/leida "$f.parte"' EXIT
    # Primero a un archivo: con una tubería, un fallo de pg_dump pasaría por copia buena.
    pg_dump -Fc -f /tmp/copia
    gpg_ --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 -o "$f.parte" /tmp/copia
    # Comprobar que se puede abrir antes de darla por buena.
    gpg_ -o /tmp/leida --decrypt "$f.parte"
    cmp -s /tmp/copia /tmp/leida
    pg_restore --list /tmp/leida >/dev/null
    mv "$f.parte" "$f"
    find "$DIR" -name 'panel-*.dump.gpg' -mtime "+$DIAS_COPIAS" -delete
    rm -f /tmp/copia /tmp/leida
    echo "Copia lista y comprobada: ${f##*/}"
}

limpiar() {
    psql -v ON_ERROR_STOP=1 -v dias="$DIAS_USO" -q <<'SQL'
DELETE FROM tv_uso WHERE dia < current_date - :dias::int;
DELETE FROM tv_dia WHERE dia < current_date - :dias::int;
DELETE FROM tv_tramo WHERE dia < current_date - :dias::int;
DELETE FROM tv_evento WHERE momento < now() - make_interval(days => :dias::int);
DELETE FROM tv_vinculo WHERE vence < now() - interval '1 day';
DELETE FROM tv_invitacion WHERE vence < now();
DELETE FROM django_session WHERE expire_date < now();
-- Dos años, como pide el artículo 46 del DS 016-2024-JUS.
DELETE FROM tv_auditoria WHERE momento < now() - interval '2 years 1 month';
SQL
    echo "Datos vencidos borrados"
}

restaurar() {
    f="$DIR/${1##*/}"
    [ -f "$f" ] || { echo "No existe $f" >&2; exit 1; }
    trap 'rm -f /tmp/leida' EXIT
    gpg_ -o /tmp/leida --decrypt "$f"
    pg_restore --list /tmp/leida >/dev/null
    pg_restore --clean --if-exists --single-transaction --exit-on-error -d panel /tmp/leida
    echo "Restaurada: ${f##*/}"
}

case "${1:-vigilar}" in
hacer) hacer ;;
limpiar) limpiar ;;
restaurar) restaurar "${2:?Indica el archivo}" ;;
vigilar)
    hoy=
    while :; do
        # A las 3 de la mañana, una vez al día. Si algo falla, avisa y prueba otra vez en 10 minutos.
        if [ "$(date +%H)" = 03 ] && [ "$hoy" != "$(date +%F)" ]; then
            if sh "$0" limpiar && sh "$0" hacer; then hoy=$(date +%F); else echo "ERROR: falló la copia" >&2; fi
        fi
        sleep 600 &
        wait $!
    done
    ;;
*) echo "Uso: copias vigilar | hacer | limpiar | restaurar ARCHIVO" >&2; exit 2 ;;
esac
