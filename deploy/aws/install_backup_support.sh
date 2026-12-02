#!/bin/bash
# Ejecutar como root en Ubuntu. Instala solo clientes, sin otro servidor PostgreSQL.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
. /etc/os-release
apt-get update
apt-get install -y curl ca-certificates gpg
install -d /usr/share/postgresql-common/pgdg
curl --fail --proto '=https' --tlsv1.2 https://www.postgresql.org/media/keys/ACCC4CF8.asc \
  -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc
test "$(gpg --show-keys --with-colons /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc | awk -F: '$1=="fpr"{print $10;exit}')" = "B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8"
printf 'Types: deb\nURIs: https://apt.postgresql.org/pub/repos/apt\nSuites: %s-pgdg\nComponents: main\nSigned-By: /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc\n' "$VERSION_CODENAME" > /etc/apt/sources.list.d/pgdg.sources
apt-get update
apt-get install -y postgresql-client-18
/usr/lib/postgresql/18/bin/pg_dump --version
