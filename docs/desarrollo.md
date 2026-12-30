# Desarrollo

[Volver al inicio](../README.md)

## Pruebas

`./pruebas/probar.sh` inicia una copia aparte en los puertos 18080 y 18443, hace 89 comprobaciones, incluidos ataques, prueba la copia de seguridad y borra todo. Necesita Python con `cryptography`.

`node pruebas/prueba_qr.js` comprueba que el código del QR no se pierda al ingresar.

## Carpetas

| Carpeta | Contiene |
|---|---|
| `tv/` | Panel y API de los TV (`tv/api.py` describe la firma) |
| `panel/` | Configuración |
| `bd/`, `web/` | PostgreSQL, copias y Caddy |

## Probar sin tocar tu TV

```
docker compose exec -it panel python herramientas/tv_simulado.py
```

Muestra un código como lo haría el TV. Escríbelo en **Agregar TV** y comprueba que el número sea el mismo en los dos lados.
