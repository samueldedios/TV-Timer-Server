# Cambios

## 1.2.0 (2026-12-28)

- Vinculación con el TV real: funciona con TV Timer 3.37 (**Control web > Vincular con el panel**).
- Con certificado propio, el TV recibe la raíz por la misma dirección y la página muestra su huella para compararla.
- **Corregido:** al clonar con un usuario normal e instalar con `sudo`, las copias no se podían guardar. Si instalaste la 1.0.0 o la 1.1.0, ejecuta `git pull && sudo ./instalar.sh` y revisa que aparezcan archivos en `copias/`.

## 1.1.0 (2026-12-28)

- Asistente en consola (`sudo ./asistente.sh`): revisa el equipo, pregunta, instala y muestra cómo entrar.
- Con el servidor instalado, el mismo asistente es un menú de administración.
- `instalar.sh` actualiza la lista de paquetes antes de instalar, también si Docker ya estaba.

## 1.0.0 (2026-12-28)

Primera versión: cuentas, segundo factor, familias y roles, vinculación de TV con código, uso por día y por app, panel del operador, copias cifradas e instalación con Docker en Debian y Ubuntu LTS. Incluye los arreglos de la [auditoría](docs/auditoria.md).

La app TV Timer 3.36 todavía no trae la pantalla «Vincular con el panel». Mientras tanto, el panel se prueba con el TV simulado.
