# Plan: rebuild the generator around hidden causes (Phase 1)

## Why

The current generator plants a sentiment drop 14 to 35 days before a rule-based health change.
Finding that drop later proves nothing, because we put it there. The new design must make a
model INFER trouble from noisy signs, with the real cause hidden.

Study assumption: MyPrism has no health feature. The existing rule-based health (generator/health.py)
stays in the repo because the nlq service uses it, but the study treats it as just one possible
baseline, not as ground truth.

## Core idea

1. Each project gets hidden causes. The models never see them.
2. The causes produce visible signs over time (weekly).
3. The causes also (probabilistically) produce the outcome: the project goes wrong.
4. We export the signs as features and the outcome as the label, split by project.

Hidden causes, each a value in [0, 1] with an onset week (some projects have none, some have several):
- team_stress: gloomier comments, more assignee changes, more overdue actions
- scope_creep: repeated end-date changes, extra deliverables and milestones added, slipping milestones
- dependency_delay: approvals stuck pending longer, milestones waiting on others
- budget_pressure: spend runs ahead of progress

## Definitions (fix these first, then write them into the code docstrings)

- Planned end date: the project's end date at its start.
- went_wrong (project outcome): the project finishes after its planned end date, OR its final
  spend is above its planned budget. Completed, on-time, within-budget projects are 0.
  Cancelled and on-hold projects are excluded from the prediction dataset (keep them in MySQL).
- trouble_start_date: for went_wrong projects, the first date the trouble becomes visible in the data
  (first milestone or deliverable overdue by more than 7 days, or spend above planned budget).
- Prediction horizon: 4 weeks.
- Weekly snapshot: for each tracked project and each week t while it is in progress and
  before trouble_start_date, one row of features computed ONLY from data on or before t.
- Snapshot label y_4w: 1 if trouble_start_date is in (t, t + 28 days], else 0.
  Snapshots on or after trouble_start_date are dropped (they would leak).
- Lead time (for evaluation): trouble_start_date minus the date of the first warning.

## Knobs (config + CLI flags, with named presets)

- signal_strength: how strongly causes move the signs (low / medium / high)
- noise: random variation in signs, including projects with strong signs that do not fail
- cause_to_trouble_delay: range in days between cause onset and trouble_start_date (default 14 to 35)
- surprise_rate: share of went_wrong projects with no visible cause at all
- false_alarm_rate: share of healthy projects that show strong signs anyway
- seed

Presets: `easy`, `default`, `hard`, plus `alt_generator` (different functional forms and
vocabulary, used later to test a model trained on one version against another).
Target label prevalence: 20 to 35 percent went_wrong (configurable).

## Outputs

Keep writing the MyPrism-shaped rows to MySQL exactly as today, so nlq still works.
Add these files under data/study/ (CSV, plus a schema note in docs/):
- project_latent.csv: project_id, each cause value, each cause onset date (ANALYSIS ONLY, never a feature)
- project_outcome.csv: project_id, planned_end_date, final_end_date, planned_budget, final_spend,
  went_wrong, trouble_start_date, split (train / val / test)
- features_weekly.csv: project_id, week_start, features..., y_4w, split
  Features, all computed from data up to week_start:
  overdue milestones, overdue deliverables, overdue actions (counts), pending approvals (count and
  oldest age in days), end-date changes in last 4 weeks, total schedule slip in days, budget burn
  ratio (spend divided by planned spend for progress so far), progress percent, assignee changes in
  last 4 weeks, comment count in last 4 weeks, mean comment sentiment in last 4 weeks (use the
  existing sentiment module for now), sentiment change over last 4 weeks
- hierarchy.csv: project_id, initiative_id, key_result_id, objective_id (for RQ2 later)
- Split by PROJECT (60/20/20, fixed by seed). A project is never in two splits.

## Order of work

1. Write the definitions above into a short module (generator/study_defs.py) with tests.
2. Add the latent-cause model: sample causes and onsets per project from the knobs.
3. Drive the signs from the causes: comments and sentiment, approvals, milestone and deliverable
   dates, end-date changes, assignee changes, spend. Reuse what exists in comments.py and projects.py.
4. Derive the outcome and trouble_start_date from the causes plus noise (not from health.py rules).
5. Export the study files. Check there is no leakage: a test must prove features at week t use
   only data up to t.
6. Add a baseline and evaluation harness in a new package study/:
   - rule baseline: warn if any overdue item or pending approval exists
   - metrics at the 4-week horizon: recall, false alarm rate, precision, mean lead time
   - run on the validation split and print a table
