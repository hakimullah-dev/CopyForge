# ── Stage 1: dependency builder ──────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip --quiet \
 && pip install --prefix=/install --no-cache-dir -r requirements.txt

# ── Stage 2: runtime image ───────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

# Runtime libs required by asyncpg and curl for healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
 && rm -rf /var/lib/apt/lists/*

# Non-root user
RUN addgroup --system --gid 1001 copyforge \
 && adduser  --system --uid 1001 --gid 1001 --no-create-home copyforge

# Copy installed packages from builder
COPY --from=builder /install /usr/local

WORKDIR /app

# Copy only what the server needs at runtime
COPY --chown=copyforge:copyforge app/        app/
COPY --chown=copyforge:copyforge alembic/    alembic/
COPY --chown=copyforge:copyforge alembic.ini alembic.ini
COPY --chown=copyforge:copyforge prompts/    prompts/
COPY --chown=copyforge:copyforge scripts/    scripts/
COPY --chown=copyforge:copyforge docker/     docker/

RUN chmod +x docker/entrypoint.sh

USER copyforge

EXPOSE 8000

ENTRYPOINT ["docker/entrypoint.sh"]
