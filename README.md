# metas

metas is a goal tracking application with tasks, progress tracking, a social feed, and AI features. The API uses Django REST Framework, while the frontend uses React, Vite, and Tailwind CSS. PostgreSQL stores application data, Redis provides feed caching, and Docker Compose runs the local environment.

## Features

- Registration, JWT authentication, and profile editing.
- Public and private goals, tasks, and progress tracking.
- A public goal feed with likes, comments, and notifications.
- Goal insights and an AI chat using free OpenRouter models.
- Metrics and traces with Prometheus, Grafana, Tempo, and OpenTelemetry.

The frontend was developed with AI assistance. Its pages, components, and tests are in `frontend`. The `/design-system` page documents the visual and interaction patterns used across the interface.

## Run locally

Docker and Docker Compose are required. Copy `.env.example` to `.env` in the repository root and fill in `SECRET_KEY`, `OPEN_ROUTER_KEY`, and the other required variables. The `.env` file is ignored by Git. An OpenRouter key is only needed to use the AI features.

```bash
docker compose up --build
```

The backend applies database migrations when it starts. Open the frontend at `http://localhost:5173`; the API is available at `http://localhost:8000/api/v1/`. Compose also starts PostgreSQL, Redis, and the local observability services. The containers currently run development servers.

## Checks and tests

Backend tests use `core.settings_test`, which configures SQLite and an in-memory cache. They can run without starting PostgreSQL or Redis. The commands below use `python -m django` to bypass the telemetry initialization in `manage.py`. To run them outside Docker, install Python 3.14, `uv`, Node.js 22, and npm.

```bash
cd backend
uv sync --frozen
uv run --frozen python -m django check --settings=core.settings_test
uv run --frozen python -m django test --settings=core.settings_test
cd ../frontend
npm ci
npm run lint
npm test
npm run build
```

The workflow in `.github/workflows/ci.yml` runs these checks on every push and pull request without starting the development services. On a successful `master` push, the VPS user timer verifies the completed CI run for that exact SHA and deploys it.

## Production deployment

See [docs/deployment.md](docs/deployment.md) for the VPS prerequisites, credentials, DNS/TLS proxy configuration, backup and rollback instructions. Production uses `compose.prod.yml`, separate from the local `compose.yml`.

## Repository structure

- `backend/accounts`: users, authentication, profiles, and notifications.
- `backend/goals`: goals, tasks, the feed, likes, comments, and caching.
- `backend/ia`: insights, read-only tools, and streaming chat.
- `frontend/src`: pages, components, API clients, and frontend tests.
- `compose.yml`: local application, database, cache, and observability services.

API routes are under `/api/v1/`. The chat uses `POST /api/v1/chat/ia/stream` and sends newline-delimited JSON events (`application/x-ndjson`). `GET /api/v1/ia/models` lists free models that support tools. OpenRouter's free-tier limits can prevent AI requests, and tool support alone does not guarantee that a model can generate conversational text.

## Current limitations

The production stack needs an existing HTTPS edge proxy, DNS, and database secret on the VPS; repository changes alone do not provision those. CI exercises code tests and builds, while the VPS deployment script checks container health before marking a release. AI tests mock the provider and do not use OpenRouter quota. See [backend/README.md](backend/README.md) for performance data and commands, and [frontend/README.md](frontend/README.md) for more on the interface and design system.

Live on: https://metas.raulcamargo.com.br/
