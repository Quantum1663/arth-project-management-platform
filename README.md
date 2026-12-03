# ARTH Project Management Platform

A lightweight Jira/Trello-style project management app built for the ARTH Full Stack Engineer assignment.

Users register, create projects, invite members, and manage tasks with search, filters, pagination and a drag-and-drop board.
Every permission check goes through a **centralized Policy-Based Access Control (PBAC) engine** whose rules live in a YAML file.

| Dashboard | Project (list view) |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Project](docs/screenshots/project-list.png) |
| **Board view (drag and drop)** | **Same project seen by a non-owner member** |
| ![Board](docs/screenshots/board.png) | ![Member view](docs/screenshots/member-view.png) |

---

## Quick start

```bash
git clone <this-repo-url>
cd arth-project-management-platform
docker compose up --build
```

| What | URL |
|---|---|
| Web app | http://localhost:3000 |
| API | http://localhost:8000/api |
| Swagger UI (interactive API docs) | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

No `.env` file is required: every variable has a working default for local use. To override them, copy `.env.example` to `.env`.

To try the permission rules, register two accounts (for example in a normal and a private browser window). Create a project with the first one and add the second as a member.

---

## Features

**Authentication**: register, login, logout, JWT-protected APIs, bcrypt password hashing, token validation and revocation.

**Projects**: create, list (search + pagination), view, update, delete; add and remove members by email.

**Tasks**: create, view, update, delete; search (title and description), filter by status, priority and assignee; sort; paginate. Fields: title, description, assignee, priority, status, due date, creator, timestamps.

**PBAC**: all 7 required policies, configured in `backend/app/authorization/policies.yaml` (bonus: configurable policies).

**Dashboard**: total, active and owned projects; total, completed, pending, in-progress and overdue tasks; completion rate; "assigned to me" list.

**UX**: responsive layout, client and server validation, loading spinners, empty states, error states with retry, toast feedback, inline status dropdown, and a **drag-and-drop Kanban board** (bonus).

**Engineering**: layered architecture, centralized exception handling, consistent response envelope, request logging, environment-based config, Alembic migrations, 36 automated tests, Docker Compose, and a **GitHub Actions CI pipeline** (bonus).

---

## Architecture

```
┌──────────────┐  /api/*   ┌──────────────────────────── FastAPI ─────────────────────────────┐   ┌────────────┐
│ React (Vite) │ ───────▶  │ Router ──▶ Service ──▶ authorize(user, action, resource) ──▶ ORM  │──▶│ PostgreSQL │
│ served by    │  JSON     │  (HTTP)    (business      │                                         │   └────────────┘
│ Nginx        │ ◀───────  │             logic)        ▼                                         │
└──────────────┘           │                    PBAC engine ◀── policies.yaml                    │
                           └──────────────────────────────────────────────────────────────────────┘
```

### Request flow (example: `DELETE /api/tasks/7`)

1. **Router** (`routers/tasks.py`): FastAPI validates the path, and the `CurrentUser` dependency verifies the JWT and loads the user.
2. **Service** (`services/task_service.py`): loads task 7 (404 if missing), then calls `authorize(user, "task:delete", task, db)`.
3. **PBAC engine** (`authorization/engine.py`): looks up `task:delete` in `policies.yaml`, which says `all_of: [task_status_is_todo, is_project_owner]`. It evaluates each named condition, and if either fails it raises `PermissionDeniedError`.
4. **Exception handler** (`core/exceptions.py`): turns that into `403 {"success": false, "error": {...}}`.
5. If allowed, the service deletes the row and the router returns `200 {"success": true, ...}`.

### Backend layout

```
backend/
├── app/
│   ├── main.py              # wiring only: middleware, handlers, routers
│   ├── core/                # config (env vars), security (JWT, bcrypt), deps, exceptions, logging
│   ├── database/            # engine, session-per-request, declarative Base, timestamp mixin
│   ├── models/              # SQLAlchemy tables: User, Project, ProjectMember, Task, RevokedToken
│   ├── schemas/             # Pydantic request/response models (validation lives here)
│   ├── routers/             # thin HTTP layer
│   ├── services/            # business logic (projects, tasks, auth, dashboard, pagination)
│   └── authorization/       # PBAC: policies.yaml, conditions.py, engine.py
├── alembic/                 # migrations
└── tests/                   # pytest suite
```

