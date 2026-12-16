FROM postgres:19-alpine

HEALTHCHECK --interval=5s --timeout=5s --retries=10 --start-period=10s \
  CMD pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"
