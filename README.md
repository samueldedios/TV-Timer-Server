<div align="center">

<img src="tv/static/tv/icono.png" width="96" alt="">

# TV Timer Server

**Mira desde el celular cuánto se usa cada TV de tu familia, desde tu propio servidor.**

[![Pruebas](https://github.com/samueldedios/TV-Timer-Server/actions/workflows/pruebas.yml/badge.svg)](https://github.com/samueldedios/TV-Timer-Server/actions/workflows/pruebas.yml)
![Versión 1.2.1](https://img.shields.io/badge/versión-1.2.1-1F5FA8)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django 5.2 LTS](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django&logoColor=white)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
[![Licencia AGPL-3.0](https://img.shields.io/badge/licencia-AGPL--3.0-D9232E)](LICENSE)

[Instalar en 3 pasos](#instalar-en-3-pasos) · [Más opciones](docs/instalacion.md) · [Mantener](docs/mantenimiento.md) · [Seguridad](SECURITY.md) · [App para el TV](https://github.com/samueldedios/TV-Timer)

<img src="docs/inicio.png" width="900" alt="Página Mis TV: tres televisores con el tiempo usado, uno bloqueado y otro apagado">

</div>

- **Liviano:** 123 MB de memoria en total con 1 000 TV simulados enviando cada minuto.
- **Privado:** cada instalación es independiente. No guarda videos, títulos, capturas ni nombres de niños.
- **Dos modos:** `casa`, para una familia, o `servicio`, para muchas cuentas separadas.

## Instalar en 3 pasos

**Antes de empezar** necesitas:

- Una máquina con **Debian 12 o 13**, o **Ubuntu 22.04, 24.04 o 26.04 LTS**, con 1 GB de RAM y 10 GB de disco. ¿Usas Proxmox? [Créala con un comando](docs/instalacion.md#crear-la-máquina-virtual-en-proxmox).
- **[TV Timer 3.37](https://github.com/samueldedios/TV-Timer) o una versión más nueva** en el TV.

### 1. Descarga

```
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/samueldedios/TV-Timer-Server.git
cd TV-Timer-Server
```

### 2. Instala

```
sudo ./asistente.sh
```

Responde las preguntas; con Enter aceptas lo recomendado. Al terminar muestra la **dirección** del panel y tu **código de registro**.

<p align="center"><img src="docs/asistente.png" width="640" alt="Asistente en la consola: revisa el equipo y pregunta quién lo usará y cómo se entrará"></p>

### 3. Vincula tu TV

1. En el celular abre la dirección y crea tu cuenta con el código de registro. Sin dominio propio, el navegador avisará del certificado: [cómo quitar el aviso](docs/instalacion.md#certificado-en-casa).
2. En el TV abre TV Timer y entra a **Control web** y, en **Conexiones**, elige **Vincular con el panel**. Escribe la misma dirección que abriste en el celular.
3. En el celular pulsa **Agregar TV** y escribe el código que muestra el TV, o apunta la cámara al QR.
4. Compara el número y el correo en las dos pantallas y, si aparece, también el certificado. Si coinciden, ingresa tu PIN en el TV.

El TV envía el primer resumen en menos de un minuto. ¿Muestra un error? [Qué significa cada mensaje](docs/instalacion.md#si-el-tv-no-se-vincula).

<p align="center"><img src="docs/vincular.png" width="560" alt="Paso final para vincular: el panel muestra un número que debe coincidir con el del TV"> <img src="docs/celular.png" width="200" alt="Mis TV en un celular con modo oscuro"></p>

> [!TIP]
> Guarda el archivo `.env` en otro equipo: sin él no se pueden abrir las copias de seguridad.

## Después de instalar

Ejecuta otra vez `sudo ./asistente.sh`: abre un menú para ver el estado, actualizar, hacer y restaurar copias, configurar el correo y cambiar contraseñas.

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

## Guías

| Guía | Para |
|---|---|
| [Más opciones de instalación](docs/instalacion.md) | Proxmox, dominio, proxy, instalar sin preguntas, abrirlo a Internet |
| [Mantenimiento](docs/mantenimiento.md) | Comandos, copias y versiones con soporte |
| [Desarrollo](docs/desarrollo.md) | Pruebas, carpetas y TV simulado |
| [Seguridad](SECURITY.md) y [auditoría](docs/auditoria.md) | Cómo se protege y qué se revisó |
| [Cambios](CHANGELOG.md) | Novedades de cada versión |

Hecho con Django, PostgreSQL y Caddy. Licencia [AGPL-3.0](LICENSE): si ofreces una versión modificada como servicio, debes publicar tus cambios.
