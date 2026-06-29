# CopyForge — Project Report

**Generated on: 2026-06-27**

---

## Executive Summary

CopyForge is a production-grade multi-agent AI copywriting API backed by a Next.js frontend. The core engine — a seven-stage pipeline (brief extraction → research → strategy → writing → editing → evaluation → optional remediation) — is fully implemented with five specialized agent classes, a Jinja2-versioned prompt system, Qdrant-backed RAG, and a PostgreSQL-persisted job/tenant model. The frontend, REST API, auth layer, Docker/Traefik deployment stack, and test suite are all built and functional. Three test failures exist (two caused by a deliberate `/health` response change made in this session, one a SQLite timestamp-resolution fluke in tests). Overall, CopyForge is feature-complete at the MVP level; the primary production gap is the use of FastAPI `BackgroundTasks` for async jobs instead of a durable queue (arq/Celery).

---

## 1. Project Overview

CopyForge is a multi-tenant SaaS API that generates professional marketing copy using an orchestrated chain of LLM agents. Users submit a raw brief (product description, target audience, goals); the system extracts a structured brief, optionally queries web research, selects the optimal copywriting framework (PAS, AIDA, BAB, etc.), writes a first draft, polishes it through a critique loop, and scores the result on seven quality dimensions. A Next.js 14 frontend provides a generation form and brand-voice management UI. The backend is FastAPI with PostgreSQL for job persistence and Qdrant for semantic swipe-file retrieval. The full stack is containerised with Docker Compose behind Traefik with automatic Let's Encrypt TLS.

---

## 2. Tech Stack

| Layer | Technology | Version |
|---|---|---|
| Backend framework | FastAPI | 0.115.6 |
| Python | CPython | 3.11 |
| LLM provider | OpenAI Chat Completions | openai SDK 1.59.6 |
| LLM models | gpt-4o (creative), gpt-4o-mini (parse/critique/eval) | — |
| Async ORM | SQLAlchemy | 2.0.36 |
| DB driver | asyncpg | 0.30.0 |
| Database | PostgreSQL | 16 (docker) |
| Vector store | Qdrant | 1.9.2 (docker) |
| Migrations | Alembic | 1.14.0 |
| Prompt templating | Jinja2 | 3.1.5 |
| Structured logging | structlog | 24.4.0 |
| Readability scoring | textstat | 0.7.3 |
| Retry logic | tenacity | 9.0.0 |
| Production server | Gunicorn + UvicornWorker | gunicorn 23.0.0 |
| Dev server | uvicorn | 0.34.0 |
| Frontend | Next.js 14 App Router | 14.2.20 |
| Frontend language | TypeScript | 5.x |
| Styling | Tailwind CSS | 3.4.1 |
| Reverse proxy | Traefik | v3.1 |
| Containerisation | Docker Compose | v2 |
| Testing | pytest + pytest-asyncio | 8.3.4 / 0.24.0 |
| Linting | ruff | 0.9.1 |

---

## 3. Architecture Summary

```
Browser / API client
       │
       ▼
  [Next.js 14]  (/frontend)
  Route handlers  ← API key injected server-side, never in browser
  /api/generate
  /api/voices
       │
       ▼  HTTPS via Traefik
  [FastAPI app]  (app/)
  POST /v1/copy/sync   POST /v1/copy   GET /v1/copy/{id}
  POST /v1/voices      GET /v1/voices
  GET /health
       │  X-API-Key → SHA-256 → tenants table
       │
  ┌────┴──────────────────────────────────────────────────────┐
  │                  CopyPipeline (orchestrator)               │
  │                                                           │
  │  1. BriefAgent      → CopyBrief (or IncompleteBriefError) │
  │  2. ResearchAgent   → ResearchPack (web search / fake)    │
  │  3. StrategistAgent → CopyBlueprint (framework choice)    │
  │  4. WriterAgent     → CopyDraft v1 (+ Qdrant RAG)        │
  │  5. EditorAgent     → CopyDraft v2+ (polish loop)        │
  │  6. Evaluator       → EvalScore (7-dim + deterministic)   │
  │  7. [Remediation]   → CopyDraft v3 (if score < threshold) │
  └───────────────┬───────────────────────────────────────────┘
                  │
        ┌─────────┼──────────────┐
        ▼         ▼              ▼
  [PostgreSQL]  [Qdrant]   [OpenAI API]
  5 tables      swipe_files  gpt-4o
  tenant-scoped RAG search   gpt-4o-mini
  async jobs                 embeddings
  results
```

