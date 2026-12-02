# Risk pipeline (Phases 1 to 3, database-driven)

The `risk/` package runs the whole study on whatever is in the MySQL database. Nothing is hard-coded or read from CSV
files, so projects, milestones, approvals and comments created through the API are picked up on the next run.

| Module | Role |
|---|---|
| `risk/db.py` | Connects using `.env` (read-only user first; `DATABASE_URL` overrides), loads every table, skips soft-deleted rows |
| `risk/tone.py` | Trains the comment-tone text model on the simulated study comments and applies it to database comments |
| `risk/panel.py` | **Phase 1.** Rebuilds one row per project per week from database dates; label = a milestone due in the next 4 weeks was achieved late or is still not achieved |
| `risk/hierarchy.py` | **Phase 3 up the hierarchy**: groups projects by initiative, key result and objective; compares the three roll-ups at each level; paired bootstrap over groups with Holm adjustment |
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

## Hardening (what the pipeline guards against)

| Risk | What happens |
|---|---|
| Dirty rows (missing or backwards dates, orphan milestones or approvals, duplicate projects or links, links to deleted rows) | `risk/checks.py` reports each with a count and what is done about it, and the run continues. The report is printed, saved as `data_quality.csv` and shown in the notebook |
| Timezone-aware dates | Converted to plain dates, so comparisons never fail |
| Information from the future | Each week's signs use only data dated on or before that week (tested by adding later events and checking nothing changes) |
| Too little history | Phases 2 and 3 are skipped with a clear note (needs 50 weeks, 10 trouble weeks and 5 projects with trouble), while today's scores still run |
| No comments yet | Comment-based models are skipped with a note instead of reporting meaningless numbers |
| Few projects | The number of test groups shrinks to fit |
| Values beyond the simulated training range | Scores still show, but `signs_outside_training_range` names the signs |
| Speed | The weekly table is built in bulk per project: 1,000 projects in seconds |
| Same data, different answer | Fixed seeds; two runs give identical tables (tested) |
| Accidental writes | The pipeline only reads, uses the read-only database user first, and a test fails if write statements appear in its code |
| Bad settings or `.env` | Settings are validated; the CLI prints a plain message for a missing setting, an unreachable database or a missing table |

What is **not** tested here: a live MySQL server (the tests use SQLite and in-memory data), so run `python -m risk` once against
your Docker database after any schema change.


## Phase 3 up the hierarchy and the significance test

- Levels: initiative, key result, objective. A group's projects are the distinct projects linked to it (key results and
  objectives reach projects through their initiatives). A project is counted once inside a group and in every group it belongs to.
- A group has trouble in a week when at least one of its projects does; groups need 2 or more projects that week.
- Methods at each level: plain average, worst project, chance at least one fails.
- Test: for "worst project vs plain average" and "chance at least one fails vs plain average" at each level, the
  difference in ROC-AUC with a 95% interval from a paired bootstrap that resamples whole groups (their weeks are not
  independent), p-value, then Holm adjustment across all comparisons. Setting `bootstrap` (default 1000, minimum 100).
- Outputs: `phase3_levels.csv`, `phase3_tests.csv`, `key_result_scores.csv`, `objective_scores.csv`, and a section in `summary.md`.
- Missing key result or objective tables are skipped with a note. The Phase 2 model comparison still has no significance test.
