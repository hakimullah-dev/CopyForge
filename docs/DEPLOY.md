# CopyForge — Production Deployment Guide

Single-VPS deployment using Docker Compose + Traefik.  
Services: FastAPI (`api`), PostgreSQL 16 (`db`), Qdrant (`qdrant`), Traefik (`traefik`).

---

## Prerequisites

| Requirement | Notes |
|---|---|
| VPS | 2 GB RAM minimum, 10 GB disk |
| OS | Ubuntu 22.04 / Debian 12 (any Linux with Docker) |
| Docker | ≥ 24.x with Docker Compose v2 (`docker compose`) |
| Domain | A record for `copyforge.yourdomain.com` pointing to your VPS IP |
| Port access | 80 and 443 open in firewall / security group |

### Services started by `docker compose up -d`

| Service | Image | Purpose |
|---|---|---|
| `traefik` | traefik:v3.1 | Reverse proxy + Let's Encrypt TLS |
| `db` | postgres:16-alpine | Persistent relational store |
| `qdrant` | qdrant/qdrant:v1.9.2 | Vector store (swipe-file RAG) |
| `redis` | redis:7-alpine | arq job queue (required for async copy jobs) |
| `api` | built locally | FastAPI application |
| `worker` | built locally | arq worker — processes async copy jobs from Redis |

**Redis is required.** The async `POST /v1/copy` endpoint enqueues jobs to Redis via arq.  
Without the worker running, jobs will be created but never executed.

Install Docker on Ubuntu:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER && newgrp docker
```

---

## Research cost and latency

**Live web research is ON by default.** Every copy-generation request runs
`OpenAIWebSearchProvider` (OpenAI Responses API with `web_search_preview`) before
writing.  This means:

| Impact | Detail |
|---|---|
| **Extra latency** | Research adds ~5–15 seconds per job (2–3 concurrent searches + LLM synthesis) |
| **Extra cost** | Each web_search_preview call is billed at OpenAI's search-tool rate in addition to the generation tokens |
| **Real-time sources** | Research grounding significantly improves copy quality for product-aware briefs |

### Recommendations

- **Use `POST /v1/copy` (async queue) for all UI-driven generation.**  Research adds seconds
  that would block a synchronous HTTP response.  The async path is non-blocking: the user
  gets a `job_id` immediately and polls `GET /v1/copy/{job_id}` for the result.

- **`POST /v1/copy/sync` with research enabled needs a long timeout.**  The current
  `GUNICORN_TIMEOUT=180` in `.env.production.example` gives 3 minutes — sufficient for
  research + a full pipeline run.  Do not lower this value if the sync endpoint is used
  in production.

- **To opt out per-request**, callers can set `"skip_research": true` in the request body.
  This skips the search provider entirely and cuts latency by ~10 seconds.  Useful for
  drafts, retries, and cost-sensitive batch workloads.

---

## 1. Clone and configure

```bash
git clone https://github.com/your-org/copyforge.git
cd copyforge

cp .env.production.example .env
$EDITOR .env           # fill in OPENAI_API_KEY, POSTGRES_PASSWORD, API_DOMAIN, ACME_EMAIL
```

**Required values in `.env`:**

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `POSTGRES_PASSWORD` | Strong random password for the database |
| `API_DOMAIN` | Subdomain that resolves to this VPS, e.g. `copyforge.acme.com` |
| `ACME_EMAIL` | Email for Let's Encrypt (expiry notices) |

---

## 2. DNS

Create an A record:

```
copyforge.acme.com  →  <your VPS public IP>
```

Wait for DNS propagation before continuing (check with `dig copyforge.acme.com`).

---

## 3. First deploy

```bash
# Pull images, build API image, start all services
docker compose up -d --build

# Watch startup logs
docker compose logs -f
```

On first run Traefik will request a Let's Encrypt certificate.  
The `api` service waits for `db` and `qdrant` to pass their healthchecks before starting.  
Alembic migrations run automatically inside the `api` container before Gunicorn starts.

Verify all services are healthy:

```bash
docker compose ps
```

Expected output (all `healthy`):

```
NAME         STATUS
traefik      Up (healthy)
db           Up (healthy)
qdrant       Up (healthy)
api          Up (healthy)
```

---

## 4. Verify the API

```bash
curl https://copyforge.acme.com/health
# {"status":"ok","service":"copyforge","version":"0.1.0","uptime_seconds":12.3}

curl https://copyforge.acme.com/docs   # OpenAPI UI
```

---

## 5. Create a tenant API key

The API requires an `X-API-Key` header.  Run this inside the container to create a tenant:

```bash
docker compose exec api python - <<'EOF'
import asyncio, hashlib
from app.db.session import make_session_factory
from app.db.repository import create_tenant
from app.config import Settings

key = "your-strong-api-key-here"
key_hash = hashlib.sha256(key.encode()).hexdigest()

