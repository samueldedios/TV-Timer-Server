# Más opciones de instalación

[Volver al inicio](../README.md)

Para lo normal bastan los [3 pasos](../README.md#instalar-en-3-pasos). Aquí está lo demás.

## Crear la máquina virtual en Proxmox

En la consola del servidor Proxmox, con un número de VM libre y tu clave pública de SSH:

```
apt-get install -y git
git clone https://github.com/samueldedios/TV-Timer-Server.git
cd TV-Timer-Server
./proxmox/crear-vm.sh 210 ~/.ssh/id_ed25519.pub
```

Usa Debian 13. Para Ubuntu 24.04 LTS, escribe `SO=ubuntu` antes del comando. Luego entra a la máquina por SSH con el usuario `panel` y sigue los 3 pasos.

Para un servicio con muchas familias se recomiendan 2 vCPU, 2 GB de RAM y 20 GB de disco.

## Instalar sin preguntas

```
sudo ./instalar.sh 192.168.88.20
```

Cambia la IP por la de tu máquina. Instala Docker, crea las claves e inicia todo. Acepta las opciones de la tabla de abajo.

## Si ya tienes Docker

```
./preparar.sh 192.168.88.20
docker compose up -d --build
```

## Elegir cómo se entra

El asistente lo pregunta. Con los comandos, se elige así:

| Situación | Comando | Límite |
|---|---|---|
| En casa, sin dominio | `./preparar.sh 192.168.88.20` | Hay que instalar el certificado en cada equipo. Sin huella ni rostro |
| Dominio propio, abierto a Internet | `./preparar.sh panel.midominio.com --https publico` | Necesita los puertos 80 y 443 |
| Ya tienes un proxy o un túnel | `./preparar.sh panel.midominio.com --https proxy --proxy 192.168.88.2` | El proxy debe poner HTTPS y enviar `X-Forwarded-For` y `X-Forwarded-Proto` |
| Solo probar en casa | `./preparar.sh 192.168.88.20 --https no` | Sin cifrar. Sin huella ni rostro |

Agrega `--modo servicio` para admitir muchas familias.

## Certificado en casa

Abre `http://IP/raiz.crt` en cada celular o PC e instálalo como autoridad de confianza. Hazlo solo dentro de tu red. Si cambiaste el puerto HTTP, agrégalo: `http://IP:8080/raiz.crt`.

## Si publicas el servicio en Internet

- Pon la máquina virtual en su propia VLAN, sin acceso a tu red de casa ni a la consola de Proxmox.
- Deja SSH y Proxmox solo por VPN.
- Configura el correo en `.env`: hace falta para verificar cuentas y recuperar contraseñas.
- Manejarás datos relacionados con menores. Revisa las obligaciones legales de tu país antes de abrir el registro.