All LLM calls go through `LLMClient`, which logs cost + latency per call and accumulates `total_cost_usd` per pipeline run (emitted in the `pipeline_complete` log event). Prompts are versioned Jinja2 templates stored in `prompts/<agent>/<name>.vN.jinja2`.

---

## 4. Module / Feature Inventory

| Module / Feature | Status | Key Files | Notes / Gaps |
|---|---|---|---|
| **CopyPipeline orchestrator** | Complete | `app/orchestrator/pipeline.py` | All 7 stages wired; `total_cost_usd` logged in `pipeline_complete` |
| **BriefAgent** | Complete | `app/agents/brief_agent.py`, `prompts/brief/extract.v1.jinja2` | Completeness gate; surfaces clarifying questions |
| **ResearchAgent** | Complete | `app/agents/research_agent.py`, `prompts/research/synthesize.v1.jinja2` | `FakeSearchProvider` for dev; `OpenAIWebSearchProvider` requires openai ≥ 1.66 (currently 1.59.6) |
| **StrategistAgent** | Complete | `app/agents/strategist_agent.py`, `prompts/strategy/blueprint.v1.jinja2` | Selects from 6 frameworks using full framework library in prompt |
| **WriterAgent** | Complete | `app/agents/writer_agent.py`, `prompts/writer/draft.v1.jinja2` | Fetches top-3 semantic swipes from Qdrant; `[Section Label]` parsing |
| **EditorAgent** | Complete | `app/agents/editor_agent.py`, `prompts/editor/critique.v1.jinja2` | Deterministic banned-word pre-scan + LLM critique loop |
| **Evaluator** | Complete | `app/evaluation/evaluator.py`, `app/evaluation/deterministic.py` | 7 LLM dimensions + 5 deterministic signals; weighted scoring; remediation trigger |
| **Banned-word scanner** | Complete | `app/agents/banned_words.py` | 39 entries (23 words + 16 phrases); pure regex |
| **LLM client + retry** | Complete | `app/core/llm_client.py` | Exponential backoff (3 attempts); `total_cost_usd` accumulator; JSON correction loop |
| **Cost estimation** | Complete | `app/core/cost.py` | Pricing table for gpt-4o, gpt-4o-mini, gpt-4-turbo, gpt-3.5-turbo, embedding models |
| **Prompt manager** | Complete | `app/core/prompt_manager.py`, `prompts/` | Versioned Jinja2 templates; auto-selects highest version; 11 templates |
| **Framework library** | Complete | `app/knowledge/frameworks/` | 6 frameworks (PAS/AIDA/BAB/FAB/4Ps/PASTOR) with full metadata |
| **Content-type specs** | Complete | `app/content_types/specs.py` | 8 types with structural rules, length guidance, variant extraction |
| **RAG / SwipeStore** | Complete | `app/knowledge/rag/store.py`, `app/knowledge/rag/embeddings.py` | Qdrant-backed; `text-embedding-3-small`; optional (pipeline runs without it) |
| **Brand-voice analyzer** | Complete | `app/knowledge/voice/analyzer.py`, `prompts/voice/analyze.v1.jinja2` | Reverse-engineers BrandVoice from sample copy |
| **Brand-voice storage** | Partial | `app/knowledge/voice/store.py`, `app/db/models.py` | **Dual system**: legacy file-based store (`data/voices/*.json`) + DB-backed model. Not consolidated; file store is used by analyzer; DB store is used by API |
| **Database models** | Complete | `app/db/models.py`, `alembic/` | 5 tables; initial migration `0001_initial.py` present |
| **Repository layer** | Complete | `app/db/repository.py` | All CRUD; mandatory `tenant_id` on every query; no cross-tenant leakage possible |
| **Authentication** | Complete | `app/api/auth.py` | X-API-Key → SHA-256 → tenants table; HTTP 401 on mismatch |
| **Async job API** | Partial | `app/api/v1/copy.py`, `app/api/jobs.py` | Job created and tracked in DB; uses FastAPI `BackgroundTasks` (not durable — in-flight jobs lost on worker restart) |
| **Sync copy API** | Complete | `app/api/v1/copy.py` | `/v1/copy/sync`; `IncompleteBriefError` → HTTP 422 with questions array |
| **Brand-voice API** | Complete | `app/api/v1/voices.py` | Create (from sample or explicit object) + list |
| **Health endpoint** | Complete | `app/main.py` | Returns `status`, `service`, `version`, `uptime_seconds` |
| **Legacy generate endpoint** | Complete | `app/api/v1/generate.py` | `/api/v1/generate` (no auth); kept for backward compat |
| **Structured logging** | Complete | `app/logging_conf.py` | ConsoleRenderer (dev) / JSONRenderer (prod); every LLM call logged with cost |
| **Frontend — Generate page** | Complete | `frontend/src/app/page.tsx`, `frontend/src/components/GenerateForm.tsx` | Two-column layout; pipeline animation; clarifying-question flow; copy-to-clipboard |
| **Frontend — EvalBadge** | Complete | `frontend/src/components/EvalBadge.tsx` | Colour-coded score badge; hover tooltip with all 7 dimensions |
| **Frontend — StrategyPanel** | Complete | `frontend/src/components/StrategyPanel.tsx` | Collapsible accordion; framework, big idea, section plan, CTA |
| **Frontend — Voices page** | Complete | `frontend/src/components/VoicesClient.tsx` | Create voice from sample; list voices with avatars |
| **Frontend — API proxy routes** | Complete | `frontend/src/app/api/generate/route.ts`, `frontend/src/app/api/voices/route.ts` | Server-side only; API key never in browser bundle |
| **Dockerfile (multi-stage)** | Complete | `Dockerfile` | Builder + runtime stages; non-root user `copyforge` (uid 1001); `libpq5`+`curl` in runtime |
| **Docker Compose (production)** | Complete | `docker-compose.yml` | Traefik + PostgreSQL + Qdrant + API; all healthchecks; `restart: unless-stopped`; commented worker stub |
| **Docker Compose (dev override)** | Complete | `docker-compose.override.yml` | Disables Traefik; exposes ports; uvicorn `--reload` |
| **Entrypoint script** | Complete | `docker/entrypoint.sh` | `alembic upgrade head` → Gunicorn; respects `WORKERS` + `GUNICORN_TIMEOUT` env vars |
| **Seed script** | Complete | `scripts/seed_swipes.py` | Reads `data/swipes.json`; `--clear` flag; `data/` not baked into image (must `docker compose cp`) |
| **Deploy documentation** | Complete | `docs/DEPLOY.md` | DNS, first deploy, tenant key creation, seed, Postgres/Qdrant backup, log tailing, monitoring |
| **Durable task queue** | Not started | `docker-compose.yml` (comments) | Worker service commented out; arq migration path documented but not implemented |
| **Prometheus `/metrics`** | Not started | — | Discussed in spec; not implemented. Logging-based cost visibility is in place. |
| **Rate limiting** | Not started | — | No per-tenant rate limiting on API endpoints |
| **Job list / pagination endpoint** | Not started | — | `list_jobs` exists in repository but no GET endpoint exposes it to clients |

