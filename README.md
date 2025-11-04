# PM Dashboard API (FastAPI + Postgres)

A minimal **Project Management / Profiles** backend to create, read, update and share projects and their documents.  
Built with **Python 3.10, FastAPI, SQLAlchemy (async, PostgreSQL)** and ready to run fully in **Docker**.

Main features:

- **Auth**: register and login; JWT (1-hour) for all protected operations  
- **Projects**: create, list (by membership), update, delete  
- **Members**: owner & participant roles, invite by login  
- **Documents**: upload/download/update/delete per project (local storage); per-project storage quota (optional)  
- **Migrations**: Alembic runs automatically on startup  
- **API Docs**: OpenAPI/Swagger at `/docs`

---

## Quick Start (Docker)

### 1) Create environment files

**`.env.db`** (Postgres container, used at first initialization of the volume):
```env
POSTGRES_USER=pmuser
POSTGRES_PASSWORD=pmsecret
POSTGRES_DB=pmdashboard
PGPORT=5432
```

**`.env.api`** (API container):
```env
APP_ENV=dev
SECRET_KEY=dev-secret-change-me
DATABASE_URL=postgresql+asyncpg://pmuser:pmsecret@db:5432/pmdashboard
FILE_STORAGE_DIR=/app/local_storage
# Optional storage quota per project (bytes). 0 = unlimited
MAX_PROJECT_BYTES=0
```

### 2) Bring the stack up

```bash
docker compose up --build
```

- Postgres will initialize with the credentials above.
- The API will wait for Postgres, apply Alembic migrations, then start on **http://127.0.0.1:8000**.
- Swagger UI: **http://127.0.0.1:8000/docs**

### 3) First smoke (curl)

Register → login → create a project:

```bash
# register
curl -s -X POST http://127.0.0.1:8000/auth \
  -H "Content-Type: application/json" \
  -d '{"login":"rafael","password":"Secret123!","repeat_password":"Secret123!","email":"rafael@example.com"}'

# login (JWT)
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/login \
  -H "Content-Type: application/json" \
  -d '{"login":"rafael","password":"Secret123!"}' | python -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

# create project
curl -s -X POST http://127.0.0.1:8000/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"PM MVP","description":"Initial project"}'
```

Upload & download a document:

```bash
PID=<project-id-from-previous-response>

# upload a file
curl -s -X POST "http://127.0.0.1:8000/project/$PID/documents" \
  -H "Authorization: Bearer $TOKEN" \
  -F "files=@README.md"

# list documents
curl -s "http://127.0.0.1:8000/project/$PID/documents" \
  -H "Authorization: Bearer $TOKEN"

# download the first document (replace DOCID)
curl -s -L "http://127.0.0.1:8000/document/<DOCID>" \
  -H "Authorization: Bearer $TOKEN" -o downloaded.bin
```

---

## Project Structure (high level)

```
.
├── app/
│   ├── api/               # FastAPI routers (auth, projects, documents, etc.)
│   ├── core/              # settings, security, utils
│   ├── db/                # models, base, session, CRUD
│   └── main.py            # FastAPI app factory & router includes
├── alembic/               # migrations
│   └── versions/          # generated revisions
├── docker/
│   ├── start-dev.sh       # compose dev entrypoint (alembic + uvicorn --reload)
│   └── start-prod.sh      # compose prod entrypoint (alembic + gunicorn)
├── tests/                 # pytest suite (auth, projects, documents)
├── Dockerfile             # multi-stage (dev/prod)
├── docker-compose.yml     # db + api (dev by default)
├── requirements.txt
├── .env.db
└── .env.api
```

---

## Running Tests

Interactive shell, then pytest:

```bash
docker compose exec api bash
pytest -q
```

Or one-shot:

```bash
docker compose run --rm api pytest -q
```

---

## Environment Variables (API)

- `APP_ENV` — environment name (`dev`/`test`/`prod`)
- `SECRET_KEY` — JWT signing key (change in prod)
- `DATABASE_URL` — SQLAlchemy async URL (e.g., `postgresql+asyncpg://user:pass@host:5432/db`)
- `FILE_STORAGE_DIR` — absolute path inside container to store files (default `/app/local_storage`)
- `MAX_PROJECT_BYTES` — per-project storage limit in bytes; `0` or unset = unlimited

---

## API Overview (selected)

- `POST /auth` — register (login/password[/email])
- `POST /login` — obtain JWT
- `GET /projects` — list projects for current user
- `POST /projects` — create a project (current user becomes owner)
- `PUT /project/{project_id}/info` — update name/description
- `DELETE /project/{project_id}` — delete (owner only)
- `POST /project/{project_id}/invite?user=<login>` — grant participant access
- `GET /project/{project_id}/documents` — list docs
- `POST /project/{project_id}/documents` — upload one or more files (`multipart/form-data`, field `files`)
- `GET /document/{document_id}` — download
- `PUT /document/{document_id}` — rename and/or replace file
- `DELETE /document/{document_id}` — delete (owner only)

> Full interactive docs at `/docs`.

---

## License

**MIT License** — Free to use, modify, and distribute.
