# Cambios

## En desarrollo

Para actualizar: `git pull && docker compose up -d --build`. La base de datos se adapta sola al iniciar.

- **Historial por hijo.** Todos los ratos y los bloqueos en una lista, cada uno con la etiqueta de quien inició, y filtros por hijo, por padre y por TV. Se ve aunque el TV esté apagado. Necesita la versión de TV Timer posterior a la 3.49; con las anteriores todo sigue igual.
- **Resumen para imprimir o guardar en PDF,** de 7, 31 o 90 días, de todos o de uno solo. Compara cuánto vio cada hijo.
- El TV envía el nombre de cada hijo y la app que se vio, sin títulos, canales ni imágenes. Los datos llevan la misma seguridad por filas, se borran con el mismo plazo y salen en «Descargar mis datos».
- **Corregido:** entre las 00:00 y las 4:00, el uso de hoy salía en cero, porque el día del TV aún era el anterior.

## 1.2.1 (2026-12-29)

Revisada con el código de TV Timer 3.47.10. Para actualizar: `git pull && docker compose up -d --build`.

- **Corregido:** si la IP del servidor cambiaba, o se escribía otra dirección, el TV decía «no pudo crear su clave» y el navegador mostraba una página vacía. Ahora el TV dice que ahí no responde el servidor, y el navegador, cuál es la dirección correcta.
- **Corregido:** al reiniciar la base de datos, los primeros envíos del TV y las primeras páginas fallaban con un error 500. Cada hilo guarda ahora su conexión y la comprueba; ya no hace falta `psycopg-pool`.
- **Corregido:** al apuntar la cámara al QR sin haber entrado al panel, el código se perdía en el ingreso. Ahora se llena solo después de entrar.
- El límite para pedir códigos pasa de 10 por hora a 10 cada 10 minutos, lo que ya decía el mensaje del TV.
- Guía nueva: [Si el TV no se vincula](docs/instalacion.md#si-el-tv-no-se-vincula). Los pasos nombran las pantallas de la app actual.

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
