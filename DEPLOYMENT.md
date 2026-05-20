# Deployment Guide

EvalForge is a standard containerized FastAPI + PostgreSQL application.
This guide covers deployment on Render and Railway — both provide managed PostgreSQL
and Docker-native deployments with free tiers suitable for portfolio/demo use.

---

## Prerequisites

- Docker image built and pushed (or deploy from source — both platforms support it)
- PostgreSQL 15+ instance (managed by the platform or self-provisioned)
- All environment variables from `.env.example` configured in the platform's dashboard

---

## Render

[Render](https://render.com) supports Docker-based web services with managed PostgreSQL.

### 1. Create a PostgreSQL instance

1. Render Dashboard → **New** → **PostgreSQL**
2. Choose name: `evalforge-db`, region closest to your users
3. Plan: Free (for portfolio) or Starter ($7/mo for production)
4. Note the **Internal Database URL** — you'll use its components for env vars

### 2. Create the Web Service

1. Render Dashboard → **New** → **Web Service**
2. Connect your GitHub repository
3. Configure:

| Setting            | Value                                |
|--------------------|--------------------------------------|
| Name               | `evalforge`                          |
| Region             | Same as your PostgreSQL instance     |
| Branch             | `main`                               |
| Runtime            | **Docker**                           |
| Dockerfile path    | `./Dockerfile`                       |
| Docker context     | `.`                                  |
| Instance type      | Free or Starter                      |

4. **Environment Variables** — set all of the following:

```
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=INFO

DB_HOST=<from Render Internal DB hostname>
DB_PORT=5432
DB_USER=<from Render DB user>
DB_PASSWORD=<from Render DB password>
DB_NAME=<from Render DB name>
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
```

> **Important:** Use the **Internal** hostname (not the external URL) so traffic stays within Render's private network.

5. **Start Command** — leave blank (Dockerfile CMD is used):
   ```
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
   ```

### 3. Run migrations

Render does not run migration commands automatically. Options:

**Option A — Pre-deploy command (recommended):**
In the Render service settings, set **Pre-Deploy Command**:
```
alembic upgrade head
```
Render runs this before each deployment and fails the deploy if migrations fail.

**Option B — One-time shell:**
Use Render's **Shell** tab on the service to run:
```bash
alembic upgrade head
```

### 4. Verify deployment

```bash
curl https://evalforge.onrender.com/api/v1/health
```

Expected:
```json
{"status": "ok", "version": "0.1.0", "environment": "production", "db_connected": true}
```

### Render — render.yaml (Infrastructure as Code)

Commit this to your repository for one-click deployment:

```yaml
# render.yaml
services:
  - type: web
    name: evalforge
    runtime: docker
    dockerfilePath: ./Dockerfile
    branch: main
    healthCheckPath: /api/v1/health
    envVars:
      - key: ENVIRONMENT
        value: production
      - key: DEBUG
        value: false
      - key: LOG_LEVEL
        value: INFO
      - key: DB_HOST
        fromDatabase:
          name: evalforge-db
          property: host
      - key: DB_PORT
        fromDatabase:
          name: evalforge-db
          property: port
      - key: DB_USER
        fromDatabase:
          name: evalforge-db
          property: user
      - key: DB_PASSWORD
        fromDatabase:
          name: evalforge-db
          property: password
      - key: DB_NAME
        fromDatabase:
          name: evalforge-db
          property: database

databases:
  - name: evalforge-db
    plan: free
```

---

## Railway

[Railway](https://railway.app) is a developer-friendly PaaS with first-class Docker support and one-click PostgreSQL provisioning.

### 1. Create a new project

1. Railway Dashboard → **New Project** → **Deploy from GitHub repo**
2. Select your `evalforge` repository
3. Railway detects the `Dockerfile` automatically

### 2. Add a PostgreSQL service

1. In your project → **New Service** → **Database** → **PostgreSQL**
2. Railway provisions a PostgreSQL instance and automatically injects `DATABASE_URL`

### 3. Configure environment variables

Railway Dashboard → your service → **Variables** tab:

```
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=INFO

# Use Railway's reference variables to link the DB:
DB_HOST=${{Postgres.PGHOST}}
DB_PORT=${{Postgres.PGPORT}}
DB_USER=${{Postgres.PGUSER}}
DB_PASSWORD=${{Postgres.PGPASSWORD}}
DB_NAME=${{Postgres.PGDATABASE}}
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
```

Railway's `${{ServiceName.VARIABLE}}` syntax creates a live reference — the value updates automatically if the DB credentials rotate.

### 4. Configure the start command

In the service **Settings** → **Deploy** section:

```
Start Command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
```

Railway provides `PORT` automatically. Alternatively, change the CMD to use it:

```
Start Command: uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log
```

### 5. Run migrations

Railway supports a **Deploy Hook** or a one-time command via the Railway CLI:

```bash
# Install CLI
npm install -g @railway/cli

# Login and link project
railway login
railway link

# Run migration against production DB
railway run alembic upgrade head
```

For automated migrations on deploy, add a `railway.toml`:

```toml
# railway.toml
[deploy]
startCommand = "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"
healthcheckPath = "/api/v1/health"
healthcheckTimeout = 30
```

### 6. Verify deployment

```bash
curl https://evalforge-production.up.railway.app/api/v1/health
```

---

## Production Checklist

Before considering any deployment production-ready:

- [ ] `ENVIRONMENT=production` is set
- [ ] `DEBUG=false` is set (the settings validator will reject `DEBUG=true` in production)
- [ ] `DB_PASSWORD` is a strong randomly generated value (not the default `evalforge`)
- [ ] All migrations have been applied (`alembic current` shows `head`)
- [ ] Health check endpoint returns `{"db_connected": true}`
- [ ] Application logs are being captured by the platform's log aggregator
- [ ] Resource limits are configured (CPU/memory) appropriate to expected load
- [ ] A database backup schedule is configured on the managed PostgreSQL service

## Scaling Considerations

EvalForge Phase 1 is stateless at the application layer — all state is in PostgreSQL. Horizontal scaling is straightforward:

- **Web workers:** Increase instance count or switch to a larger instance type
- **DB connections:** Tune `DB_POOL_SIZE` and `DB_MAX_OVERFLOW` to stay within PostgreSQL's `max_connections` limit (`POOL_SIZE * workers + MAX_OVERFLOW * workers < max_connections`)
- **Database:** Use the platform's managed PostgreSQL read replicas for read-heavy query patterns (e.g., run history listing)

For production workloads with large datasets or high evaluation frequency, Phase 2's background task queue is the correct next step — not horizontal API scaling.