---

## 5. API Endpoints

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `POST` | `/v1/copy` | Create async copy-generation job; returns `job_id` | X-API-Key |
| `GET` | `/v1/copy/{job_id}` | Poll job status; returns result when `done` | X-API-Key |
| `POST` | `/v1/copy/sync` | Run full pipeline synchronously; returns `CopyOutput` | X-API-Key |
| `POST` | `/v1/voices` | Create brand voice (from sample copy or explicit object) | X-API-Key |
| `GET` | `/v1/voices` | List voices for the authenticated tenant | X-API-Key |
| `GET` | `/health` | Service liveness check; returns status, version, uptime | None |
| `POST` | `/api/v1/generate` | Legacy sync endpoint (no auth, no tenant scope) | None |

**Not found:** `GET /v1/copy` (job list), `/metrics`, `/v1/tenants/*`.

---

## 6. Data Model

### Tables

| Table | Key Columns | Relationships |
|---|---|---|
| `tenants` | `id` (UUID PK), `name`, `api_key_hash` (SHA-256 hex), `created_at` | Parent of all scoped tables |
| `brand_voices` | `id` (UUID PK), `tenant_id` (FK → tenants), `name`, `profile_json` (full BrandVoice), `created_at` | Belongs to tenant |
| `projects` | `id` (UUID PK), `tenant_id` (FK → tenants), `name`, `created_at` | Belongs to tenant |
| `copy_jobs` | `id` (UUID PK), `tenant_id` (FK → tenants), `project_id` (FK → projects, nullable), `content_type`, `status` (enum: pending/running/done/failed), `request_json`, `created_at` | Belongs to tenant; has one result |
| `copy_results` | `id` (UUID PK), `job_id` (FK → copy_jobs), `final_content`, `blueprint_json`, `eval_score` (float), `versions_json`, `cost_usd`, `created_at` | Belongs to job |