async def main():
    settings = Settings()
    factory = make_session_factory(str(settings.database_url))
    async with factory() as session:
        tenant = await create_tenant(session, name="Production", api_key_hash=key_hash)
        print(f"Created tenant: {tenant.id}")

asyncio.run(main())
EOF
```

Then configure the frontend with `COPYFORGE_API_KEY=your-strong-api-key-here`.

---

## 6. Seed the swipe file (optional)

The swipe file seeds example copy into Qdrant for RAG-assisted research.  
`data/` is not built into the image, so copy your JSON file into the running container first:

```bash
# Copy swipes data from your local machine into the container
docker compose cp data/swipes.json api:/app/data/swipes.json

# Then seed Qdrant
docker compose exec api python scripts/seed_swipes.py

# To wipe and re-seed:
docker compose exec api python scripts/seed_swipes.py --clear
```

---

## 7. Updating

```bash
git pull
docker compose up -d --build api
```

The entrypoint runs `alembic upgrade head` on each container start, so migrations apply automatically.

---

## 8. Backups

### PostgreSQL

```bash
# Dump to a timestamped file on the host
docker compose exec db pg_dump \
  -U "${POSTGRES_USER:-copyforge}" \
  "${POSTGRES_DB:-copyforge}" \
  | gzip > "backup-$(date +%Y%m%d-%H%M%S).sql.gz"

# Restore
gunzip -c backup-20240101-120000.sql.gz \
  | docker compose exec -T db psql \
      -U "${POSTGRES_USER:-copyforge}" \
      "${POSTGRES_DB:-copyforge}"
```

### Qdrant

Use the Qdrant snapshot API:

```bash
# Create a snapshot for the "swipes" collection
curl -X POST http://localhost:6333/collections/swipes/snapshots

# List available snapshots
curl http://localhost:6333/collections/swipes/snapshots

# Download the snapshot (replace SNAPSHOT_NAME)
curl -o swipes.snapshot \
  http://localhost:6333/collections/swipes/snapshots/SNAPSHOT_NAME
```

Or simply back up the Docker volume:

```bash
docker run --rm \
  -v copyforge_qdrant_data:/data \
  -v $(pwd):/backup \
  alpine tar czf /backup/qdrant-backup-$(date +%Y%m%d).tar.gz /data
```

---

## 9. Logs

```bash
# Tail all services
docker compose logs -f

# API only (structured JSON in production)
docker compose logs -f api

# Pretty-print JSON logs with jq
docker compose logs --no-log-prefix api | jq '.'

# Filter for pipeline completion events (shows per-request cost)
docker compose logs --no-log-prefix api \
  | jq 'select(.event == "pipeline_complete") | {request_id, total_cost_usd, total_latency_ms}'

# Filter for LLM call costs
docker compose logs --no-log-prefix api \
  | jq 'select(.event == "llm_call") | {agent, model, cost_usd, latency_ms}'
```

### Log shipping

In production, pipe Docker logs to a log aggregator. Options:

| Option | How |
|---|---|
| **Loki + Grafana** | Add `logging: driver: loki` to each service in compose; run Grafana+Loki on the same VPS or a separate host |
| **Datadog / Logtail / Papertrail** | Use the [Datadog Docker log driver](https://docs.datadoghq.com/agent/logs/?tab=dockeragent) or equivalent |
| **journald** | Docker's `json-file` driver (default) — logs persist in `/var/lib/docker/containers/…/…-json.log` and can be shipped with Promtail |

---

## 10. Monitoring

### Uptime

Deploy [Uptime Kuma](https://github.com/louislam/uptime-kuma) on the same VPS:

```bash
docker run -d --restart unless-stopped \
  -p 3001:3001 \
  -v uptime-kuma:/app/data \
  louislam/uptime-kuma:1
```

Add an HTTP monitor for `https://copyforge.acme.com/health` — it returns `200` when the API is ready.

### Cost visibility

Every request logs a `pipeline_complete` event with `total_cost_usd` (sum of all LLM calls in the run). Grep or aggregate these to build a cost dashboard in Grafana or any SQL tool against your log data.

---

## 11. Scaling

The default `WORKERS=2` suits a low-traffic VPS. For higher load:

- Increase `WORKERS` in `.env` (typical formula: `2 × CPU_count + 1`)
- For async pipelines that can queue, uncomment the `worker` service in `docker-compose.yml` and migrate to `arq` (instructions in the compose file comments)

---

## Troubleshooting

| Symptom | Check |
|---|---|
| `api` container exits immediately | `docker compose logs api` — usually a missing env var or bad `DATABASE_URL` |
| Certificate not issued | DNS not propagated yet; Traefik ACME rate-limited; check `docker compose logs traefik` |
| `db` unhealthy | Check `POSTGRES_PASSWORD` is set and matches in both `db` env and `DATABASE_URL` |
| `qdrant` healthcheck fails | Qdrant image may not have `curl`; replace healthcheck with `wget` or TCP check |
| Migration fails | `docker compose exec api alembic upgrade head` — inspect the output directly |
