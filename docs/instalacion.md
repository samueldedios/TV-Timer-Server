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

## Si el TV no se vincula

«Servidor sin vincular», en la pantalla del PIN, no es un error: es lo que dice el TV hasta que lo vinculas. Se hace en **Control web > Conexiones > Vincular con el panel**. **Medición en mi servidor**, justo debajo, es para otro programa.

| El TV dice | Qué revisar |
|---|---|
| No se pudo conectar | Que el TV y el servidor estén en la misma red, que la dirección sea la correcta y que `docker compose ps` muestre todo en marcha. Si cambiaste el puerto, escríbelo: `192.168.88.20:8443` |
| En esa dirección no responde un TV Timer Server | La IP cambió o no es la que elegiste al instalar. Ábrela en el navegador: la página dice cuál es la correcta. Pasa también al escribir `http://` cuando el servidor usa HTTPS: escribe solo la IP o el nombre |
| El certificado del servidor no es válido | La fecha y la hora del TV: un reloj atrasado o más de 12 horas adelantado lo invalida. Actívale la hora automática. Pasa también al escribir el puerto HTTP en lugar del HTTPS, o `https://` con una IP que ya no es la del servidor |
| Este TV no pudo crear su clave | Con un servidor anterior a la 1.2.1, casi siempre es la dirección equivocada. Actualízalo |
| Demasiados intentos | Espera 10 minutos |
| El código venció | Dura 10 minutos. Pide otro en el TV |

### Si cambió la IP o el nombre del servidor

1. Reserva la IP en tu router para que no vuelva a cambiar.
2. En `.env`, corrige `DIRECCION` y ejecuta `docker compose up -d`.
3. En el TV, **Desvincular este TV** y vincúlalo con la dirección nueva. En el panel, desvincula el TV anterior: su historial no pasa al nuevo.

## Si publicas el servicio en Internet

- Pon la máquina virtual en su propia VLAN, sin acceso a tu red de casa ni a la consola de Proxmox.
- Deja SSH y Proxmox solo por VPN.
- Configura el correo en `.env`: hace falta para verificar cuentas y recuperar contraseñas.
- Manejarás datos relacionados con menores. Revisa las obligaciones legales de tu país antes de abrir el registro.
