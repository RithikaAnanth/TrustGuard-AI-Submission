# TrustGuard AI - Voice Agent Safety Monitor

TrustGuard AI is a locally runnable safety-monitoring application for voice-agent transcripts. It identifies sensitive PII, credential disclosures, unauthorized actions, unsupported guarantees, abusive or demeaning conduct, and violations of enabled custom policies. Each finding includes a policy, category, severity, confidence, explanation, evidence excerpt, and detection method.

## Problem Overview

AI voice agents can expose customer information, promise unsupported outcomes, perform restricted actions without authorization, or communicate disrespectfully. TrustGuard AI provides a database-backed audit pipeline so calls can be submitted, analysed, reviewed, retried, and searched by safety outcome.

## Key Features

- Submit individual or batched call transcripts.
- Run deterministic PII and rule-based analysis.
- Detect Privacy, Authorization, Accuracy, Professional Conduct, and Restricted Information findings.
- Create, enable, disable, and evaluate custom policies using supported deterministic rule matching.
- Classify findings as low, medium, high, or critical severity.
- Apply duplicate checks and finding-consolidation logic while preserving evidence excerpts.
- Review violations as confirmed, false positive, or needs review.
- Retry analysis while preserving review history and retaining historical findings.
- Filter calls by status, category, severity, and flagged state.
- Display dashboard totals, severity distribution, policy distribution, and recent calls.

## Technology Stack

- **Frontend:** React 18, Vite 6, Axios, Tailwind CSS, Recharts
- **Backend:** Python 3.11, FastAPI, Pydantic, SQLAlchemy
- **Database:** PostgreSQL 16 in Docker; isolated SQLite databases in tests
- **Detection:** Regex, speaker-aware turn parsing, contextual refusal handling, custom-rule matching
- **Infrastructure:** Docker and Docker Compose
- **Testing:** Pytest and pytest-asyncio

No external LLM, API key, or internet service is required by the implemented deterministic analysis.

## System Architecture

```mermaid
flowchart LR
    UI[React Frontend] -->|HTTP /api| API[FastAPI Backend]
    API --> Validate[Pydantic Validation]
    Validate --> Ingest[Transcript Service]
    Ingest --> Engine[Safety Engine]
    Engine --> PII[PII Detector]
    Engine --> Rules[Rule Engine]
    Engine --> Custom[Enabled Custom Policies]
    PII --> Consolidate[Duplicate Checks and Finding Consolidation]
    Rules --> Consolidate
    Custom --> Consolidate
    Consolidate --> DB[(PostgreSQL)]
    API --> Dashboard[Dashboard and Audit Queries]
    Dashboard --> DB
    DB --> API
    API --> UI
```

The React frontend communicates with the FastAPI backend through `/api`. Pydantic validates call and policy payloads. `transcript_service` persists calls and starts analysis. The safety engine loads enabled policies and combines PII, built-in rule, and custom-policy findings. SQLAlchemy stores calls, policies, violations, reviews, and audit logs. Consolidated violations are returned by call detail responses and displayed by the frontend.

## Architectural Execution Flow

1. A user submits a call ID, agent ID, optional duration, and transcript in the Calls & Upload page.
2. FastAPI validates the payload, rejects blank or overlong transcripts, and creates or returns the call record.
3. The safety engine loads all enabled policies.
4. The PII detector checks emails, phone numbers, payment cards, Aadhaar-like identifiers, and SSN-like identifiers.
5. The rule engine evaluates authorization context, guarantees and refusals, credential disclosure, and agent-role professional conduct.
6. The custom-policy evaluator deserializes policy rules and checks supported deterministic prohibitions against agent turns.
7. Findings are consolidated where existing application checks identify matching evidence, while independent policies or rule branches can still produce separate findings. Live TC09 credential evaluation has demonstrated that overlapping findings remain possible.
8. Violations are persisted against the matching policy and call. Reanalysis disables stale findings rather than deleting them.
9. The call response reports status, flagged state, active violations, and historical findings.
10. The frontend refreshes call lists and dashboard metrics from backend API responses.

## Project Directory Structure

