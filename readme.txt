# Scheduled Equipment Event Monitoring API

A Python backend service for simulating equipment event streams,
configuring event-code rules, scheduling machine monitoring, processing
events asynchronously, and querying matching events through a REST API.

**Stack:** Python, FastAPI, SQLAlchemy 2.x, PostgreSQL, Celery, Redis,
HTTPX, Pytest, Docker and Docker Compose.

> **Development status:** The current automated test suite has passed 35
> tests in the development environment. The Docker images have built
> successfully. Verify the complete Compose runtime on your machine with
> `docker compose ps` and `http://localhost:8000/health`.

------------------------------------------------------------------------

## Contents

-   [Features](#features)
-   [Prerequisites](#prerequisites)
-   [Quick start with Docker Compose](#quick-start-with-docker-compose)
-   [Local development setup](#local-development-setup)
-   [Environment configuration](#environment-configuration)
-   [Database initialization and
    migrations](#database-initialization-and-migrations)
-   [Try the API: end-to-end example](#try-the-api-end-to-end-example)
-   [API reference](#api-reference)
-   [Architecture](#architecture)
-   [Event processing and scheduling](#event-processing-and-scheduling)
-   [Data model and important design
    decisions](#data-model-and-important-design-decisions)
-   [Tests](#tests)
-   [Assumptions and known
    limitations](#assumptions-and-known-limitations)
-   [Future improvements](#future-improvements)
-   [AI assistance disclosure](#ai-assistance-disclosure)

------------------------------------------------------------------------

## Features

### Equipment simulator

-   Supports seeded machines `ETCH-001` and `ETCH-002`.
-   Generates a monotonically increasing cursor independently for each
    machine.
-   Generates UTC timestamps and event codes.
-   Creates immutable CSV snapshots containing events after a supplied
    cursor.
-   Returns at most 500 rows per snapshot.
-   Returns `204 No Content` when there are no new events.
-   Returns `404` for an unknown machine and validates that the cursor
    is non-negative.

CSV format:

``` csv
cursor,timestamp,event_code
1,2026-12-11T10:00:00+00:00,TEMP_HIGH
2,2026-12-11T10:00:03+00:00,NORMAL_OPERATION
```

The current generator produces approximately one event per machine every
3 seconds. Its configured event distribution is:

  Event code             Approximate probability
  -------------------- -------------------------
  `NORMAL_OPERATION`                         60%
  `TEMP_HIGH`                                15%
  `PRESSURE_LOW`                             15%
  `MOTOR_FAILURE`                             5%
  `SENSOR_ERROR`                              5%

### Event-code rules

-   Create, list and deactivate event-code rules.
-   Normalize codes by trimming whitespace and converting to uppercase.
-   Support `INFO`, `WARNING` and `CRITICAL` severity; default is
    `INFO`.
-   Reject duplicate active codes with `409 Conflict`.
-   Deactivation preserves historical processed events.
-   A deactivated code can be registered again.
-   Only active rules are used when processing new events.

### Scheduled monitoring tasks

-   Create tasks for a machine with timezone-aware `start_at` and
    `stop_at`.
-   Configure a positive `interval_minutes` value.
-   List and retrieve tasks.
-   Pause, resume and soft-delete tasks.
-   Preserve the last successfully processed cursor when paused/resumed.
-   Track execution history.
-   Use statuses `ACTIVE`, `PAUSED`, `COMPLETED` and `DELETED`.

### Asynchronous processing

-   Celery Beat checks for due work every 10 seconds.
-   Celery workers fetch simulator snapshots and process them
    asynchronously.
-   CSV content is validated before database persistence.
-   Only events matching active event-code rules are stored.
-   Severity is copied to the processed event at processing time.
-   Matching event inserts and cursor advancement occur in one
    transaction.
-   Failed processing does not advance the cursor.
-   A no-new-events response is recorded as `SKIPPED`.

### Event querying

Query processed events by machine, event code, severity and inclusive
time bounds, with pagination. Results are sorted by timestamp descending
and then event ID descending.

------------------------------------------------------------------------

## Prerequisites

For the recommended Docker setup:

-   Windows 10/11, macOS or Linux.
-   Docker Desktop with Docker Compose v2 (or Docker Engine and the
    Compose plugin).
-   Git, if cloning the repository.

For running services directly on your machine:

-   Python 3.12 (the Docker image uses Python 3.12).
-   PostgreSQL 16 or compatible.
-   Redis 7 or compatible.
-   PowerShell on Windows, or an equivalent terminal.

Check installations:

``` powershell
python --version
docker --version
docker compose version
```

------------------------------------------------------------------------

## Quick start with Docker Compose

Docker Compose is the easiest way to run the complete stack. Run all
commands from the repository root.

### 1. Configure environment

Copy the safe example file:

``` powershell
Copy-Item .env.example .env
```

The Compose configuration supplies container-specific connection URLs to
the services. The `.env` file is intended for local development; do not
commit real credentials.

### 2. Resolve old container-name conflicts (if applicable)

If you previously created standalone containers with these names, remove
them before starting Compose:

``` powershell
docker stop equipment-postgres
docker stop equipment-redis
docker rm equipment-postgres
docker rm equipment-redis
```

If a container does not exist, Docker may print an error for that
command; continue if no container with that name remains.

### 3. Build and start all services

``` powershell
docker compose up --build
```

To run in the background:

``` powershell
docker compose up --build -d
```

The Compose stack contains:

  Service       Responsibility
  ------------- --------------------------------------------------
  `api`         FastAPI application and simulator HTTP endpoints
  `db`          PostgreSQL database
  `redis`       Celery broker and result backend
  `worker`      Asynchronous event processing
  `beat`        Periodic discovery and dispatch of due tasks
  `generator`   Continuous simulator event generation

The API container currently initializes the database tables using
`python -m app.create_tables` before starting Uvicorn.

### 4. Verify the stack

``` powershell
docker compose ps
```

Check the health endpoint:

``` powershell
Invoke-RestMethod http://localhost:8000/health
```

Expected response:

``` json
{
  "status": "healthy"
}
```

Open the interactive API documentation at:

``` text
http://localhost:8000/docs
```

View logs:

``` powershell
docker compose logs -f api
docker compose logs -f worker
docker compose logs -f beat
docker compose logs -f generator
```

Stop the services:

``` powershell
docker compose down
```

To also delete persisted volumes and their data:

``` powershell
docker compose down -v
```

**Warning:** `docker compose down -v` deletes the Compose-managed
PostgreSQL and simulator-data volumes. Use it only when you intend to
reset the data.

------------------------------------------------------------------------

## Local development setup

Use this approach if you want to run FastAPI, the generator, Celery
worker and Beat in separate terminals.

### 1. Create and activate a virtual environment

Windows PowerShell:

``` powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If script execution is blocked in the current PowerShell session:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 2. Install Python dependencies

``` powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The dependency list should include:

``` text
fastapi
uvicorn[standard]
sqlalchemy>=2.0,<3.0
psycopg2-binary
celery[redis]
redis
pydantic-settings
python-dotenv
httpx
alembic
pytest
```

### 3. Start PostgreSQL and Redis

If you do not already have local PostgreSQL and Redis services, you can
run them in Docker:

``` powershell
docker run --name equipment-postgres `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=CHANGE_ME `
  -e POSTGRES_DB=equipment_monitor `
  -p 5432:5432 `
  -d postgres:16
```

``` powershell
docker run --name equipment-redis `
  -p 6379:6379 `
  -d redis:7-alpine
```

Use the same PostgreSQL password in your local `.env` connection string.
The password above is a placeholder: replace it with your own local
development password.

Check Redis:

``` powershell
docker exec equipment-redis redis-cli ping
```

Expected output:

``` text
PONG
```

### 4. Initialize and seed the database

Until the Alembic migration setup described below has been added,
initialize the schema with:

``` powershell
python -m app.create_tables
python -m app.seed
```

The seed command creates the simulator machine records, including
`ETCH-001` and `ETCH-002`.

### 5. Start the API

Terminal 1:

``` powershell
uvicorn app.main:app --reload
```

### 6. Start the simulator generator

Terminal 2:

``` powershell
python -m app.simulator.generator
```

Run exactly one generator instance for this setup.

### 7. Start the Celery worker

Terminal 3:

``` powershell
celery -A app.celery_app:celery_app worker --loglevel=info --pool=solo
```

The `solo` pool is suitable for local Windows development.

### 8. Start Celery Beat

Terminal 4:

``` powershell
celery -A app.celery_app:celery_app beat --loglevel=info
```

The API is available at `http://localhost:8000`, with Swagger UI at
`http://localhost:8000/docs`.

------------------------------------------------------------------------

## Environment configuration

Create `.env` from `.env.example`. The example must contain placeholders
only; never put real passwords, API keys or production credentials in a
committed example file.

### Safe `.env.example`

``` env
# PostgreSQL connection used by the local application
DATABASE_URL=postgresql+psycopg2://postgres:CHANGE_ME@localhost:5432/equipment_monitor

# Redis broker and Celery result backend
REDIS_URL=redis://localhost:6379/0

# Base URL used by the worker to call the simulator API
SIMULATOR_BASE_URL=http://localhost:8000
```

  -----------------------------------------------------------------------
  Variable                            Purpose
  ----------------------------------- -----------------------------------
  `DATABASE_URL`                      SQLAlchemy database connection URL

  `REDIS_URL`                         Redis connection URL used by Celery

  `SIMULATOR_BASE_URL`                Base URL used by the worker for
                                      simulator requests
  -----------------------------------------------------------------------

For Docker Compose, containers must use Compose service DNS names, not
`localhost`:

-   PostgreSQL: `db:5432`
-   Redis: `redis:6379`
-   FastAPI: `api:8000`

The current Compose file sets container-specific environment values. Its
example database credentials are for local development only; replace
them with environment-driven secrets before using the stack in a shared
or production environment.

------------------------------------------------------------------------

## Database initialization and migrations

### Current database initialization

The current implementation creates tables from SQLAlchemy metadata:

``` powershell
python -m app.create_tables
```

Seed the simulator machines:

``` powershell
python -m app.seed
```

The Docker API startup command currently runs
`python -m app.create_tables` before Uvicorn.

### Alembic migrations

Alembic is included in the Python dependencies, but the project has not
yet been confirmed to contain a completed Alembic migration environment.
Therefore, `alembic upgrade head` should **not** be treated as a working
command until the migration scaffold and first revision have been
created.

When setting up migrations for the first time:

``` powershell
alembic init migrations
```

Configure `migrations/env.py` to import the project's SQLAlchemy `Base`
and all model modules, and set `target_metadata = Base.metadata`.
Configure Alembic to read `DATABASE_URL` from the application settings
rather than committing a real database URL in `alembic.ini`.

Generate the initial migration:

``` powershell
alembic revision --autogenerate -m "initial schema"
```

Review the generated migration before applying it. Then apply
migrations:

``` powershell
alembic upgrade head
```

Useful commands after the migration environment exists:

``` powershell
# Show the current database revision
alembic current

# Show migration history
alembic history

# Generate a migration after changing SQLAlchemy models
alembic revision --autogenerate -m "describe schema change"

# Apply all pending migrations
alembic upgrade head

# Roll back one revision
alembic downgrade -1
```

After Alembic is configured and the initial migration has been tested,
replace the API startup `create_all()` command with
`alembic upgrade head`. Do not run `create_all()` and migrations as
competing schema-management mechanisms in the final deployment workflow.

------------------------------------------------------------------------

## Try the API: end-to-end example

The following walkthrough assumes the API, database, Redis, Celery
worker, Beat and generator are running. It uses PowerShell commands and
the seeded machine `ETCH-001`.

### 1. Check the API

``` powershell
Invoke-RestMethod http://localhost:8000/health
```

### 2. Register event codes

Register codes that the simulator may generate. For example:

``` powershell
$rules = @(
  @{ event_code = "TEMP_HIGH"; event_description = "Temperature is high"; severity = "WARNING" },
  @{ event_code = "PRESSURE_LOW"; event_description = "Pressure is low"; severity = "WARNING" },
  @{ event_code = "MOTOR_FAILURE"; event_description = "Motor failure detected"; severity = "CRITICAL" },
  @{ event_code = "SENSOR_ERROR"; event_description = "Sensor error detected"; severity = "INFO" }
)

foreach ($rule in $rules) {
  Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/v1/event-codes" `
    -ContentType "application/json" `
    -Body ($rule | ConvertTo-Json)
}
```

List active rules:

``` powershell
Invoke-RestMethod http://localhost:8000/v1/event-codes
```

`NORMAL_OPERATION` is intentionally not registered in this example, so
those simulator rows will be processed but not stored as matching
events.

### 3. Create a monitoring task

This example schedules a task to start shortly, so there is time to
submit the request before the first due run.

``` powershell
$start = (Get-Date).ToUniversalTime().AddSeconds(20).ToString("yyyy-MM-ddTHH:mm:ssZ")
$stop = (Get-Date).ToUniversalTime().AddMinutes(15).ToString("yyyy-MM-ddTHH:mm:ssZ")

$taskBody = @{
  machine_id = "ETCH-001"
  start_at = $start
  stop_at = $stop
  interval_minutes = 1
}

$task = Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8000/v1/tasks" `
  -ContentType "application/json" `
  -Body ($taskBody | ConvertTo-Json)

$task
```

Note the returned `task_id`.

### 4. Check task execution history

Replace `YOUR_TASK_ID` with the ID returned in the previous step:

``` powershell
$taskId = YOUR_TASK_ID

Invoke-RestMethod "http://localhost:8000/v1/tasks/$taskId/executions"
```

The first run becomes eligible at the configured start time. Beat polls
periodically, so the execution is not necessarily dispatched at the
exact second. Allow time for the Beat poll, worker processing and
simulator events to complete.

You can also retrieve the task:

``` powershell
Invoke-RestMethod "http://localhost:8000/v1/tasks/$taskId"
```

### 5. Query processed events

``` powershell
Invoke-RestMethod "http://localhost:8000/v1/events?machine_id=ETCH-001&page=1&page_size=20"
```

Filter by severity:

``` powershell
Invoke-RestMethod "http://localhost:8000/v1/events?machine_id=ETCH-001&severity=CRITICAL&page=1&page_size=20"
```

Filter by event code:

``` powershell
Invoke-RestMethod "http://localhost:8000/v1/events?event_code=TEMP_HIGH&page=1&page_size=20"
```

Because event codes are generated probabilistically, a particular code
may not appear in the first snapshot. Check the execution history and
try again after more generator events have been produced.

### 6. Pause and resume the task

``` powershell
Invoke-RestMethod `
  -Method Patch `
  -Uri "http://localhost:8000/v1/tasks/$taskId/pause"
```

Resume:

``` powershell
Invoke-RestMethod `
  -Method Patch `
  -Uri "http://localhost:8000/v1/tasks/$taskId/resume"
```

The task retains its last successfully processed cursor.

### 7. Try the simulator directly

Request a snapshot starting after cursor zero:

``` powershell
$downloadRequest = @{
  machine_id = "ETCH-001"
  last_processed_cursor = 0
}

$metadata = Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8000/v1/simulator/download" `
  -ContentType "application/json" `
  -Body ($downloadRequest | ConvertTo-Json)

$metadata
```

Download the CSV using the returned URL:

``` powershell
Invoke-WebRequest `
  -Uri "http://localhost:8000$($metadata.download_url)" `
  -OutFile ".\snapshot.csv"
```

Inspect it:

``` powershell
Get-Content .\snapshot.csv
```

The simulator returns `204 No Content` if there are no events after the
supplied cursor.

------------------------------------------------------------------------

## API reference

All application routes use `/v1`, except `/` and `/health`.

### Health

  Method   Endpoint    Purpose
  -------- ----------- -----------------------
  `GET`    `/`         Basic service message
  `GET`    `/health`   Health check

### Simulator

  -----------------------------------------------------------------------------------
  Method                  Endpoint                            Purpose
  ----------------------- ----------------------------------- -----------------------
  `POST`                  `/v1/simulator/download`            Request metadata for a
                                                              new CSV snapshot

  `GET`                   `/v1/simulator/files/{file_name}`   Download a generated
                                                              CSV snapshot
  -----------------------------------------------------------------------------------

Request:

``` json
{
  "machine_id": "ETCH-001",
  "last_processed_cursor": 0
}
```

A successful response contains `machine_id`, `file_name`,
`start_cursor`, `end_cursor` and `download_url`. Cursor ranges and
filenames are generated at runtime.

### Event-code rules

  Method     Endpoint                         Purpose
  ---------- -------------------------------- -------------------
  `POST`     `/v1/event-codes`                Register a rule
  `GET`      `/v1/event-codes`                List active rules
  `DELETE`   `/v1/event-codes/{event_code}`   Deactivate a rule

Request:

``` json
{
  "event_code": "TEMP_HIGH",
  "event_description": "Equipment temperature exceeded the expected range",
  "severity": "WARNING"
}
```

Allowed severities are `INFO`, `WARNING` and `CRITICAL`. Severity
defaults to `INFO`.

### Monitoring tasks

  ----------------------------------------------------------------------------------
  Method                  Endpoint                           Purpose
  ----------------------- ---------------------------------- -----------------------
  `POST`                  `/v1/tasks`                        Create a monitoring
                                                             task

  `GET`                   `/v1/tasks`                        List tasks

  `GET`                   `/v1/tasks/{task_id}`              Retrieve a task

  `PATCH`                 `/v1/tasks/{task_id}/pause`        Pause a task

  `PATCH`                 `/v1/tasks/{task_id}/resume`       Resume a task

  `DELETE`                `/v1/tasks/{task_id}`              Soft-delete a task

  `GET`                   `/v1/tasks/{task_id}/executions`   Retrieve execution
                                                             history
  ----------------------------------------------------------------------------------

Request:

``` json
{
  "machine_id": "ETCH-001",
  "start_at": "2026-12-12T08:00:00+05:30",
  "stop_at": "2026-12-12T18:00:00+05:30",
  "interval_minutes": 5
}
```

The timestamps must include timezone information, `stop_at` must be
later than `start_at`, and the interval must be positive.

### Processed events

  Method   Endpoint       Purpose
  -------- -------------- ---------------------------------
  `GET`    `/v1/events`   Query processed matching events

Query parameters:

  Parameter      Description
  -------------- -------------------------------------------------
  `machine_id`   Filter by machine
  `event_code`   Filter by event code; normalized to uppercase
  `severity`     Filter by `INFO`, `WARNING` or `CRITICAL`
  `start_time`   Inclusive, timezone-aware lower timestamp bound
  `end_time`     Inclusive, timezone-aware upper timestamp bound
  `page`         Page number; default `1`
  `page_size`    Page size; default `20`, maximum `100`

Example:

``` text
GET /v1/events?machine_id=ETCH-001&severity=WARNING&page=1&page_size=20
```

Response shape:

``` json
{
  "items": [
    {
      "event_id": 1,
      "machine_id": "ETCH-001",
      "cursor": 12,
      "timestamp": "2026-12-11T10:00:00+00:00",
      "event_code": "TEMP_HIGH",
      "severity": "WARNING"
    }
  ],
  "total_count": 1,
  "page": 1,
  "page_size": 20
}
```

The values above illustrate the response structure.

------------------------------------------------------------------------

## Architecture

``` text
                    REST clients
                         |
                         v
                  +--------------+
                  |   FastAPI    |
                  | REST +       |
                  | simulator    |
                  +------+-------+
                         |
                         v
                  +--------------+
                  |  PostgreSQL  |
                  | machines,    |
                  | source events|
                  | tasks, rules,|
                  | executions,  |
                  | processed    |
                  | events       |
                  +--------------+

  +--------------+       +--------------+
  |  Celery Beat |------>|    Redis     |
  | due-task     |       | task broker  |
  | polling      |       +------+-------+
  +--------------+              |
                                v
                         +--------------+
                         | Celery Worker|
                         | fetch, parse,|
                         | match, store |
                         +------+-------+
                                |
                                | HTTP request
                                v
                         +--------------+
                         | FastAPI      |
                         | simulator    |
                         +--------------+
                                ^
                                |
                         +--------------+
                         | Generator    |
                         | source events|
                         +--------------+
```

### Main responsibilities

-   **Routers:** HTTP endpoints, request parsing and HTTP status codes.
-   **Schemas:** Pydantic input validation and response shapes.
-   **Models:** SQLAlchemy database table definitions.
-   **Services:** Business rules and database operations.
-   **Workers:** Scheduled dispatch and asynchronous event processing.
-   **Simulator generator:** Continuously inserts simulated source
    events.
-   **Celery Beat:** Periodically triggers due-task discovery.
-   **Redis:** Carries asynchronous Celery messages.
-   **PostgreSQL:** Persists machines, simulator events, rules, tasks,
    executions and processed events.

### Important design decisions

1.  **Per-machine cursor:** Cursors increase independently for each
    machine. Each monitoring task remembers its own last successfully
    processed cursor.
2.  **Immutable snapshots:** Every simulator download creates a separate
    CSV snapshot. A later download does not rewrite an earlier snapshot.
3.  **500-row limit:** A snapshot contains at most 500 events, allowing
    large event streams to be processed in batches.
4.  **Rule evaluation at processing time:** Only currently active
    event-code rules match. Severity is copied onto the stored event so
    later rule changes do not rewrite history.
5.  **Noise handling:** Unregistered codes are not stored as processed
    events, but they are still considered consumed when the cursor
    advances successfully.
6.  **No backfill:** Adding a rule later does not retroactively store
    events that the task cursor has already passed.
7.  **Atomic cursor advancement:** Matching event inserts and cursor
    advancement share one database transaction. If persistence fails,
    the transaction rolls back and the cursor does not move forward.
8.  **Idempotency protection:** A unique constraint on
    `(machine_id, cursor)` prevents the same machine event from being
    stored more than once.
9.  **Soft deletion:** Tasks and event-code rules are deactivated rather
    than physically deleted, preserving history.
10. **UTC and aware timestamps:** Scheduling and time-filter inputs
    require timezone-aware values; timestamps are handled in UTC by the
    application.
11. **Separate API and worker responsibilities:** The API accepts
    requests while Celery workers perform event processing outside the
    request-response cycle.
12. **Test isolation:** Automated tests use an in-memory SQLite database
    and mocked HTTP calls, avoiding a dependency on a live Redis service
    for normal test runs.

------------------------------------------------------------------------

## Event processing and scheduling

### Event processing lifecycle

1.  The generator writes source events and increments the relevant
    machine cursor.
2.  Celery Beat checks for monitoring tasks whose next scheduled time is
    due.
3.  The scheduler dispatches the task ID to Celery.
4.  The worker loads the task and its last successfully processed
    cursor.
5.  The worker requests simulator snapshot metadata.
6.  If the simulator responds with `204`, the execution is recorded as
    `SKIPPED`.
7.  Otherwise, the worker downloads and validates the CSV.
8.  The worker loads active event-code rules and matches event codes.
9.  Matching events are inserted with the severity active at that time.
10. The inserts, task cursor update and successful execution outcome are
    committed transactionally.
11. On failure, the transaction is rolled back, the cursor remains
    unchanged, and the execution is marked `FAILED`.

### Scheduling behaviour

-   Beat checks every 10 seconds.
-   Cadence is anchored to `start_at`; for example, a five-minute
    interval starting at 08:00 has slots at 08:00, 08:05, 08:10, etc.
-   A task must not start a new run at or after `stop_at`.
-   Paused tasks are not dispatched.
-   Resuming preserves the cursor and makes the task eligible according
    to the resume logic.
-   A task that reaches its stop boundary becomes `COMPLETED`.
-   An execution already in progress may finish after the stop boundary.
-   Dispatch is periodic, not millisecond-exact. Under normal idle
    Compose conditions, the intended dispatch delay is within
    approximately 30 seconds of a due time.

------------------------------------------------------------------------

## Data model

  Model              Responsibility
  ------------------ ---------------------------------------------------
  `Machine`          Registered machine and latest generated cursor
  `SimulatorEvent`   Source events created by the simulator
  `EventCode`        Event-code rule, severity and active state
  `Task`             Monitoring schedule, status and processing cursor
  `Execution`        Processing attempt history and outcome
  `ProcessedEvent`   Matching event retained for querying

Important database constraints and indexes include:

-   Unique machine ID.
-   Unique `(machine_id, cursor)` for simulator source events.
-   Unique `(machine_id, cursor)` for processed events.
-   Partial unique index for active event-code rules.
-   Indexes supporting due-task lookup, execution history and event
    filtering.

------------------------------------------------------------------------

## Tests

Run the suite from the project root:

``` powershell
python -m pytest -v
```

Current development result: **35 tests passed**.

  -----------------------------------------------------------------------
  Test module                         Coverage
  ----------------------------------- -----------------------------------
  `test_simulator.py`                 Unknown machine, negative cursor,
                                      no-new-event response, metadata
                                      range, incremental download and
                                      500-row batches

  `test_event_codes.py`               Creation, normalization, duplicate
                                      active rule, listing, deactivation
                                      and re-registration

  `test_tasks.py`                     Creation, timezone and interval
                                      validation, pause, resume and soft
                                      delete

  `test_scheduler.py`                 Cadence, due dispatch, paused-task
                                      handling and stop boundary

  `test_worker.py`                    Successful processing, cursor
                                      advancement, no-new-event handling,
                                      invalid CSV, missing task and
                                      unregistered codes

  `test_events.py`                    Listing, filters,
                                      ordering/pagination validation and
                                      invalid time range
  -----------------------------------------------------------------------

Run individual modules:

``` powershell
python -m pytest tests/test_simulator.py -v
python -m pytest tests/test_worker.py -v
```

The tests use an isolated in-memory SQLite database and mocked simulator
HTTP responses. They do not require a running Redis instance for normal
test execution.

------------------------------------------------------------------------

## Assumptions and known limitations

-   The simulator is a local event generator, not a connection to
    physical equipment.
-   The generator produces approximately one event per machine every
    three seconds using the configured distribution.
-   Only one generator instance should run. Multiple instances could
    produce unintended duplicate generation activity.
-   The simulator returns at most 500 rows per snapshot. A task may need
    multiple scheduled executions to catch up with a large backlog.
-   The 10-second Beat interval means scheduled work can start after its
    nominal due time.
-   Event-code matching uses rules active when the worker processes the
    snapshot, not when the source event was generated.
-   Unregistered events are skipped for storage but included in the
    successfully processed cursor range.
-   There is no backfill when a rule is registered after the cursor has
    passed an event.
-   A no-new-events simulator response is represented by a `SKIPPED`
    execution.
-   The current database bootstrap uses SQLAlchemy `create_all()`.
    Alembic is listed as a dependency, but the migration environment and
    initial revision still need to be created and verified before
    `alembic upgrade head` can be used.
-   The current implementation should be treated as an
    assignment/development service, not a production-hardened
    deployment.
-   Authentication, authorization, TLS termination, secrets management
    and production observability are outside the current implementation.

------------------------------------------------------------------------

## Future improvements

1.  Complete Alembic setup, generate and review an initial migration,
    and use migrations during application startup/deployment.
2.  Add database-backed task claiming or locking to prevent duplicate
    dispatch and overlapping executions when multiple workers or Beat
    instances run.
3.  Refine retry handling so only transient network and server errors
    are retried; malformed CSV and invalid metadata should fail without
    repeated retries.
4.  Add crash recovery for executions left in `RUNNING` after worker
    termination.
5.  Add stronger concurrent-worker tests and database-specific
    integration tests using PostgreSQL.
6.  Make generator singleton enforcement explicit.
7.  Add structured logs, metrics, tracing and operational alerts.
8.  Add authentication and authorization if the API is exposed beyond a
    trusted local environment.
9.  Move all Compose credentials to environment variables or a secrets
    manager before shared or production use.
10. Add API-level integration tests that exercise the complete Compose
    stack.

------------------------------------------------------------------------

## AI assistance disclosure

I used AI assistance sparingly and only as a practical productivity aid.
It helped me clarify a few backend concepts, troubleshoot specific
errors, and improve parts of the project documentation and translate my 
node js backend knowledge to this python project. I did not use it
to replace my understanding of the implementation. 

I reviewed the suggestions, adapted the relevant parts to the project,
and ran the test suite to check the behaviour. The implementation,
integration of the components, and final decisions were reviewed by me.
I remain responsible for the code and for explaining how the application
works.
