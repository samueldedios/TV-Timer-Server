# Seguridad

Para avisar de un fallo, usa **Security → Report a vulnerability** en GitHub. No abras un issue público.

## Qué se protege y cómo

| Riesgo | Medida |
|---|---|
| Una familia ve datos de otra | Seguridad por filas de PostgreSQL con `FORCE`. El panel entra con un rol que no es dueño de las tablas. Sin familia definida, cero filas (`tv/seguridad.py`, `tv/migrations/0002_filas.py`, `0003_historial.py`) |
| Se filtra la base | Contraseñas con Argon2, secretos TOTP cifrados, y de cada TV solo la clave pública |
| Un TV falso o un envío copiado | Firma ECDSA P-256 sobre método, ruta, hora, TV y contenido. La hora debe avanzar en cada envío |
| Vincular un TV ajeno | Código de un uso que vence en 10 minutos, número igual en ambas pantallas, correo visible en el TV y PIN |
| Adivinar contraseñas o códigos | Límites de intentos por dirección (red /64 en IPv6) y por cuenta |
| Agotar el servidor | Caddy corta conexiones lentas y espera el mensaje completo antes de pasarlo. Cada TV tiene topes de envíos, apps y sucesos |
| Cambiar una copia | GnuPG con AES-256 detecta cualquier alteración al restaurar |
| El operador curiosea | Solo ve versión y conexión. El uso exige permiso de la familia, dura 24 horas y queda en la auditoría |
| Se altera la auditoría | El rol del panel solo puede agregar registros. Se guardan dos años |

Los contenedores corren sin privilegios y en solo lectura. La base no tiene salida a Internet ni puertos publicados.

## Lo que no cubre

- Quien controla el servidor o tiene `.env` puede leer todo.
- Las copias en `copias/` están cifradas, pero en el mismo equipo. Llévalas a otro lugar.
- Alguien puede engañar a un adulto para que ponga su PIN. El número y el correo reducen ese riesgo.
- Un ataque masivo desde muchas direcciones. Para un servicio público, pon delante protección contra DDoS.
- Sin correo configurado no se verifica que una dirección pertenezca a quien la escribe.
- Con `--https no`, la contraseña y los datos viajan sin cifrar por tu red.
