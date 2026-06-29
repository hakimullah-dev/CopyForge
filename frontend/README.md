# CopyForge — Frontend

Next.js 14 (App Router) + Tailwind CSS frontend for the CopyForge multi-agent copywriting API.

## Prerequisites

- Node.js 18+
- The CopyForge backend running (see root `README` — default `http://localhost:8000`)
- A valid CopyForge API key (create a tenant row in the database with a hashed key)

## Getting started

```bash
cd frontend
cp .env.local.example .env.local   # then edit with your values
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Environment variables

| Variable                | Required | Default                    | Description                                        |
|-------------------------|----------|----------------------------|----------------------------------------------------|
| `COPYFORGE_BACKEND_URL` | No       | `http://localhost:8000`    | Base URL of the CopyForge API (no trailing slash). |
| `COPYFORGE_API_KEY`     | Yes      | —                          | Your tenant API key.                               |

These are **server-side** variables (no `NEXT_PUBLIC_` prefix). The key never leaves the Next.js server process; the browser only ever talks to `/api/*` route handlers.

## Creating an API key

The API key is stored as a SHA-256 hex digest in the `tenants` table. To create one:

```python
import hashlib, asyncio
from app.db.session import make_session_factory
from app.db.repository import create_tenant

key = "my-secret-key"          # use something strong in production
key_hash = hashlib.sha256(key.encode()).hexdigest()

async def main():
    factory = make_session_factory("postgresql+asyncpg://localhost/copyforge")
    async with factory() as session:
        tenant = await create_tenant(session, name="My Workspace", api_key_hash=key_hash)
        print(f"Tenant id: {tenant.id}")

asyncio.run(main())
```

Then set `COPYFORGE_API_KEY=my-secret-key` in `.env.local`.

## Pages

### `/` — Generate

A two-column layout (form left, result right). Fill in a plain-language brief, pick a content type, optionally choose a tone and a saved brand voice, then click **Generate**.

**Loading state:** the four pipeline stages (brief extraction → strategy → writing → polishing) animate as the backend runs synchronously.

**Incomplete brief:** if the model needs more information before writing, it surfaces up to five clarifying questions inline. Answer them and resubmit — no page reload needed.

**Result view:**
- The copy is rendered in a serif, paper-card layout optimised for reading.
- **Copy to clipboard** button (with a checkmark confirmation flash).
- **Eval score badge** — hover to see per-dimension scores (clarity, persuasion, hook strength, etc.). Only shown when the pipeline ran with an evaluator attached.
- **Strategy panel** — expandable accordion showing the chosen framework, big idea, emotional angle, section plan, and CTA strategy.

### `/voices` — Brand Voices

Paste 200+ words of representative brand copy. CopyForge reverse-engineers the brand's personality traits, vocabulary, reading level, and sample sentences. Saved voices appear as a list and can be selected in the generation form.

## Architecture

```
src/
├── app/
│   ├── api/
│   │   ├── generate/route.ts   # Proxies POST /v1/copy/sync
│   │   └── voices/route.ts     # Proxies GET+POST /v1/voices
│   ├── voices/page.tsx
│   ├── page.tsx
│   ├── layout.tsx
│   └── globals.css
├── components/
│   ├── Nav.tsx
│   ├── GenerateForm.tsx        # State machine + form
│   ├── PipelineStages.tsx      # Animated loading indicator
│   ├── ClarifyingQuestions.tsx # Incomplete-brief flow
│   ├── CopyResult.tsx          # Copy display + meta bar
│   ├── EvalBadge.tsx           # Score badge with tooltip
│   ├── StrategyPanel.tsx       # Blueprint accordion
│   └── VoicesClient.tsx        # Voices page client component
└── lib/
    ├── types.ts                # Shared TypeScript types
    └── api.ts                  # Client-side fetch helpers
```

All state is held in React (`useState`). There is no localStorage, no external state library, and no cookie-based session — the API key stays on the server.

## Production build

```bash
npm run build
npm run start
```

For deployment, set `COPYFORGE_BACKEND_URL` and `COPYFORGE_API_KEY` as server-side environment variables in your hosting platform (Vercel, Railway, Fly.io, etc.).
