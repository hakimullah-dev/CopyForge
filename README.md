# CopyForge

Multi-agent AI copywriting system built on FastAPI.

## Setup

### 1. Create and activate a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env and fill in your OPENAI_API_KEY
```

### 4. Run the development server

```bash
uvicorn app.main:app --reload
```

API is available at http://localhost:8000  
Docs at http://localhost:8000/docs

## Testing

```bash
pytest
```

## Linting

```bash
ruff check .
```

## Docker

```bash
docker compose up --build
```
