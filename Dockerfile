# SPDX-License-Identifier: AGPL-3.0-or-later
FROM python:3.13.18-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_ROOT_USER_ACTION=ignore
WORKDIR /srv
COPY requirements.txt .
# --require-hashes: pip rechaza cualquier paquete distinto del que se probó.
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY manage.py ./
COPY panel ./panel
COPY tv ./tv
COPY herramientas ./herramientas
RUN CLAVE_SECRETA=solo-para-reunir-los-archivos-estaticos-aqui CODIGO_REGISTRO=x DIRECCION=x BD_CLAVE=x \
    python manage.py collectstatic --noinput \
 && python -m compileall -q panel tv \
 && useradd -u 10001 -M -s /usr/sbin/nologin panel
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --start-interval=2s \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud', timeout=4)"]
# Un proceso con hilos: poca memoria, y los límites de intentos se cuentan en un solo lugar.
CMD ["gunicorn", "panel.wsgi", "--bind=0.0.0.0:8000", "--workers=1", "--threads=8", "--timeout=30", \
     "--max-requests=20000", "--worker-tmp-dir=/dev/shm", "--no-control-socket"]
