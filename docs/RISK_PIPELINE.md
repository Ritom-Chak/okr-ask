# Risk pipeline (Phases 1 to 3, database-driven)

The `risk/` package runs the whole study on whatever is in the MySQL database. Nothing is hard-coded or read from CSV
files, so projects, milestones, approvals and comments created through the API are picked up on the next run.

| Module | Role |
|---|---|
| `risk/db.py` | Connects using `.env` (read-only user first; `DATABASE_URL` overrides), loads every table, skips soft-deleted rows |
| `risk/tone.py` | Trains the comment-tone text model on the simulated study comments and applies it to database comments |
| `risk/panel.py` | **Phase 1.** Rebuilds one row per project per week from database dates; label = a milestone due in the next 4 weeks was achieved late or is still not achieved |
| `risk/study.py` | **Phase 2** (rules, project signs, comments only, combined; logistic and boosting; project-grouped cross-validation, repeated) and **Phase 3** (plain average, worst project, chance at least one fails, by initiative) |
| `risk/scoring.py` | Scores every in-progress project today and rolls it up to initiatives, with the signs that drive each score |
| `risk/pipeline.py` | `run()` ties it together; the CLI and the notebook both call it |

## Run it

```bash
docker compose up -d                       # database
python -m risk                             # reads .env, prints a summary, writes CSVs to data/risk-runs/latest
python -m risk --as-of 2026-10-11          # see the seeded demo as it was
python -m pytest risk/tests generator/tests
```

The notebook `notebooks/risk_from_database.ipynb` runs the same code and shows the tables and charts.
Install: `pip install -r generator/requirements.txt jupyter` in a virtualenv.

## Honest limits

- The weekly table is rebuilt from dates, so only signs with dates can be rebuilt. Progress and spending have no weekly
  history in the database; they are used only in today's scores.
- Phase 2 and 3 learn from the database's own history. The seeded demo has few late milestones, so differences between
  models are mostly within the error bars. The code refuses to run the study when there are fewer than 50 weeks or 10
  trouble weeks.
- Today's scores use a model trained on the simulated study data (`generator/study`), restricted to signs the database
  can supply. They rank projects; they are not exact probabilities.
- The `generator` and its CSV experiments stay: they provide the simulated training data and the controlled Phase 2 and 3
  results in `docs/results`.