```text
.
|-- docker-compose.yml       PostgreSQL, backend, and frontend services
|-- Dockerfile               Backend runtime image
|-- requirements.txt         Python dependencies
|-- pytest.ini               Pytest configuration
|-- sample_data/calls.json   Optional development sample calls
|-- scripts/
|   |-- benchmark.py         Direct deterministic-engine benchmark
|   `-- api_benchmark.py     HTTP and database benchmark
|-- benchmark_results/       Existing benchmark JSON and CSV outputs
|-- src/
|   |-- backend/
|   |   |-- api/routes.py
|   |   |-- config/settings.py
|   |   |-- database/base.py
|   |   |-- models/entities.py
|   |   |-- schemas/schemas.py
|   |   `-- services/
|   `-- frontend/
|       |-- src/App.jsx
|       |-- src/pages/       Dashboard, Calls, Policies
|       `-- src/services/api.js
`-- tests/
    |-- unit/
    |-- integration/
    `-- invariants/
```

## Setup and Installation

Prerequisites: Docker Desktop or Docker Engine with Docker Compose, and ports 5173 and 8000 available.

From the project root:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

Stop application containers without deleting the Compose volume:

```bash
docker compose down
```

The Compose file defines PostgreSQL, backend port 8000, and frontend port 5173. `DATABASE_URL` is configured internally for the backend service. `LOAD_SAMPLE_DATA=true` enables startup loading of `sample_data/calls.json`; test startup sets testing environment values and avoids sample loading.

### Local Backend and Frontend

```bash
py -m pip install -r requirements.txt
py -m uvicorn src.backend.main:app --reload --port 8000
```

For this local command, PostgreSQL must be available and `DATABASE_URL` must be set to a valid PostgreSQL connection before starting the backend. Without `DATABASE_URL`, the application uses the SQLite fallback from `src/backend/config/settings.py`. The fallback is suitable for local/test use but is not the Docker PostgreSQL configuration.

In a second terminal:

```bash
cd src/frontend
npm install
npm run dev
```

The Vite development server uses port 5173 and proxies `/api` to `http://localhost:8000` unless `VITE_API_TARGET` is set. Docker Compose sets `VITE_API_TARGET` to the backend service address.

## Application URLs

- Frontend: [http://localhost:5173](http://localhost:5173)
- Swagger: [http://localhost:8000/docs](http://localhost:8000/docs)
- Health: [http://localhost:8000/api/health](http://localhost:8000/api/health)

## API Overview

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Basic health status |
| POST | `/api/calls` | Submit and analyse one call |
| POST | `/api/calls/batch` | Submit up to 500 calls |
| GET | `/api/calls` | List calls; optional `limit` query parameter accepts 1–500 and defaults to 100 |
| GET | `/api/calls/{call_id}` | Retrieve call, findings, and review history |
| POST | `/api/calls/{call_id}/analyze` | Analyze an existing call |
| POST | `/api/calls/{call_id}/retry` | Reanalyse and deactivate stale findings |
| GET | `/api/policies` | List policies |
| POST | `/api/policies` | Create an enabled or disabled policy |
| PATCH | `/api/policies/{policy_id}` | Update or enable/disable a policy |
| POST | `/api/violations/{violation_id}/reviews` | Add an append-only review |
| GET | `/api/dashboard` | Dashboard totals and analytics |
| GET | `/api/audit` | Audit history; optional `call_id` filter, with up to 500 most-recent rows |

## Testing

Run from the project root:

```bash
py -m pytest tests -q --import-mode=importlib
```

The suite covers unit rule logic, API integration, invariants, transaction behavior, concurrency, authorization, PII, custom policies, duplicate calls, retries, review history, and dashboard state. Tests create temporary SQLite databases rather than using the Docker PostgreSQL database. SQLite tests do not verify PostgreSQL-specific `SELECT FOR UPDATE` row locking or provide a distributed-concurrency guarantee.

## Benchmarking

`scripts/benchmark.py` directly measures PII and rule-engine execution across short, medium, long, PII-heavy, and adversarial synthetic transcripts. `scripts/api_benchmark.py` measures HTTP call creation and persistence against a running application. Existing JSON and CSV files are under `benchmark_results/`.

The direct benchmark measures PII and rule-engine execution over synthetic transcripts. The API benchmark measures HTTP call creation and database persistence against a running application. Stored API result summaries and direct-workload measurements report zero failures in the covered rows. The measured values and synthetic workloads are environment-specific engineering observations, not production readiness or validation of capacity for 100,000 daily calls.

## Future Improvements

Potential improvements include an asynchronous analysis queue, bounded worker scaling, database connection tuning, longer-text batching, indexed audit queries, richer policy parsing, and evaluation datasets with precision/recall measurements. These are proposals; they are not implemented in the current application.
