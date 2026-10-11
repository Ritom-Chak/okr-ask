# okr-ask

Dissertation project: natural-language querying over hierarchical OKR and project
data, with comment sentiment as an early-warning signal. The data model is a trimmed,
single-service copy of MyPrism's Enterprise Performance and Project services.

All data in this project is synthetic. No real MyPrism or customer data is used.

## Stack

NestJS 11, TypeORM 0.3, MySQL 8, TypeScript 5. Versions and code style match the
Enterprise Performance service (`@app/common` alias, Prettier single quotes and
trailing commas, relaxed null checks). A Python service for the ML parts
(sentiment, intent-slot, fine-tuning) will be added later next to this one.

## Run it

Everything runs in Docker: MySQL, the NestJS API (hot reload) and the data generator.

```bash
# 1. Create .env (git-ignored) with these variables, using your own passwords
#    NODE_ENV=development
#    PORT=3100
#    DB_HOST=localhost          # used when you run npm on the host; compose overrides it
#    DB_PORT=3307               # host port for MySQL; compose uses 3306 inside the network
#    DB_USERNAME=nlq
#    DB_PASSWORD=...
#    DB_ROOT_PASSWORD=...
#    DB_NAME=okr_ask
#    DB_SYNCHRONIZE=true        # local only: creates tables from the entities on start
#    DB_LOGGING=false

docker compose up -d --build          # mysql + api
docker compose ps                     # wait until both show "healthy"
curl http://localhost:3100/nlq/health # {"status":"ok","database":"up"}

docker compose run --rm generator --load   # fill the database with synthetic data
docker compose logs -f api                 # follow API logs
docker compose down                        # stop (data stays in the okr_ask_mysql_data volume)
docker compose down -v                     # stop and delete the database volume
```

The `api` service uses the `development` stage of the `Dockerfile` with the source bind-mounted, like the Enterprise Performance service. The `production` stage builds a slim image: `docker build --target production -t okr-ask-api .`

Without Docker for the API: start only MySQL (`docker compose up -d mysql`), then `npm install && npm run start:dev`.
To see the SQL without touching the database: `npm run db:schema`.

Other scripts: `npm run build`, `npm test`, `npm run lint`, `npm run typecheck`.

## Data model

```
OrgUnit (parent / child business functions)      User (belongs to an OrgUnit)

FocusArea -> Strategy -> Goal -> Objective -> KeyResult
                 \_______ Initiative ______/        (many-to-many with Strategy and KeyResult)
                              |
                           Project (many-to-many with Initiative)
                           |-- Milestone
                           |-- Deliverable (optionally under a Milestone)
                           |-- Approval
                           `-- ProjectStat (counters used by the health rules)

Comment            polymorphic: entityName + entityId (any entity above)
CommentSentiment   one row per comment: score, label, model
Assignee           polymorphic: user + entityName + entityId + role
```

Health labels are Healthy, Needs Attention and At Risk. The generator will compute
them with the same rules as MyPrism's project dashboard.

### Differences from MyPrism (kept deliberately small)

| MyPrism | Here | Why |
| --- | --- | --- |
| Separate microservices | One service | Keeps the dissertation about the NL layer, not messaging |
| Cross-service links through relation tables | Plain join tables (Initiative-Project) | Simple, typed joins for query generation |
| Per-entity `*User` tables and `Assignee` | One polymorphic `Assignee` with a role | Same "unassigned" meaning with less code |
| `ProjectStatus` entity with a category | `statusCategory` column on `Project` | The health rules read only the category |
| `MeasurementType` / `UnitOfMeasure` entities | Text columns on `KeyResult` | Not needed for the study |
| Approvals in the Action service | Small `Approval` table | Health rules only check for pending approvals |
| Users in another service, copied as strings | `User` table | Needed to generate 700-1000 users |
| Audit columns `createdBy` etc. | Only `createdAt`, `updatedAt`, `deletedAt` | Not needed |
| Auth, tenancy, messaging, telemetry | Left out | Not part of the research |

## Next steps

1. Synthetic data generator: org tree, users, goals down to key results, projects with
   milestones and deliverables, health computed by the real rules, comments with
   planted sentiment patterns (including the sentiment-before-Needs-Attention case).
2. Query layer and the evaluation question set.
3. The three question-answering approaches and the sentiment pipeline.

## Synthetic data generator

`generator/` is a Python package that builds a fictional organization (about 800 users, 40 org units, goals through key results, initiatives, 100 projects with milestones, deliverables, approvals and about 2,900 comments) and loads it into the MySQL database.

Project health is not typed in. The generator creates the rows, then computes health with the same rules as MyPrism (`generator/health.py`), so what is stored always agrees with the rows. Each tracked project follows a planted scenario, for example a comment-sentiment decline 14 to 35 days before health moves to Needs Attention, or an overdue item that appears with no warning. The answers are written to CSV files for evaluation.

```bash
docker compose run --rm generator                       # dry run, writes data/generated/*.csv
docker compose run --rm generator --load                # insert into MySQL (tables must be empty)
docker compose run --rm generator --load --truncate     # replace existing rows in these tables
docker compose run --rm --entrypoint python generator -m pytest generator -q   # 36 tests
```

Without Docker: `python -m venv .venv && source .venv/bin/activate && pip install -r generator/requirements.txt`, then `python -m generator ...` (set `DB_HOST=localhost` in `.env`).

The API must have started once with `DB_SYNCHRONIZE=true` so the tables exist. The loader reads the `DB_*` values from `.env` and reads table definitions from the database, so it never duplicates the schema. `--truncate` deletes all rows in the 18 tables it loads.

Options: `--seed`, `--users`, `--projects`, `--as-of` (the fictional "today", default 2026-10-11), `--out`.

Ground-truth files in `data/generated/` (git-ignored):

| File | Contents |
| --- | --- |
| `project_scenarios.csv` | Scenario per project, event date, sentiment decline start, lead days, resolution date |
| `health_timeline.csv` | Weekly computed health for every tracked project |
| `comment_truth.csv` | Intended sentiment score and label per comment |
