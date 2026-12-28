<div align="center">

<img src="tv/static/tv/icono.png" width="96" alt="">

# TV Timer Server

**Mira desde el celular cuánto se usa cada TV de tu familia, desde tu propio servidor.**

[![Pruebas](https://github.com/samueldedios/TV-Timer-Server/actions/workflows/pruebas.yml/badge.svg)](https://github.com/samueldedios/TV-Timer-Server/actions/workflows/pruebas.yml)
![Versión 1.2.0](https://img.shields.io/badge/versión-1.2.0-1F5FA8)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django 5.2 LTS](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django&logoColor=white)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
[![Licencia AGPL-3.0](https://img.shields.io/badge/licencia-AGPL--3.0-D9232E)](LICENSE)

[Instalar](#instalar-en-una-máquina-virtual) · [Probar](#probar-sin-tocar-tu-tv) · [Mantener](#mantener) · [Seguridad](SECURITY.md) · [Auditoría](docs/auditoria.md) · [App para el TV](https://github.com/samueldedios/TV-Timer)

<img src="docs/inicio.png" width="900" alt="Página Mis TV: tres televisores con el tiempo usado, uno bloqueado y otro apagado">

</div>

- **Liviano:** 123 MB de memoria en total con 1 000 TV simulados enviando cada minuto.
- **Privado:** cada instalación es independiente. No guarda videos, títulos, capturas ni nombres de niños.
- **Dos modos:** `casa`, para una familia, o `servicio`, para muchas cuentas separadas.

> [!IMPORTANT]
> Necesita **[TV Timer 3.37](https://github.com/samueldedios/TV-Timer) o una versión más nueva** en el TV.

## Instalar en una máquina virtual

Necesitas **Debian 12 o 13**, o **Ubuntu 22.04, 24.04 o 26.04 LTS**, con 1 vCPU, 1 GB de RAM y 10 GB de disco. Para un servicio, 2 vCPU, 2 GB y 20 GB.

```
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/samueldedios/TV-Timer-Server.git
cd TV-Timer-Server
sudo ./asistente.sh
```

El asistente revisa el equipo, hace pocas preguntas en la consola y propone una respuesta para cada una. Instala Docker, crea las claves e inicia todo. Al final muestra la dirección y el **código de registro** para crear tu cuenta.

<p align="center"><img src="docs/asistente.png" width="720" alt="Asistente en la consola: elige quién lo usará y cómo se entrará"></p>

**¿Prefieres un solo comando, sin preguntas?**

```
sudo ./instalar.sh 192.168.88.20
```

**¿No tienes la máquina virtual?** En el servidor Proxmox:

```
./proxmox/crear-vm.sh 210 ~/.ssh/id_ed25519.pub
```

Usa Debian 13. Para Ubuntu 24.04 LTS, escribe `SO=ubuntu` antes del comando.

**¿Ya tienes Docker?**

```
./preparar.sh 192.168.88.20
docker compose up -d --build
```

## Elegir cómo se entra

| Situación | Comando | Límite |
|---|---|---|
| En casa, sin dominio | `./preparar.sh 192.168.88.20` | Hay que instalar el certificado en cada equipo. Sin huella ni rostro |
| Dominio propio, abierto a Internet | `./preparar.sh panel.midominio.com --https publico` | Necesita los puertos 80 y 443 |
| Ya tienes un proxy o un túnel | `./preparar.sh panel.midominio.com --https proxy --proxy 192.168.88.2` | El proxy debe poner HTTPS y enviar `X-Forwarded-For` y `X-Forwarded-Proto` |
| Solo probar en casa | `./preparar.sh 192.168.88.20 --https no` | Sin cifrar. Sin huella ni rostro |

Agrega `--modo servicio` para admitir muchas familias.

**Certificado en casa:** abre `http://IP/raiz.crt` en cada celular o PC e instálalo como autoridad de confianza. Hazlo solo dentro de tu red.

## Vincular tu TV

1. En el TV abre TV Timer, ingresa tu PIN y entra a **Control web > Vincular con el panel**.
2. Escribe la dirección que usas en el navegador, por ejemplo `192.168.88.20`. El TV muestra un código y un QR.
3. En tu celular entra al panel, pulsa **Agregar TV** y escribe el código, o apunta la cámara al QR.
4. Compara el número y el correo en las dos pantallas. En casa, también el certificado. Si coinciden, ingresa tu PIN en el TV.

## Probar sin tocar tu TV

```
docker compose exec -it panel python herramientas/tv_simulado.py
```

Muestra un código como lo haría el TV. Escríbelo en **Agregar TV** y comprueba que el número sea el mismo en los dos lados.

<p align="center"><img src="docs/vincular.png" width="560" alt="Paso final para vincular: el panel muestra un número que debe coincidir con el del TV"> <img src="docs/celular.png" width="200" alt="Mis TV en un celular con modo oscuro"></p>

## Mantener

Cuando ya está instalado, `sudo ./asistente.sh` abre un menú para ver el estado, copiar, restaurar, actualizar, configurar el correo y cambiar contraseñas. También puedes usar los comandos:

| Para | Comando |
|---|---|
| Ver si todo está bien | `docker compose ps` |
| Actualizar | `git pull && docker compose up -d --build` |
| Hacer una copia ahora | `docker compose exec copias copias hacer` |
| Restaurar | `docker compose stop panel`, luego `docker compose exec copias copias restaurar ARCHIVO` y `docker compose start panel` |
| Poner otra contraseña | `docker compose exec -it panel python manage.py changepassword correo@ejemplo.com` |
| Quitar un segundo factor perdido | `docker compose exec panel python manage.py sin_segundo_factor correo@ejemplo.com` |
| Dar acceso de operador | `docker compose exec panel python manage.py operador correo@ejemplo.com` |

Cada noche a las 3 se guarda una copia cifrada en `copias/` y se borra el uso de más de 180 días. **Guarda `.env` y las copias en otro equipo:** sin `CLAVE_COPIAS` no se pueden abrir.

## Si publicas el servicio en Internet

- Pon la máquina virtual en su propia VLAN, sin acceso a tu red de casa ni a la consola de Proxmox.
- Deja SSH y Proxmox solo por VPN.
- Configura el correo en `.env`: hace falta para verificar cuentas y recuperar contraseñas.
- Manejarás datos relacionados con menores. Revisa las obligaciones legales de tu país antes de abrir el registro.

## Versiones

Se usan ediciones con soporte prolongado y con el número exacto fijado. Dependabot propone cada parche y las pruebas lo revisan antes de aceptarlo.

| Componente | Versión | Parches de seguridad hasta |
|---|---|---|
| Django LTS | 5.2.20 | abril de 2028 |
| Python | 3.13.18, sobre Debian 13 | octubre de 2029 |
| PostgreSQL | 17.12, sobre Debian 13 | noviembre de 2029 |
| Caddy | 2.11.9, sobre Debian 13 | No tiene edición LTS: solo recibe parches la última. Actualiza cada mes |
| Docker Engine | La estable del repositorio oficial | No tiene edición LTS |

## Cómo funciona

```mermaid
flowchart LR
  TV["TV con TV Timer<br>reglas y PIN locales"] -- "envío firmado cada minuto" --> C
  F["Celular o PC"] -- HTTPS --> C
  subgraph S["Tu servidor"]
    C[Caddy] --> D[Django] --> P[(PostgreSQL)]
    P --> R[Copias cifradas]
  end
```

El TV inicia la conexión, así que no abre puertos en casa. Si el servidor se apaga, el TV sigue protegiendo con sus propias reglas.

## Desarrollo

`./pruebas/probar.sh` inicia una copia aparte en los puertos 18080 y 18443, hace 76 comprobaciones, incluidos ataques, prueba la copia de seguridad y borra todo. Necesita Python con `cryptography`.

| Carpeta | Contiene |
|---|---|
| `tv/` | Panel y API de los TV (`tv/api.py` describe la firma) |
| `panel/` | Configuración |
| `bd/`, `web/` | PostgreSQL, copias y Caddy |

Hecho con Django, PostgreSQL y Caddy. Licencia [AGPL-3.0](LICENSE): si ofreces una versión modificada como servicio, debes publicar tus cambios.