### Frontend layout

```
frontend/src/
├── pages/        # Login, Register, Dashboard, Projects, ProjectDetail, TaskDetail
├── components/   # UI kit, TaskForm, TaskViews (table + board), MembersPanel, ProtectedRoute
├── layouts/      # authenticated app shell, auth pages shell
├── context/      # AuthContext (current user), ToastContext
├── hooks/        # useFetch (loading/error/reload), useDebounce
├── services/     # api.js: one Axios instance + interceptors + endpoint functions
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

Services call `authorize()` once per action; they never contain `if user.id == project.owner_id` checks.

### The policies (`backend/app/authorization/policies.yaml`)

| Action | Rule | Assignment requirement |
|---|---|---|
| `project:view` | `is_project_member` | Users only see projects they are members of |
| `project:update` | `is_project_owner` | Only the owner updates |
| `project:delete` | `is_project_owner` | Only the owner deletes |
| `project:manage_members` | `is_project_owner` | *(assumption)* only the owner adds/removes members |
| `task:view` | `is_project_member` | *(assumption)* tasks inherit project visibility |
| `task:create` | `is_project_member` | Only members create tasks |
| `task:update` | `all_of: [is_project_member, any_of: [is_task_creator, is_task_assignee]]` | Creator **or** assignee |
| `task:delete` | `all_of: [task_status_is_todo, is_project_owner]` | Todo **and** project owner |
| `task:complete` | `all_of: [task_has_assignee, task_has_required_fields]` | Has assignee **and** required info |

Rules compose with `all_of` (AND), `any_of` (OR) and `not`. Conditions are small named functions in `conditions.py`. The fields required for completion are themselves configurable (`settings.task_required_fields_for_completion`).

**Safety properties**
- **Deny by default**: an action with no policy is refused.
- **Fail fast**: the YAML is validated at startup, so a typo such as `is_projct_owner` stops the app instead of silently allowing or denying.
- **One source of truth for the UI**: API responses include a `permissions` object (`can_update`, `can_delete`, ...) computed by the same engine, so the frontend never duplicates the rules.

**How completion works:** marking a task Completed is an update, so `task:update` must pass first. `task:complete` is then checked against the task **after** the requested changes. This means "assign + add due date + mark completed" works in one request, and a completed task cannot later have its assignee or description removed.

---

## Database design

```
users ───────────────┐ 1:N owns
  │                  ▼
  │             projects ───── 1:N ─────▶ tasks
  │                  ▲                     │  │
  └── N:M (project_members) ──┘            │  │
  ▲                                        │  │
  └──────── created_by (1:N) ──────────────┘  │
  └──────── assignee_id (1:N, nullable) ──────┘
```

| Table | Key points |
|---|---|
| `users` | unique, indexed `email`; only `password_hash` stored |
| `projects` | `owner_id → users` (`ON DELETE RESTRICT`) |
| `project_members` | join table; **unique (`project_id`, `user_id`)**; owner is also a member row |
| `tasks` | `project_id` (`CASCADE`), `created_by` (`RESTRICT`), `assignee_id` (nullable, `SET NULL`); status and priority stored as VARCHAR + CHECK constraint; composite index (`project_id`, `status`) |
| `revoked_tokens` | JWT IDs (`jti`) invalidated by logout, with expiry for cleanup |

Indexes exist only where queries need them: email lookup, membership lookups in both directions, tasks by project (+status), by assignee and by priority.

Migrations: `backend/alembic/versions/`. CI checks that the migration matches the models (`alembic check`) and can be applied and rolled back.

---

## API

Full interactive documentation is at **`/docs`** (Swagger). The OpenAPI spec is also committed at [`docs/openapi.json`](docs/openapi.json). Postman: *Import → File → `docs/openapi.json`*.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Get JWT access token |
| POST | `/api/auth/logout` | Revoke current token |
| GET | `/api/auth/me` | Current user |
| GET | `/api/users?search=` | Find users to add as members |
| GET / POST | `/api/projects` | List (`page`, `page_size`, `search`) / create |
| GET / PATCH / DELETE | `/api/projects/{id}` | Project detail / update / delete |
| GET / POST | `/api/projects/{id}/members` | List / add (`email` or `user_id`) |
| DELETE | `/api/projects/{id}/members/{user_id}` | Remove member |
| GET / POST | `/api/projects/{id}/tasks` | List (`search`, `status`, `priority`, `assignee_id`, `sort_by`, `order`, `page`, `page_size`) / create |
| GET / PATCH / DELETE | `/api/tasks/{id}` | Task detail / update / delete |
| GET | `/api/dashboard/stats` | Dashboard statistics |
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

**Status codes**: `200` OK · `201` created · `401` missing/invalid/expired/revoked token · `403` denied by a policy · `404` not found · `409` duplicate (email, membership) · `422` validation or business-rule error · `500` unexpected (logged, details hidden).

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
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `ENVIRONMENT` | `development` | Environment name |
| `POLICY_FILE` | `app/authorization/policies.yaml` | PBAC policy file |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `arth` / `arth` / `arth_pm` | Used by Docker Compose |
| `VITE_API_URL` (frontend) | `/api` | API base URL |

Examples: `.env.example` (Compose), `backend/.env.example`, `frontend/.env.example`.

---

## Running without Docker

**Backend** (Python 3.12+, PostgreSQL running locally)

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
npm run dev                                            # http://localhost:5173 (proxies /api to :8000)
```