7. Document knobs and files in docs/GENERATOR.md.

## Acceptance checks

- Same seed gives identical output.
- Existing tests still pass. The nlq service still answers a basic question after a fresh load.
- went_wrong prevalence is inside the target range for the default preset.
- Cause-to-trouble delay matches the config (check the distribution).
- A test shows hard preset has weaker signs than easy preset.
- No latent-cause column appears in features_weekly.csv.
- The rule baseline's metrics come from a real run and are reported as preliminary.

## Out of scope for Phase 1

Training models (Phase 2), roll-up (Phase 3), the fine-tuned small model and the query-layer
comparison (Phase 4), real data.

## Status and changes made while building (Phase 1, first version)

Done: steps 1 to 7 of "Order of work", in a new package generator/study/ instead of editing projects.py.
Why: the study needs about 1,500 projects for training and testing, while the MySQL demo data has 100.
The MyPrism-shaped generator and the nlq service are untouched.

Changes from the plan above:
- Definitions and knobs live in generator/study/defs.py (not study_defs.py).
- The simulator is standalone (generator/study/simulate.py). It reuses generator/comments.py for comment text.
- Sentiment feature: sent_mean_4w and sent_delta_4w use a noisy score (intended tone plus noise, knob
  sentiment_noise) that stands in for an imperfect sentiment model. Phase 2 replaces it with a trained model
  scoring comments.csv.
- The evaluation harness has two rule baselines (rule_any and rule_strict).
- Spend and planned budget are simulated per project in project_outcome.csv only; MySQL rows have no spend column.

## Projects API (added Nov 2026)
REST CRUD for Projects, writing to the MySQL `project` table. Base URL `http://localhost:3100/nlq`.
- `GET /projects` (page, limit, q, status, statusCategory, health, orgUnitId), `GET /projects/:id`, `POST /projects`, `PUT /projects/:id` (partial update), `DELETE /projects/:id` (soft delete).
- `statusCategory` is derived from `status` if not sent; `orgUnitName` is filled from `orgUnitId`.
- `health` cannot be sent by the client. It is computed by rules, so new projects have `health = null` until a compute step exists.
- Postman collection: `docs/postman/okr-ask.postman_collection.json`.
- Child records of a project (each row carries `projectId`): `/projects/:projectId/milestones`, `/deliverables`, `/approvals`, each with `GET` (list), `GET /:id`, `POST`, `PUT /:id`, `DELETE /:id` (soft delete).
- A deliverable's `milestoneId` must be a milestone of the same project. Approvals get `decidedAt` set when they become Approved or Rejected.
- Project-to-project relations were considered and left out for now.

## Phase 2: prediction models (Nov 2026)
Code: generator/study/sentiment.py (text model), models.py (signal groups, models), experiment.py (runs everything).
Run: `python -m generator.study.experiment` (4 presets x 3 seeds, about 2 minutes). Output: docs/results/phase2_results.md and CSVs.
- Sentiment: TF-IDF + ridge regression trained on train comments only. Train comments are scored cross-fitted by project. It replaces the noisy stand-in score. Correlation with the true tone is about 0.90 to 0.96 (stand-in: 0.65 to 0.78). Comment text is template-generated, so this shows the pipeline works, not that real comments are this clean.
- Signal groups: structured (no comments), comments only, combined. Models: logistic regression, gradient boosting.
- Thresholds are set on val so false alarm rate equals the strict rule's. Everything is reported on test projects, mean over 3 seeds.
- What the results show (see the tables for numbers):
  - Both models beat the rules at the same false alarm rate. Default preset: recall about 0.38 vs 0.17, projects caught about 0.69 vs 0.44.
  - Comments alone are the weakest group (ROC-AUC 0.56 to 0.69).
  - Adding comments to structured signals helps clearly only in the easy preset (boosting 0.775 to 0.807). In default, hard and alt_generator the gain is within seed-to-seed noise.
  - Boosting is not better than logistic regression except in the easy preset.
  - Weaker signal (hard) lowers every model, as expected. Absolute AUCs are modest (0.67 to 0.81), so the claims should stay about relative differences between signal groups.
- Not done yet: calibration, feature importance, per-cause analysis, and a test on real MyPrism data.

## Risk pipeline moved onto the database (Nov 2026)

Phases 1 to 3 now also run on the database, not only on simulated CSV data. New package `risk/` (see
`docs/RISK_PIPELINE.md`), entry point `python -m risk`, notebook `notebooks/risk_from_database.ipynb`, tests in
`risk/tests`. The generator stays as the source of simulated training data. Phase 4 (plain-English queries) is not started.
