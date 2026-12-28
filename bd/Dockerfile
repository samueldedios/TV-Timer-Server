# SPDX-License-Identifier: AGPL-3.0-or-later
FROM postgres:17.12-trixie
RUN apt-get update -q && apt-get install -y -q --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
COPY copias.sh /usr/local/bin/copias
ENTRYPOINT ["/bin/sh", "/usr/local/bin/copias"]
CMD ["vigilar"]
