#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Se ejecuta en el servidor Proxmox. Crea una VM con Debian 13 o Ubuntu 24.04 LTS para el servidor.
# Uso: ./crear-vm.sh ID CLAVE_SSH.pub [IP/MASCARA PUERTA_DE_ENLACE] [VLAN]
# Variables: ALMACEN=local-lvm PUENTE=vmbr0 RAM=2048 NUCLEOS=2 DISCO=20G SO=debian|ubuntu
set -euo pipefail
(($# >= 2)) || { sed -n '4,6s/^# //p' "$0" >&2; exit 2; }
id=$1 llave=$2 ip=${3:-dhcp} puerta=${4:-} vlan=${5:-}
[[ $id =~ ^[1-9][0-9]{2,8}$ ]] || { echo "El ID debe ser un número desde 100." >&2; exit 1; }
grep -Eq '^(ssh|ecdsa|sk)-[a-z0-9@.-]+ [A-Za-z0-9+/=]+' "$llave" 2>/dev/null || { echo "$llave no es una clave pública SSH." >&2; exit 1; }
command -v qm >/dev/null || { echo "No encuentro «qm». Ejecuta esto en el servidor Proxmox." >&2; exit 1; }
! qm status "$id" >/dev/null 2>&1 || { echo "Ya existe la VM $id." >&2; exit 1; }
[[ $ip == dhcp || $puerta ]] || { echo "Con IP fija indica también la puerta de enlace." >&2; exit 2; }

case ${SO:-debian} in
debian) base=https://cloud.debian.org/images/cloud/trixie/latest img=debian-13-genericcloud-amd64.qcow2 suma=512 ;;
ubuntu) base=https://cloud-images.ubuntu.com/releases/noble/release img=ubuntu-24.04-server-cloudimg-amd64.img suma=256 ;;
*) echo "SO debe ser debian o ubuntu." >&2; exit 2 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
echo "Descargando $img..."
curl -fsSL "$base/SHA${suma}SUMS" -o "$tmp/sumas"
curl -fL --progress-bar "$base/$img" -o "$tmp/$img"
(cd "$tmp" && grep -E "[ *]$img\$" sumas | "sha${suma}sum" -c -)

red="virtio,bridge=${PUENTE:-vmbr0},firewall=1${vlan:+,tag=$vlan}"
qm create "$id" --name tv-timer-server --ostype l26 --cpu x86-64-v2-AES --cores "${NUCLEOS:-2}" \
    --memory "${RAM:-2048}" --net0 "$red" --scsihw virtio-scsi-single --agent enabled=1 \
    --serial0 socket --vga serial0 --onboot 1 --tags tv-timer
qm set "$id" --scsi0 "${ALMACEN:-local-lvm}:0,import-from=$tmp/$img,discard=on,ssd=1,iothread=1"
qm disk resize "$id" scsi0 "${DISCO:-20G}"
qm set "$id" --ide2 "${ALMACEN:-local-lvm}:cloudinit" --boot order=scsi0 --ciuser panel \
    --sshkeys "$llave" --ipconfig0 "ip=$ip${puerta:+,gw=$puerta}"
qm start "$id"
cat <<T

VM $id creada. En un minuto entra con SSH, usuario «panel». Luego instala:

  sudo apt-get update && sudo apt-get install -y git
  git clone https://github.com/samueldedios/TV-Timer-Server.git
  cd TV-Timer-Server && sudo ./instalar.sh IP_DE_LA_VM
T
