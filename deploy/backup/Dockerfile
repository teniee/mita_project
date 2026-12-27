# The daily backup job (docs/release/backups.md): a Railway service of its own that
# starts once a day, does its work and ends. Never runs migrations.

FROM python:3.12-slim AS builder
WORKDIR /install
COPY requirements-backup.lock .
RUN pip install --prefix=/install/deps --no-cache-dir --disable-pip-version-check \
      --no-deps -r requirements-backup.lock

FROM python:3.12-slim
# The version of the database, or a newer one: an older pg_dump refuses the server
ARG POSTGRES=18
# From PostgreSQL's own repository, in the order of the official image: first what
# keeps the installation from starting a server, then the server. We need it too,
# because every copy is restored into one that lives for a minute.
RUN export DEBIAN_FRONTEND=noninteractive key=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
 && apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && install -d "$(dirname "$key")" \
 && curl -fsS -o "$key" https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && . /etc/os-release \
 && echo "deb [signed-by=$key] https://apt.postgresql.org/pub/repos/apt $VERSION_CODENAME-pgdg main" \
      > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends postgresql-common \
 && sed -ri 's/^#?(create_main_cluster) .*$/\1 = false/' /etc/postgresql-common/createcluster.conf \
 && grep -qx 'create_main_cluster = false' /etc/postgresql-common/createcluster.conf \
 && apt-get install -y --no-install-recommends "postgresql-$POSTGRES" \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd -r mita && useradd -r -g mita -s /bin/false mita
COPY --from=builder /install/deps /usr/local
WORKDIR /app
COPY scripts/backup ./scripts/backup
COPY scripts/release/compare_databases.py ./scripts/release/
ENV PATH=/usr/lib/postgresql/${POSTGRES}/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=UTC
# PostgreSQL refuses to run as root
USER mita
CMD ["python", "scripts/backup/run_backup.py"]
