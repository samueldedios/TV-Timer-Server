# Mantenimiento

[Volver al inicio](../README.md)

Lo más fácil es `sudo ./asistente.sh`, que abre un menú.

## Comandos

Ejecútalos en la carpeta del servidor. Si tu usuario no administra Docker, pon `sudo` delante de `docker`.

| Para | Comando |
|---|---|
| Ver si todo está bien | `docker compose ps` |
| Actualizar | `git pull && docker compose up -d --build` |
| Hacer una copia ahora | `docker compose exec copias copias hacer` |
| Restaurar | `docker compose stop panel`, luego `docker compose exec copias copias restaurar ARCHIVO` y `docker compose start panel` |
| Poner otra contraseña | `docker compose exec -it panel python manage.py changepassword correo@ejemplo.com` |
| Quitar un segundo factor perdido | `docker compose exec panel python manage.py sin_segundo_factor correo@ejemplo.com` |
| Dar acceso de operador | `docker compose exec panel python manage.py operador correo@ejemplo.com` |

## Copias de seguridad

Cada noche a las 3 se guarda una copia cifrada en `copias/` y se borra el uso de más de 180 días. **Guarda `.env` y las copias en otro equipo:** sin `CLAVE_COPIAS` no se pueden abrir.

## Versiones

Se usan ediciones con soporte prolongado y con el número exacto fijado. Dependabot propone cada parche y las pruebas lo revisan antes de aceptarlo.

| Componente | Versión | Parches de seguridad hasta |
|---|---|---|
| Django LTS | 5.2.20 | abril de 2028 |
| Python | 3.13.18, sobre Debian 13 | octubre de 2029 |
| PostgreSQL | 17.12, sobre Debian 13 | noviembre de 2029 |
| Caddy | 2.11.9, sobre Debian 13 | No tiene edición LTS: solo recibe parches la última. Actualiza cada mes |
| Docker Engine | La estable del repositorio oficial | No tiene edición LTS |