All repository functions take `tenant_id` as a mandatory parameter — accidental cross-tenant queries are structurally impossible.

### File-based store (legacy, parallel to DB)

`data/voices/<id>.json` — written by `app/knowledge/voice/store.py`. Used by the voice analyzer flow; not exposed by the v1 voices API (which uses the DB).

---

## 7. External Integrations & Services

| Service | Purpose | Status |
|---|---|---|
| **OpenAI Chat Completions** | All LLM inference (brief, strategy, write, edit, eval) | Complete — `gpt-4o` + `gpt-4o-mini` via `LLMClient` |
| **OpenAI Embeddings** | Swipe-file vectorisation (`text-embedding-3-small`) | Complete — `app/knowledge/rag/embeddings.py` |
| **OpenAI Web Search (Responses API)** | Live research in `ResearchAgent` | Partial — `OpenAIWebSearchProvider` implemented but requires openai ≥ 1.66 (pinned at 1.59.6); `FakeSearchProvider` used by default |
| **Qdrant** | Vector store for semantic swipe retrieval | Complete — `app/knowledge/rag/store.py`; pipeline degrades gracefully if unavailable |
| **PostgreSQL** | Tenant, job, voice, result persistence | Complete — async SQLAlchemy + asyncpg |
| **Traefik + Let's Encrypt** | TLS termination + HTTP→HTTPS redirect | Complete — configured in `docker-compose.yml` |
| **Uptime Kuma** (optional) | Uptime monitoring against `/health` | Not started — documented in `docs/DEPLOY.md`, not deployed |
| **Log aggregation** (Loki / Datadog / etc.) | Structured JSON log shipping | Not started — JSON logs emitted in prod; shipping not configured |
| **Redis / arq** | Durable background task queue | Not started — commented-out worker stub in compose file |

---

## 8. Tests & Quality

### Results