## Tests

```bash
cd backend
pytest -v                                              # in-memory SQLite, about 3 seconds
TEST_DATABASE_URL=postgresql+psycopg://arth:arth@localhost:5432/arth_test pytest   # against Postgres
```

36 tests cover authentication, the PBAC engine itself (operators, deny-by-default, startup validation), every one of the required policies through the API, validation, search, filtering, pagination and dashboard numbers. CI runs them against PostgreSQL.

## CI/CD

`.github/workflows/ci.yml` runs on every push and pull request:
1. **Backend**: install, `ruff` lint, migration upgrade/check/downgrade, `pytest` on a Postgres service container.
2. **Frontend**: `npm ci`, lint, production build.
3. **Docker**: `docker compose build` (after both pass).

---

## Assumptions

- Any registered user can create projects. The creator becomes the **owner** and is stored as a member.
- Only the owner can add or remove members, and members are added by the email they registered with (no invite flow).
- The owner cannot be removed. When a member is removed, their tasks in that project become **unassigned** (an assignee must be a member).
- "All required task information" means **title, description, due date and assignee**. This is configurable in `policies.yaml`.
- Task updates also require current project membership, so a creator who has left the project cannot edit its tasks.
- The project owner is *not* automatically allowed to edit others' tasks; the policy only says creator or assignee.
- "Active project" means a project with at least one task that is not Completed.
- A due date cannot be in the past when a task is created; existing tasks may become overdue and are flagged.
- Non-members get `403` for a project or task. Missing resources get `404`.

## Trade-offs

| Decision | Why | Cost |
|---|---|---|
| **Named conditions + YAML rules** instead of a full policy language (OPA/Rego, Casbin) | Small, readable, testable; no extra service | Expressions like `resource.owner_id == user.id` aren't written in YAML; a new kind of check needs a small Python function |
| **Access token + DB denylist** for logout | Real server-side logout with stateless JWTs | One small indexed lookup per request; no refresh tokens yet, so users re-login after 60 minutes |
| **Token in `localStorage`** | Simple, works with any API client | Readable by JavaScript if XSS occurs; production would use httpOnly cookies + CSRF protection |
| **Sync SQLAlchemy** | Simpler code and debugging; fine at this scale | Async would handle more concurrent I/O per worker |
| **Integer IDs** | Simple, compact, fast joins | Sequential IDs are guessable (mitigated: every access is policy-checked) |
| **VARCHAR + CHECK for enums** | Adding a status is a simple migration | Slightly less strict than a native Postgres ENUM type |
| **List filtering in SQL** (`project:view` applied as a membership join) | One query instead of loading and checking every project | That rule is expressed in two places (policy + query); covered by tests |
| **Per-task `permissions` in responses** | UI shows exactly the allowed actions | A few extra lookups per task in a page (bounded by page size) |
| **Nginx proxies `/api`** | One origin for the browser, so no CORS issues in Docker | Nginx config to maintain |

## Possible improvements

Refresh tokens with rotation, httpOnly cookie auth, an activity/audit log, WebSocket live updates, Redis caching for dashboard stats, email notifications for assignments, file attachments, and a per-request cache for membership lookups in the policy engine.
