# Study dataset (generator/study)

Fake projects built from hidden causes. A model must work out trouble from the signs, not copy a rule.

## Run

    python -m generator.study --preset default --out data/study      # 1,500 projects
    python -m generator.study.evaluate --data data/study --split val  # rule baselines
    pytest generator/tests/test_study.py

Presets: `easy`, `default`, `hard`, `alt_generator` (different shapes and weights, for testing a
model trained on one version against another). Override with `--projects` and `--seed`.
Generated files go to data/study (git-ignored).

## How a project is made

1. Draw start date, length (12 to 40 weeks), team size, planned budget.
2. Draw hidden causes: team_stress, scope_creep, dependency_delay, budget_pressure. Each has a strength and a start week.
3. Decide if it goes wrong (from the causes plus noise), or from nowhere (a "surprise").
4. Trouble starts 14 to 35 days after the first cause starts (knob `delay_days`).
5. Each week, record only visible signs. Causes move the signs, with noise.
6. Healthy projects can carry causes that fade, or a short episode: these are false alarms.

## Files

| File | What it holds |
| --- | --- |
| project_outcome.csv | One row per project: dates, budget, final spend, went_wrong, late, over_budget, trouble_start_week/date, split |
| features_weekly.csv | One row per project per week (from week 4, before trouble): features and y_4w, split |
| comments.csv | Comment text, topic, intended and observed score, week, split. For training the sentiment model |
| hierarchy.csv | project to initiative to key result to objective. For the roll-up study |
| project_latent.csv | The hidden causes. Analysis only. Never use as a feature |
| run_info.json | Config and counts from the run |

## Labels

- went_wrong: finishes after the planned end date, or final spend is above planned budget.
- y_4w: trouble starts 1 to 4 weeks after this snapshot. Snapshots at or after the trouble start are dropped.
- Splits are by project: about 60 percent train, 20 percent validation, 20 percent test.

## Knobs (generator/study/defs.py)

signal_strength, noise, delay_days, surprise_rate, false_alarm_rate, sentiment_noise, variant.

## Known limits

- It is synthetic. Results show how methods behave when the causes work this way, not how real projects behave.
- sent_mean_4w uses a noisy score as a stand-in for a trained sentiment model (Phase 2).
- Only about 7 percent of snapshots are positive. Use precision, recall and lead time, not accuracy.