```
721 tests collected across 19 files
718 passed  |  3 failed  |  0 errors
Run time: 19.85 s (all LLM calls mocked — no API key required)
```

### Failures

| Test | Root Cause | Severity |
|---|---|---|
| `test_api.py::test_health_endpoint` | `/health` now returns `version` + `uptime_seconds`; test asserts the old 2-key response | Low — test needs updating, not the code |
| `test_health.py::test_health_returns_correct_json` | Same cause as above | Low — test needs updating |
| `test_repository.py::test_list_jobs_ordered_newest_first` | Two jobs created within the same millisecond in SQLite share identical `created_at`; `ORDER BY created_at DESC` is non-deterministic when equal | Low — SQLite resolution issue; PostgreSQL (production DB) uses microsecond precision and this does not occur |

### Coverage by area

| Area | Covered | Notes |
|---|---|---|
| Agent classes (Brief, Research, Strategist, Writer, Editor) | Yes | Mocked LLM responses; tests schema outputs and prompt rendering |
| Evaluator (deterministic + LLM judge) | Yes | Deterministic checks are fully testable; LLM judge mocked |
| Pipeline orchestrator | Yes | All 7 stages exercised with mock agents; error paths (IncompleteBriefError, PipelineStageError) tested |
| LLM client (retry, JSON correction, cost) | Yes | `RateLimitError`, `APITimeoutError` retry paths; JSON correction loop |
| Cost estimation | Yes | All model price lookups |
| Prompt manager | Yes | Template loading, version selection, rendering |
| Framework library | Yes | All 6 frameworks load and render |
| Content-type specs | Yes | All 8 types validate |
| RAG / SwipeStore | Yes | Mocked Qdrant client |
| Voice analyzer | Yes | Mocked LLM |
| Database repository | Yes | Uses aiosqlite in-memory (full async path) |
| REST API endpoints | Yes | `ASGITransport` + `httpx.AsyncClient`; auth, 422 handling |
| Config / settings | Yes | Env var loading, defaults |
| **Frontend** | **No** | No automated frontend tests; no Playwright/Cypress |
| **Dockerfile build** | **No** | Not tested in CI |
| **Alembic migrations** | **No** | Migration script exists; not tested in pytest suite |

### Fix required now

Update two test assertions to match the expanded `/health` response:

```python
# tests/test_health.py and tests/test_api.py
assert response.json()["status"] == "ok"   # instead of asserting full dict equality
assert response.json()["service"] == "copyforge"
```

---

## 9. Deployment Status

### What exists

| Component | Status |
|---|---|
| `Dockerfile` (multi-stage, non-root) | Complete |
| `docker-compose.yml` (prod: Traefik + DB + Qdrant + API) | Complete |
| `docker-compose.override.yml` (dev) | Complete |
| `docker/entrypoint.sh` (migrate → Gunicorn) | Complete |
| `.env.production.example` | Complete |
| `docs/DEPLOY.md` | Complete |
| Alembic migration (`0001_initial.py`) | Complete |
| Healthchecks on all services | Complete |
| `restart: unless-stopped` on all services | Complete |

### Gaps before production traffic

| Gap | Impact |
|---|---|
| FastAPI `BackgroundTasks` for async jobs | Jobs lost on worker restart; not suitable for >10 req/min sustained load |
| No Redis / arq worker service | Worker stub is commented out in compose; needs Redis + arq wired in |
| No rate limiting | Any valid API key can saturate the OpenAI quota |
| `data/swipes.json` not in image | Seed step requires manual `docker compose cp`; no automated seeding |
| No CI/CD pipeline | No GitHub Actions / GitLab CI file; deploy is manual `docker compose up --build` |
| Frontend not containerised | `frontend/` has no Dockerfile; must be deployed separately (Vercel/Railway/etc.) |
| `openai` pinned at 1.59.6 | Live web research (`OpenAIWebSearchProvider`) requires ≥ 1.66 |

### Readiness verdict

