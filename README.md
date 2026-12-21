# SahAI

A worker-facing postnatal triage prototype that separates account identity, patient lookup and encounter access. The local demo covers sign-in, role-specific dashboards and case workflows using synthetic records.

**Scope** • Research software for synthetic demonstrations only. No validated clinical model, patient records, live messaging integration or guideline corpus is bundled. A missing classifier returns HTTP 503 and no assessment. If SHAP cannot explain a prediction, the UI reports that the explanation is unavailable.

![Worker dashboard with synthetic encounters](docs/screens/worker-1280.png)

[Mobile worker screen](docs/screens/worker-390.png) · [Desktop supervisor screen](docs/screens/lead-1280.png) · [Mobile supervisor screen](docs/screens/lead-390.png)

The screenshots come from a browser test with 12 generated records. All risk categories in the test are fixtures. No classifier produced them.

## Run a private local demo

Use Python 3.12 and Node.js 22 or later. Run these commands from this folder in a fresh copy. The Python one-liner creates a new local signing key without printing it or overwriting an existing file.

```bash
python -m venv .venv
# Windows PowerShell activation is .\.venv\Scripts\Activate.ps1
source .venv/bin/activate
python -m pip install -r backend/requirements-core.txt
python -c "import secrets,pathlib; pathlib.Path('.env').open('x').write('AUTH_SECRET='+secrets.token_urlsafe(48)+'\\n')"
cd backend
python -m app.accounts reviewer --role ASHA --demo-cases
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Enter a fresh PIN privately when prompted. The command only creates example records in an empty patient table. In a second terminal from the project root, start the frontend.

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open the local address shown by Vite, normally http://localhost:5173. Choose ASHA, sign in as `reviewer`, select **Start encounter**, choose a synthetic record and begin. Demonstrate the permissions and sign-out flow. Interactive API documentation runs at http://127.0.0.1:8000/docs. Stop before submitting real health information.

## Architecture

```mermaid
flowchart LR
    UI[React and Vite] -->|JSON and bearer JWT| API[FastAPI]
    API --> Auth[Session and role checks]
    Auth --> DB[(SQLite)]
    API --> NFC[Record resolution]
    NFC --> DB
    API --> Risk[Optional risk classifier]
    API --> Chat[Local retrieval and optional Gemini]
```

| Code | Responsibility |
|---|---|
| [Login page](frontend/src/pages/Login.jsx) and [context](frontend/src/context/AuthContext.jsx) | Collect ID, PIN and role, hold the session in memory and clear it on expiry. |
| [Request helper](frontend/src/services/api.js) | Send a bearer header when supplied and notify the matching session about a 401. |
| [Authentication](backend/app/routes/auth.py) and [helpers](backend/app/utils/auth.py) | Check an Argon2id PIN hash, issue an expiring HS256 JWT and revoke a session. |
| [Dependencies](backend/app/deps.py) and [models](backend/app/models/database.py) | Require a live session, reload the active worker, apply role and ownership rules. |
| [NFC](backend/app/routes/nfc.py) and [system](backend/app/routes/system.py) | Enforce record assignment and check sync batches before writing. |

## API and session lifecycle

1. `POST /api/auth/login` accepts JSON with `user_id`, `pin` and an optional `role`. The server normalizes the ID and checks the role against the stored account. The local limiter accepts up to 12 attempts per client address in a 60-second window per process.
2. A successful login returns the signed token, expiry, worker ID, display name, role and operating flags. Claims contain the subject, role, expiry and session ID. Do not log the response. Refreshing the page loses the in-memory session.
3. The client sends `Authorization: Bearer <worker-jwt>` on protected calls. `GET /api/dashboard` filters field workers to their own open encounters. `POST /api/nfc/resolve` takes a separate record identifier. `POST /api/encounters` rechecks assignment. Supervisors can read cases. ASHA, ANM and ADMIN can create them.
4. `POST /api/auth/logout` deletes the current session and returns 204. A PIN reset revokes the worker's sessions. Offline logout clears the browser session but might leave the server session active until expiry. No automatic token refresh is provided.

| Response | Meaning |
|---|---|
| 401 | Missing, invalid, expired or revoked session, inactive account or incorrect login. |
| 403 | The selected role or record access is disallowed. |
| 422 | Request validation failed. Sign-in errors omit the submitted fields. |
| 429 | Too many sign-in attempts from this address. |
| 503 | The local risk model is unavailable. |

## Configuration and migration

The backend reads process variables and [the root environment file template](.env.example). `AUTH_SECRET` must be a high-entropy value of at least 32 characters. `AUTH_TOKEN_HOURS` defaults to one hour and accepts 1–24. `GEMINI_API_KEY` is optional and stays on the backend. Enabling it sends request content to an external provider and may incur costs. SMS simulation is on by default. No live delivery was verified.

Old PIN hashes and tokens are incompatible. Use a fresh demo database. For an authorized migration, back up the database, review and disable legacy demo accounts, rotate the signing key, then run `python -m app.accounts WORKER_ID --reset` from the backend for each verified account. This operation resets that PIN and revokes sessions. No migration was performed against the source data.

Before any deployment, review permissions, identity provisioning, privacy, clinical validation, secure transport, shared rate limits, and secret rotation. Treat model files as executable inputs. Only load trusted, compatible bundles. The original standalone classifier training experiment produced a different format and is excluded.

## Tests and demo evidence

From `backend`, run `python -m pytest -q`. From `frontend`, run `npm test` and `npm run build`. The local review passed 18 backend and 5 frontend tests. Chromium completed sign-in, dashboard access and logout at 390 and 1280 pixels. The model, audio hardware, external providers and clinical outcomes were not evaluated.

For an interview, show the dashboard for one synthetic worker, then show the automated test that rejects access to a different worker's encounter. The distinction between authentication and authorization is visible in both layers.

## Dashboard performance

For each refresh, [dashboard.py](backend/app/routes/dashboard.py) first limits open encounters to the current worker or the supervisory view. SQL window functions select the latest event, prediction and notification per visible encounter. This avoids loading a full event timeline for every card. A record with no event still appears with unknown freshness.

| Synthetic open encounters | Earlier SQL reads | Revised SQL reads |
|---:|---:|---:|
| 1 | 9 | 4 |
| 100 | 504 | 4 |

The count includes session, user, dashboard and usage reads for one authenticated GET. These counts were measured with SQLite. The number of records and the response size still affect elapsed time. The dashboard now searches and filters all returned cases, and the latest event time uses the maximum across visible records. A failed notification on a high-risk case stays in the pending count.

Run `python -m pytest -qs tests/test_dashboard.py` in the backend to reproduce the revised query counts. For browser checks, build the frontend, install Playwright in the backend virtual environment, run `python -m playwright install chromium`, then run `python -m checks.browser` from the backend. The check uses a temporary SQLite database and writes four new synthetic screenshots under `docs/screens/`. It covers search, risk filters, case details and logout for ASHA and supervisor accounts at two widths.

No new license is granted by this review.
