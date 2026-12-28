# SPDX-License-Identifier: AGPL-3.0-or-later
FROM postgres:17-alpine
RUN apk add --no-cache openssl
COPY copias.sh /usr/local/bin/copias
ENTRYPOINT ["/bin/sh", "/usr/local/bin/copias"]
CMD ["vigilar"]