**Development / demo:** Ready — `docker compose up -d` brings up all services healthy in a fresh environment.  
**Production:** Conditional — works for low-volume use; durable job queue and rate limiting are needed before serving real users at scale.

---

## 10. Known Issues & TODOs

| Location | Issue | Type |
|---|---|---|
| `app/api/jobs.py:7`, `app/api/v1/copy.py:80` | `NOTE: BackgroundTasks` adequate for low-volume; swap to arq/Celery for scale | Design debt |
| `app/knowledge/voice/store.py` | File-based voice store (`data/voices/`) coexists with DB-backed model; not consolidated | Tech debt |
| `app/agents/research_agent.py` | `OpenAIWebSearchProvider` requires `openai>=1.66`; pinned at 1.59.6 | Dependency gap |
| `tests/test_health.py`, `tests/test_api.py` | Two tests assert 2-key `/health` dict; response now has 4 keys after today's change | Test bug (introduced this session) |
| `tests/test_repository.py` | `test_list_jobs_ordered_newest_first` fails under SQLite due to same-millisecond timestamps | Test env limitation |
| `docker-compose.yml` | Worker service commented out; migration path documented but not implemented | Not started |
| `docker/entrypoint.sh` | `data/` not in Docker image; seed step requires `docker compose cp` before seeding | Operational friction |
| No frontend tests | Zero automated coverage for the React UI | Gap |
| No CI file | No automated test run on push | Gap |
| No `GET /v1/copy` endpoint | `list_jobs` exists in repository but has no HTTP route | Missing endpoint |
| No rate limiting middleware | API accepts unlimited requests per key | Security gap |

---

## 11. What's Left To Build

In priority order:

1. **Fix the 3 failing tests** — Two are one-liners (change `==` dict assertion to key checks). One needs a `created_at` offset in the test setup.

2. **Upgrade OpenAI SDK → ≥ 1.66 + enable live research** — `pip install "openai>=1.66"`, switch `build_pipeline` to use `OpenAIWebSearchProvider`. Currently all research uses fake data.

3. **Durable async job queue** — Add Redis to `docker-compose.yml`, install `arq`, create `app/worker.py`, uncomment the worker service, replace `background_tasks.add_task` with `arq_pool.enqueue_job`. Required before real async workloads.

4. **Consolidate voice storage** — Remove `app/knowledge/voice/store.py` file-based path; route the analyzer result directly to the DB repository. Eliminates the dual-store confusion.

5. **`GET /v1/copy` (job list endpoint)** — The repository function exists; just needs a route with optional `status` filter and cursor/limit pagination.

6. **Frontend Dockerfile + compose integration** — Add `frontend/Dockerfile` (Node 20, `npm run build`, `npm start`) and a `frontend` service in `docker-compose.yml` with Traefik labels for the UI subdomain.

7. **CI/CD pipeline** — GitHub Actions: `pytest` + `ruff` on push; `docker build` on tag; optional deploy step.

8. **Rate limiting** — `slowapi` or a Traefik `rateLimit` middleware per API key.

9. **Per-request cost endpoint** — `GET /v1/copy/{job_id}/cost` returning `copy_results.cost_usd`; useful for tenant billing visibility.

10. **Frontend test suite** — Playwright e2e for the generation form, clarifying-question flow, and voices page.

---

## 12. Overall Completion Estimate

**~82% complete**

The entire intelligent core (pipeline, all agents, evaluation, RAG, cost tracking, auth, data model, prompt system) is fully built and tested. The frontend, deployment stack, and documentation are production-quality. The remaining 18% is: fixing 3 test failures, upgrading the OpenAI SDK to enable live research, replacing `BackgroundTasks` with a durable queue for async jobs, consolidating the dual voice store, and adding CI and rate limiting.

---

*Report covers commit state as of 2026-06-27. Run `python -m pytest tests/ -v` to reproduce test results.*
