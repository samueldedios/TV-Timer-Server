# SPDX-License-Identifier: AGPL-3.0-or-later
# El programa oficial de Caddy sobre Debian 13: soporte prolongado y sin los paquetes de Alpine.
FROM caddy:2.11.9-alpine AS oficial

FROM debian:13.8-slim
RUN apt-get update -q && apt-get install -y -q --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=oficial /usr/bin/caddy /usr/bin/caddy
ENV XDG_CONFIG_HOME=/config XDG_DATA_HOME=/data
CMD ["caddy", "version"]
