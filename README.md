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
#    DB_READONLY_USER=nlq_ro    # SELECT-only user for the NLQ service
#    DB_READONLY_PASSWORD=...
#    NLQ_API_KEY=...            # key for the model provider (see NLQ service below)
#    NLQ_PROVIDER=openai_compatible  (or anthropic)
#    NLQ_BASE_URL=https://api.mistral.ai/v1
#    NLQ_MODEL=mistral-small-latest
#    NLQ_AS_OF=2026-10-11         (optional; the fictional "today", match the generator)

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

## Web UI (projects and what is tagged to them)

An Angular app in `web/` that shows projects and their milestones, deliverables and approvals, with create, edit and delete for each. It calls the existing `/nlq/projects` API and changes nothing in `src/`.

```bash
docker compose up -d --build      # API on http://localhost:3100
cd web && npm install && npm start   # UI on http://localhost:4200 (proxies /nlq to port 3100)
```

Users are managed at `/nlq/users` (list, create, edit, delete) and on the Users page. A comment is posted as a chosen user, and an approval's "requested by" is picked from the active users.

Comments can be added on the project, a milestone or a deliverable (`/nlq/projects/:id/comments`). The risk notebook reads the same rows, so a new comment shows up on its next run.

Notes: health is computed by the API, so the UI only shows it. Clearing a field in an edit form leaves the old value, because the API treats a missing field as "no change".

## Risk pipeline (Phases 1 to 3 on the database)

`python -m risk` runs the whole study on whatever is in the database, including projects you create through the API.
The notebook `notebooks/risk_from_database.ipynb` shows the same run with charts. See `docs/RISK_PIPELINE.md`.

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

## NLQ service (LLM tool calling)

`nlq/` is a Python FastAPI service. A question goes to a language model together with a set of typed, read-only tools. The model decides which tools to call, the service runs them against MySQL, and the model writes the answer from the results. This is approach 3 in the study (LLM tool calling). The intent-slot and fine-tuned approaches will be added next to it.

The model backend is chosen in `.env`, so providers can be swapped without code changes:

| Provider | `.env` |
| --- | --- |
| Mistral (default; free credits) | `NLQ_PROVIDER=openai_compatible`, `NLQ_BASE_URL=https://api.mistral.ai/v1`, `NLQ_MODEL=mistral-small-latest`, `NLQ_API_KEY=<key>` |
| Ollama on your machine | `NLQ_BASE_URL=http://host.docker.internal:11434/v1`, `NLQ_MODEL=<a tool-calling model you pulled>`, no key needed |
| Google Gemini (free tier) | `NLQ_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, `NLQ_MODEL=gemini-3.8-flash` (or `gemini-3.5-flash-lite`), `NLQ_API_KEY=<key from aistudio.google.com/apikey>` |
| Groq, OpenRouter | any OpenAI-compatible base URL, model name and key |
| Claude | `NLQ_PROVIDER=anthropic`, `NLQ_MODEL=claude-sonnet-5-5` (optional), `NLQ_API_KEY=<Anthropic key>` |

```bash
docker compose up -d --build mysql
docker compose run --rm readonly-user          # one time: creates the SELECT-only MySQL user
# put NLQ_API_KEY in .env, then:
docker compose up -d --build nlq
curl localhost:8100/health
curl -X POST localhost:8100/ask -H 'content-type: application/json' \
  -d '{"question": "Which healthy projects have falling comment sentiment?"}'
```

Open http://localhost:8100/ for a small chat page (answers rendered as formatted text, tool calls under a collapsible section). `POST /ask?format=text` returns just the answer as plain text, which reads better in Postman.

`POST /ask` returns the answer, every tool call it made (name, arguments, rows returned, milliseconds), token counts, iterations and latency. Every request is also appended to `data/logs/ask.jsonl` (git-ignored) so accuracy, latency and cost can be measured later.

Tools: `find_projects`, `count_projects`, `get_project`, `find_key_results`, `okr_rollup`, `list_overdue_items`, `search_comments`, `sentiment_trend`, `find_declining_sentiment`. They only run SELECTs through the read-only user, with row limits, a 5 second query timeout and a cap of 8 model round trips per question. Free-tier providers can return 429; the service retries with backoff.

Today's date inside the data is `NLQ_AS_OF` (default 2026-10-11), not the real date.

Comment sentiment currently comes from a lexicon model (VADER) as a placeholder. On the generated data it agrees with the intended sentiment label about 48% of the time, so early-warning detection is weak on purpose until the trained sentiment pipeline replaces it.

Tests: `docker compose run --rm --entrypoint python generator -m pytest generator -q` for the generator. For the NLQ service run `pip install -r nlq/requirements.txt -r generator/requirements.txt` and `python -m pytest nlq generator -q` (the NLQ tests build the generated dataset in SQLite).
