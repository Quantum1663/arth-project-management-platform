# Project Management Platform

[![CI](https://github.com/Quantum1663/arth-project-management-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Quantum1663/arth-project-management-platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Vite-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

A full-stack, Jira/Trello-style project management app for small teams, designed and built end to end by [SAMI (@Quantum1663)](https://github.com/Quantum1663).

Teams create projects, invite members, and manage tasks with search, filters, pagination and a drag-and-drop Kanban board, with every change showing up live for everyone on the project.
Under the hood, every permission check goes through a **Policy-Based Access Control (PBAC) engine** whose rules live in one YAML file, and the app ships with refresh-token rotation, an audit log, WebSocket live updates, file attachments, email notifications, background jobs, Redis caching, **74 automated tests** and a full CI pipeline.

### Highlights

- **Policy engine, not `if` statements**: access rules are composable YAML (`all_of` / `any_of` / `not`), validated at startup and deny-by-default. Adding a new resource type took one new condition and zero engine changes.
- **Real-time collaboration**: authenticated WebSockets push changes to every open page, and a member who is removed is disconnected instantly.
- **Production-minded auth**: short-lived JWTs, rotating refresh tokens with reuse detection, and server-side revocation on logout.
- **Tested and shipped**: unit, API and integration tests run against PostgreSQL and Redis in GitHub Actions, and the app is deployed on Render from a single `render.yaml`.

## Live demo

**App:** https://arth-pm-sami.onrender.com  
**API health:** https://arth-pm-sami-api.onrender.com/api/health

Deployed on Render's free tier from [`render.yaml`](render.yaml) (Docker backend, static frontend, managed PostgreSQL and Key Value/Redis). Register any email to try it.

> **Heads up:** the demo runs on Render's free tier, which puts idle instances to sleep, so the **first request can take about 50 seconds** while the backend wakes up. If you just want a quick look, the demo GIF below shows the main flow in under a minute. On the demo, emails are only logged (no SMTP server), and uploaded attachments are not kept across restarts (no persistent disk on the free tier).

### Demo GIF

<!--
  TODO: record a 30 to 60 second GIF and save it as docs/demo.gif, then replace this
  comment and the line below with:
  ![Demo: create a project, add a member, drag a task across the board and watch it update live](docs/demo.gif)
  Suggested flow: register, create a project, add a second user, create a task,
  drag it across the board in one window and watch it move in the other.
-->
_A short demo GIF is coming soon. Until then, the screenshots below show the main screens._

### Screenshots

| Dashboard | Project: tasks, members, live activity |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Project](docs/screenshots/project-list.png) |
| **Board view (drag and drop)** | **Task: attachments and history** |
| ![Board](docs/screenshots/board.png) | ![Task detail](docs/screenshots/task-detail.png) |

---

## Quick start

```bash
git clone https://github.com/Quantum1663/arth-project-management-platform.git
cd arth-project-management-platform
docker compose up --build
```

| What | URL |
|---|---|
| Web app | http://localhost:3000 |
| API | http://localhost:8000/api |
| Swagger UI (interactive API docs) | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| Email inbox (Mailpit, catches every email the app sends) | http://localhost:8025 |

No `.env` file is required: every variable has a working default for local use. To override them, copy `.env.example` to `.env`.

To try the permission rules and live updates, register two accounts in two browser windows (one normal, one private). Create a project with the first, add the second as a member, and open the project in both windows. Changes made in one appear instantly in the other.

---

## Features

### Core

- **Authentication**: register, login, logout, JWT-protected APIs, bcrypt password hashing, token validation and revocation.
- **Projects**: create, list (search and pagination), view, update and delete; add and remove members by email.
- **Tasks**: create, view, update and delete. Search title and description, filter by status, priority or assignee, sort and paginate. Fields: title, description, assignee, priority, status, due date, creator and timestamps.
- **Access control**: 12 composable policies covering projects, tasks and attachments, defined in `backend/app/authorization/policies.yaml`.
- **Dashboard**:
  - Projects: total, active and owned.
  - Tasks: total, completed, pending, in progress and overdue.
  - Completion rate, plus an "assigned to me" list.
- **UX**: responsive layout, client and server validation, loading spinners, empty states, error states with retry, toast feedback, and an inline status dropdown.
- **Engineering**: layered architecture, centralized exception handling, the same response shape everywhere, request logging, configuration from environment variables, Alembic migrations, Docker Compose and **74 automated tests**.

### Advanced

| Feature | What it does | Where |
|---|---|---|
| **Configurable PBAC engine** | Rules are YAML (`all_of` / `any_of` / `not`), validated at startup, deny by default | `app/authorization/` |
| **Drag-and-drop status** | Kanban board; moving a card changes its status, and the move is undone if a policy refuses it | `components/TaskViews.jsx` |
| **CI/CD** | GitHub Actions runs lint, migrations, tests on Postgres + Redis, the frontend build and the Docker build | `.github/workflows/ci.yml` |
| **Integration tests** | A full multi-user journey across every layer, run against Postgres in CI | `tests/integration/` |
| **Refresh tokens** | 15-minute access tokens plus 7-day refresh tokens. Every refresh replaces the token, and reusing an old one revokes all tokens from that sign-in. The client refreshes silently | `services/auth_service.py`, `services/api.js` |
| **Activity timeline + audit logging** | Append-only log of every change, stored with its old and new values and saved in the same transaction as the change. It also records sign-ins and failed logins, and it survives deletions | `models/activity_log.py`, `ActivityFeed.jsx` |
| **WebSockets** | Live project updates. The socket is authenticated and checked against the `project:view` policy, and removed members are disconnected immediately | `app/realtime/`, `hooks/useLiveProject.js` |
| **File attachments** | Upload, download and delete files on tasks, governed by new PBAC policies. Files are checked for size and type and stored under random names | `services/attachment_service.py`, `Attachments.jsx` |
| **Email notifications** | Emails when you're assigned a task, when a task you created is completed, and when you're added to a project | `app/notifications/` |
| **Background jobs** | Emails are sent in the background after the response goes out. An hourly scheduler sends due-date reminders and deletes expired tokens | `app/jobs/scheduler.py` |
| **Redis caching** | Dashboard stats are cached per user and cleared for every project member after each committed change. If Redis is down, the app keeps working without the cache | `app/core/cache.py` |

---

## Architecture

```
                      ┌───────────────────────────────── FastAPI ─────────────────────────────────┐
┌──────────────┐ /api │ Router ─▶ Service ─▶ authorize(user, action, resource) ─▶ SQLAlchemy ──────┼─▶ PostgreSQL
│ React (Vite) │─────▶│   │          │            ▲                                                │
│ served by    │◀─────│   │          │       PBAC engine ◀── policies.yaml                         │
│ Nginx        │  WS  │   │          ├─▶ activity.record()  (same transaction) ─▶ cache invalidation┼─▶ Redis
└──────────────┘◀═════│   │          │                                                             │
                      │   └─▶ BackgroundTasks ─▶ WebSocket broadcast · notification emails ─────────┼─▶ SMTP (Mailpit)
                      │  Scheduler (lifespan): due-date reminders · expired-token cleanup           │
                      └──────────────────────────────────────────────────────────────────────────────┘
```

**Containers** (`docker compose up`): `db` (PostgreSQL 16), `redis`, `backend` (FastAPI and the scheduler), `frontend` (Nginx serving React, and proxying `/api` and WebSockets to the backend), and `mailpit` (a development inbox).

### Request flow (example: `DELETE /api/tasks/7`)

1. **Router** (`routers/tasks.py`): FastAPI validates the path, and the `CurrentUser` dependency verifies the JWT and loads the user.
2. **Service** (`services/task_service.py`): loads task 7 (404 if missing), then calls `authorize(user, "task:delete", task, db)`.
3. **PBAC engine** (`authorization/engine.py`): looks up `task:delete` in `policies.yaml`, which says `all_of: [task_status_is_todo, is_project_owner]`. It evaluates each named condition, and if either fails it raises `PermissionDeniedError`.
4. **Exception handler** (`core/exceptions.py`): turns that into `403 {"success": false, "error": {...}}`.
5. If allowed, the service writes an audit entry, deletes the row and commits. The cache entries of every project member are then cleared.
6. The router queues a WebSocket event. After the `200` response is sent, every open page for that project refreshes.

### Backend layout

```
backend/
├── app/
│   ├── main.py              # wiring only: middleware, handlers, routers, scheduler lifespan
│   ├── core/                # config, security (JWT, bcrypt), deps, exceptions, logging, cache
│   ├── database/            # engine, session-per-request, declarative Base, timestamp mixin
│   ├── models/              # User, Project, ProjectMember, Task, Attachment, ActivityLog,
│   │                        #   RefreshToken, RevokedToken
│   ├── schemas/             # Pydantic request/response models (validation lives here)
│   ├── routers/             # thin HTTP + WebSocket layer
│   ├── services/            # business logic: auth, projects, tasks, attachments, activity, dashboard
│   ├── authorization/       # PBAC: policies.yaml, conditions.py, engine.py
│   ├── realtime/            # WebSocket connection manager
│   ├── notifications/       # SMTP sender + notification emails
│   └── jobs/                # scheduled background jobs
├── alembic/versions/        # 5 migrations
└── tests/                   # unit, API and integration tests
```

### Frontend layout

```
frontend/src/
├── pages/        # Login, Register, Dashboard, Projects, ProjectDetail, TaskDetail
├── components/   # UI kit, TaskForm, TaskViews (table + board), MembersPanel,
│                 #   ActivityFeed, Attachments, ProtectedRoute
├── layouts/      # authenticated app shell, auth pages shell
├── context/      # AuthContext (current user), ToastContext
├── hooks/        # useFetch, useDebounce, useLiveProject (WebSocket)
├── services/     # api.js: Axios instance, token refresh, endpoint functions
└── utils/        # error parsing, formatting
```

---

## Policy-Based Access Control

RBAC answers "what **role** does this user have?". PBAC answers "do the **attributes** of this user, this resource and this context satisfy the **policy** for this action?". Nothing in this codebase checks a role.

### The single entry point

```python
authorize(user, "task:update", task, db)   # raises 403 if denied
can(user, "task:update", task, db)         # True/False, used to tell the UI what to show
```

Services call `authorize()` once per action; they never contain `if user.id == project.owner_id` checks. The WebSocket endpoint uses the same engine.

### The policies (`backend/app/authorization/policies.yaml`)

| Action | Rule | Requirement |
|---|---|---|
| `project:view` | `is_project_member` | Users only see projects they are members of |
| `project:update` | `is_project_owner` | Only the owner updates |
| `project:delete` | `is_project_owner` | Only the owner deletes |
| `project:manage_members` | `is_project_owner` | only the owner adds/removes members |
| `task:view` | `is_project_member` | tasks inherit project visibility |
| `task:create` | `is_project_member` | Only members create tasks |
| `task:update` | `all_of: [is_project_member, any_of: [is_task_creator, is_task_assignee]]` | Creator **or** assignee |
| `task:delete` | `all_of: [task_status_is_todo, is_project_owner]` | Todo **and** project owner |
| `task:complete` | `all_of: [task_has_assignee, task_has_required_fields]` | Has assignee **and** required info |
| `attachment:create` | `is_project_member` | members attach files |
| `attachment:view` | `is_project_member` | members list/download files |
| `attachment:delete` | `all_of: [is_project_member, any_of: [is_attachment_uploader, is_project_owner]]` | uploader or owner |

Rules compose with `all_of` (AND), `any_of` (OR) and `not`. Conditions are small named functions in `conditions.py`. The fields required for completion are themselves configurable (`settings.task_required_fields_for_completion`). Adding the three attachment policies needed one new condition and **zero changes to the engine**.

**Safety properties**
- **Deny by default**: an action with no policy is refused.
- **Fail fast**: the YAML is validated at startup, so a typo such as `is_projct_owner` stops the app instead of silently allowing or denying.
- **One source of truth for the UI**: API responses include a `permissions` object (`can_update`, `can_delete`, `can_attach`, ...) computed by the same engine, so the frontend never duplicates the rules.
- **Live events can't leak data**: WebSocket messages carry only ids and a summary. Clients fetch details over REST, where every policy applies.

**How completion works:** marking a task Completed is an update, so `task:update` must pass first. `task:complete` is then checked against the task **after** the requested changes. This means "assign + add due date + mark completed" works in one request, and a completed task cannot later have its assignee or description removed.

---

## Authentication and tokens

| Token | Lifetime | Stored | Used for |
|---|---|---|---|
| Access (JWT, `type: access`) | 15 min | client | `Authorization: Bearer` on every request, and `?token=` on the WebSocket |
| Refresh (JWT, `type: refresh`) | 7 days | client; its `jti` is stored server-side | `POST /api/auth/refresh` only |

- **Rotation:** each refresh revokes the used token and issues a new pair in the same *family*.
- **Reuse detection:** presenting an already-used refresh token revokes the entire family (all tokens from that sign-in) and writes an audit entry.
- **Logout:** revokes the current access token (denylist) and the refresh family.
- The `type` claim stops a refresh token being used as an access token, and the reverse.
- **Client:** on a `401`, Axios makes **one** shared refresh call, replays the requests that failed, and signs out only if the refresh itself fails.

---

## Database design

```
users ───────────────┐ 1:N owns
  │                  ▼
  │             projects ───── 1:N ─────▶ tasks ───── 1:N ─────▶ attachments
  │                  ▲                     │  │
  └── N:M (project_members) ──┘            │  │
  ├──────── created_by (1:N) ──────────────┘  │
  ├──────── assignee_id (1:N, nullable) ──────┘
  ├──────── refresh_tokens (1:N)
  └──────── activity_logs (actor, nullable) ─── project_id (nullable, SET NULL)
```

| Table | Key points |
|---|---|
| `users` | unique, indexed `email`; only `password_hash` stored |
| `projects` | `owner_id → users` (`ON DELETE RESTRICT`) |
| `project_members` | join table; **unique (`project_id`, `user_id`)**; owner is also a member row |
| `tasks` | `project_id` (`CASCADE`), `created_by` (`RESTRICT`), `assignee_id` (nullable, `SET NULL`); status and priority stored as VARCHAR + CHECK constraint; composite index (`project_id`, `status`); `due_reminder_sent_at` for the reminder job |
| `attachments` | `task_id` (`CASCADE`), random unique `stored_name`, original filename, type and size as metadata |
| `activity_logs` | append-only; actor name and summary are copied in when the entry is written. `project_id` is `SET NULL` and `task_id` has no foreign key, so the history **outlives deletions**. Indexed on (`project_id`, `created_at`) and (`task_id`, `created_at`) |
| `refresh_tokens` | unique `jti`, indexed `family_id` for reuse detection, `revoked_at` |
| `revoked_tokens` | access-token denylist by `jti`; expired rows removed by the cleanup job |

Indexes exist only where queries need them. Migrations: `backend/alembic/versions/` (5 files). CI checks that they match the models (`alembic check`) and can be applied and rolled back.

---

## API

Full interactive documentation is at **`/docs`** (Swagger). The OpenAPI spec is also committed at [`docs/openapi.json`](docs/openapi.json). Postman: *Import → File → `docs/openapi.json`*.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Get access + refresh tokens |
| POST | `/api/auth/refresh` | Rotate: new token pair for a valid refresh token |
| POST | `/api/auth/logout` | Revoke the access token and refresh family |
| GET | `/api/auth/me` | Current user |
| GET | `/api/users?search=` | Find users to add as members |
| GET / POST | `/api/projects` | List (`page`, `page_size`, `search`) / create |
| GET / PATCH / DELETE | `/api/projects/{id}` | Project detail / update / delete |
| GET / POST | `/api/projects/{id}/members` | List / add (`email` or `user_id`) |
| DELETE | `/api/projects/{id}/members/{user_id}` | Remove member |
| GET / POST | `/api/projects/{id}/tasks` | List (`search`, `status`, `priority`, `assignee_id`, `sort_by`, `order`, `page`, `page_size`) / create |
| GET / PATCH / DELETE | `/api/tasks/{id}` | Task detail / update / delete |
| GET / POST | `/api/tasks/{id}/attachments` | List / upload (multipart `file`) |
| GET | `/api/attachments/{id}/download` | Download a file |
| DELETE | `/api/attachments/{id}` | Delete a file |
| GET | `/api/projects/{id}/activity` | Project activity timeline (paginated) |
| GET | `/api/tasks/{id}/activity` | Task history (paginated) |
| GET | `/api/activity/me` | Your own audit trail, including sign-ins |
| GET | `/api/dashboard/stats` | Dashboard statistics (`X-Cache: HIT/MISS`) |
| WS | `/api/ws/projects/{id}?token=` | Live project events |
| GET | `/api/health` | Health check |

**Response format**

```json
// success
{ "success": true, "message": "Task created", "data": { ... } }

// paginated
{ "success": true, "data": { "items": [...], "page": 1, "page_size": 10, "total": 42, "total_pages": 5 } }

// error
{ "success": false, "error": { "code": "FORBIDDEN", "message": "Only the project owner may update project details.",
                               "details": { "action": "project:update" } } }
```

**Status codes**: `200` OK · `201` created · `401` missing/invalid/expired/revoked token · `403` denied by a policy · `404` not found · `409` duplicate (email, membership) · `413` file too large · `415` file type not allowed · `422` validation or business-rule error · `500` unexpected (logged, details hidden).

**WebSocket close codes**: `4401` token invalid or expired (the client refreshes and reconnects) · `4403` not or no longer a member (the client stops retrying).

---

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://arth:arth@localhost:5432/arth_pm` | Database connection |
| `JWT_SECRET_KEY` | dev-only value | **Set a long random value in production** |
| `JWT_ALGORITHM` | `HS256` | Token signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `BCRYPT_ROUNDS` | `12` | Password hashing cost |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | Allowed browser origins |
| `LOG_LEVEL` / `ENVIRONMENT` | `INFO` / `development` | Logging verbosity / environment name |
| `POLICY_FILE` | `app/authorization/policies.yaml` | PBAC policy file |
| `UPLOAD_DIR` / `MAX_UPLOAD_MB` | `uploads` / `5` | Attachment storage folder (a Docker volume) / size limit |
| `ALLOWED_UPLOAD_EXTENSIONS` | `pdf,png,jpg,...,zip` | Attachment allow-list |
| `REDIS_URL` | empty (Compose: `redis://redis:6379/0`) | Cache; empty = no cache |
| `DASHBOARD_CACHE_SECONDS` | `300` | Cache safety-net expiry |
| `SMTP_HOST` / `SMTP_PORT` | empty (Compose: `mailpit` / `1025`) | Mail server; empty = emails are only logged |
| `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_TLS` | empty / empty / `false` | Mail server credentials |
| `EMAIL_FROM` / `APP_URL` | `ARTH Projects <no-reply@arth.local>` / `http://localhost:3000` | Sender address / base URL for links in emails |
| `JOBS_ENABLED` / `JOB_INTERVAL_MINUTES` | `true` / `60` | Scheduled jobs on/off and frequency |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `arth` / `arth` / `arth_pm` | Used by Docker Compose |
| `VITE_API_URL` (frontend) | `/api` | API base URL |

Examples: `.env.example` (Compose), `backend/.env.example`, `frontend/.env.example`.

---

## Running without Docker

**Backend** (Python 3.12+, PostgreSQL running locally; Redis and SMTP are optional)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                   # then edit DATABASE_URL / JWT_SECRET_KEY
alembic upgrade head
uvicorn app.main:app --reload                          # http://localhost:8000/docs
```

**Frontend** (Node 20+)

```bash
cd frontend
npm install
npm run dev                                            # http://localhost:5173 (proxies /api and WebSockets to :8000)
```

## Tests

```bash
cd backend
pytest -v                                              # in-memory SQLite, about 6 seconds
pytest -m integration                                  # only the end-to-end workflow tests
TEST_DATABASE_URL=postgresql+psycopg://arth:arth@localhost:5432/arth_test pytest   # against Postgres
```

**74 tests**:
- **Unit tests** of the PBAC engine: operators, deny by default, startup validation.
- **API tests**: every policy, auth and refresh-token rotation and reuse, validation, search, filters, pagination, dashboard, activity log, attachments (size, type and path-traversal checks), WebSockets (auth, live events, kicking removed members), notification emails, the scheduled jobs, and cache invalidation.
- **Integration test**: a full multi-user journey through every layer.

Some tests use real infrastructure: one delivers a real email through an SMTP server (`aiosmtpd`), and one runs against a real Redis server when available. CI runs the whole suite against PostgreSQL and Redis.

## CI/CD

`.github/workflows/ci.yml` runs on every push and pull request:
1. **Backend**: install, `ruff` lint, migration upgrade/check/downgrade, `pytest` with Postgres and Redis service containers.
2. **Frontend**: `npm ci`, lint, production build.
3. **Docker**: `docker compose build` (after both pass).

---

## Design decisions

- Any registered user can create projects. The creator becomes the **owner** and is stored as a member.
- Only the owner can add or remove members, and members are added by the email they registered with (no invite flow).
- The owner cannot be removed. When a member is removed, their tasks in that project become **unassigned** (an assignee must be a member), and their live connection is closed.
- "All required task information" means **title, description, due date and assignee**. This is configurable in `policies.yaml`.
- Task updates also require current project membership, so a creator who has left the project cannot edit its tasks.
- The project owner is *not* automatically allowed to edit others' tasks; the policy only says creator or assignee.
- Any project member may attach files to a task. Only the uploader or the project owner may delete them.
- "Active project" means a project with at least one task that is not Completed.
- A due date cannot be in the past when a task is created; existing tasks may become overdue and are flagged.
- Non-members get `403` for a project or task. Missing resources get `404`.
- Emails go to the person affected, never to the person who made the change.

## Trade-offs

| Decision | Why | Cost |
|---|---|---|
| **Named conditions + YAML rules** instead of a full policy language (OPA/Rego, Casbin) | Small, readable, testable; no extra service | Expressions like `resource.owner_id == user.id` aren't written in YAML; a new kind of check needs a small Python function |
| **Refresh tokens in a DB table + access-token denylist** | Real logout, rotation and theft detection while access tokens stay stateless | One small indexed lookup per request; tables grow (cleaned hourly by a job) |
| **Tokens in `localStorage`** | Simple, works with any API client and the WebSocket | Readable by JavaScript if XSS occurs; production would use httpOnly cookies + CSRF protection |
| **Activity log written in the same transaction** | A change and its audit entry are saved together or not at all | One extra INSERT per change |
| **In-process WebSocket manager** | No extra infrastructure; one backend container is enough here | With several backend instances, events need Redis pub/sub to reach every instance |
| **Events carry ids, clients refetch** | PBAC stays the only gate for data; events stay tiny | One extra REST call per event on each open page |
| **FastAPI `BackgroundTasks` + an in-process scheduler** | No broker or worker to run for this scale; email never slows a request | Tasks are lost if the process dies mid-job; multiple instances would each run the scheduler. Production: Celery/RQ with a broker and a single beat |
| **Files on a Docker volume** | Simple, fast, no cloud account needed | Not shared between servers; production would use object storage (S3) with signed URLs |
| **Cache only the dashboard, invalidate after commit** | The most expensive and most frequent read; never shows stale numbers | Invalidation needs member lookups on each change; other reads aren't cached |
| **Cache fails open** | Redis outage cannot take the app down | Database load rises while Redis is down |
| **Sync SQLAlchemy** | Simpler code and debugging; fine at this scale | Async would handle more concurrent I/O per worker |
| **Integer IDs** | Simple, compact, fast joins | Sequential IDs are guessable (mitigated: every access is policy-checked) |
| **VARCHAR + CHECK for enums** | Adding a status is a simple migration | Slightly less strict than a native Postgres ENUM type |
| **List filtering in SQL** (`project:view` applied as a membership join) | One query instead of loading and checking every project | That rule is expressed in two places (policy + query); covered by tests |
| **Per-task `permissions` in responses** | UI shows exactly the allowed actions | A few extra lookups per task in a page (bounded by page size) |
| **Nginx proxies `/api` and WebSockets** | One origin for the browser, so no CORS issues in Docker | Nginx config to maintain (upload size, upgrade headers) |

## Roadmap

httpOnly-cookie authentication, Redis pub/sub for WebSockets across several instances, Celery workers for jobs, S3 storage for attachments with virus scanning, per-user notification preferences, rate limiting on login, and a per-request cache for membership lookups in the policy engine.

## Author

Designed and built by **SAMI** ([@Quantum1663](https://github.com/Quantum1663)). Questions, feedback and ideas are welcome: open an issue or reach out on GitHub.
