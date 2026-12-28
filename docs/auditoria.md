# Auditoría de seguridad de la versión 1.0.0

**Fecha:** 28 de diciembre de 2026. **Resultado:** 9 hallazgos corregidos y ninguno abierto. Cada uno que se pudo reproducir quedó como prueba automática.

Es una revisión interna asistida por IA, con OWASP ASVS 5.0 nivel 2 y OWASP Top 10 como guía. Una segunda revisión, separada de quien escribió el código, atacó una instancia de prueba. **No es una certificación ni reemplaza a un auditor externo**, recomendable antes de abrir el servicio al público.

## Hallazgos

| Gravedad | Problema | Arreglo | Comprobación |
|---|---|---|---|
| Alta | Unas pocas conexiones lentas detenían el panel | Caddy recibe el mensaje completo antes de ocupar un hilo y corta a los 15 segundos | Reproducido y probado con 40 conexiones |
| Media | Quien tuviera muchas direcciones podía borrar los contadores de intentos | Espacio para 100 000 contadores; en IPv6 se cuenta la red /64 | Por lectura |
| Media | Un TV vinculado podía llenar el disco con apps o sucesos inventados | Topes por TV y por día, y máximo de envíos por minuto | Reproducido y probado |
| Media | Una copia de seguridad alterada no se detectaba con certeza | GnuPG con AES-256 en lugar de OpenSSL | Probado con una copia alterada |
| Media | La imagen oficial de Caddy traía un fallo crítico conocido de zlib, de Alpine (CVE-2026-4738) | El programa oficial corre ahora sobre Debian 13 | Detectado con Grype y vuelto a revisar |
| Baja | El registro revelaba qué correos tenían cuenta, sin saber el código | Sin código válido no se informa nada del correo | Reproducido y probado |
| Baja | Un carácter nulo o una hora gigante causaban error interno | Se validan antes de usarlos | Reproducido y probado |
| Baja | Un suceso con fecha del año 2100 quedaba siempre primero | Se ignoran fechas fuera de rango | Reproducido y probado |
| Baja | 500 códigos pendientes impedían vincular a los demás | El tope sube a 5 000, además del límite por dirección | Por lectura |

## Qué resistió

Ver o cambiar datos de otra familia, repetir o alterar envíos, suplantar un TV, reutilizar códigos e invitaciones, formularios desde otro sitio (CSRF), redirecciones externas, fingir otra dirección IP, entrar solo con la contraseña cuando hay segundo factor, y apagar la seguridad por filas o borrar la auditoría desde el panel.

## Herramientas

| Revisión | Resultado |
|---|---|
| `pruebas/probar.sh` | 74 comprobaciones correctas |
| Bandit y Ruff (reglas de seguridad) | Sin avisos |
| pip-audit | Sin fallos conocidos en las dependencias |
| Gitleaks | Sin claves en el repositorio |
| ShellCheck | Sin avisos |
| CodeQL | Sin hallazgos en el servidor. Se repite con cada cambio |
| Grype, en las cuatro imágenes | Ningún fallo crítico con arreglo disponible. Se repite con cada cambio y cada semana |

## Riesgos que se aceptan

- **Caddy 2.11.9** usa Go 1.27.3 y dos bibliotecas con fallos de gravedad alta que ya tienen versión corregida. Se resuelve cuando Caddy publique una versión nueva; Dependabot avisará.
- **Python 3.13.18** tiene fallos de gravedad media o baja corregidos solo en ediciones más nuevas.
- **Paquetes de Debian** con fallos conocidos que aún no tienen arreglo publicado.

## Qué no se probó

- Un TV real, Proxmox, Let's Encrypt y el envío de correo.
- Un ataque masivo desde muchas direcciones.
- La entrada con huella o rostro en un celular real.
- El cambio de correo cuando el servidor no tiene correo configurado: no verifica quién es el dueño de la dirección.
