"""Phase 2 experiment (RQ1): which signals predict trouble within 4 weeks?

python -m generator.study.experiment --presets easy default hard alt_generator --seeds 42 43 44

For every preset and seed it generates a dataset, trains the sentiment model, trains each model on each
signal group using TRAIN projects, and reports on TEST projects. Alert thresholds are set on VAL projects.

Fair comparison with the rule baseline: each model's threshold is chosen on val so that its false alarm
rate equals the strict rule's false alarm rate on val. Then precision, recall and lead time are directly
comparable. ROC-AUC and PR-AUC need no threshold.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from .defs import preset
from .evaluate import BASELINES, evaluate, read_csv
from .export import generate
from .models import MODEL_KINDS, SIGNAL_GROUPS, labels, make_model, matrix
from .sentiment import score_comments, sentiment_features

STRICT = 'rule_strict (overdue milestone or deliverable, or approval over 7 days)'
NUMERIC = ('roc_auc', 'pr_auc', 'precision', 'recall', 'false_alarm_rate', 'projects_caught', 'mean_lead_weeks')


def load_run(data_dir: Path):
    features = read_csv(data_dir / 'features_weekly.csv')
    outcomes = read_csv(data_dir / 'project_outcome.csv')
    comments = read_csv(data_dir / 'comments.csv')
    return features, outcomes, comments


def with_model_sentiment(features: list[dict], comments: list[dict]) -> tuple[list[dict], dict]:
    """Copy the snapshots, replacing the stand-in sentiment features by the text model's."""
    predicted, report = score_comments(comments)
    new = sentiment_features(comments, predicted, features)
    rows = []
    for r in features:
        r = dict(r)
        r.update(new[(int(r['project_id']), int(r['week']))])
        rows.append(r)
    return rows, report


def threshold_for_false_alarm_rate(scores: np.ndarray, y: np.ndarray, target: float) -> float:
    """Score above which about `target` of the negative snapshots would be warned."""
    negatives = scores[y == 0]
    return float(np.quantile(negatives, 1.0 - target))


def run_one(preset_name: str, seed: int, projects: int | None, data_root: Path, regenerate: bool) -> tuple[list[dict], dict]:
    overrides = {'seed': seed}
    if projects:
        overrides['n_projects'] = projects
    cfg = preset(preset_name, **overrides)
    data_dir = data_root / f'{preset_name}-s{seed}'
    if regenerate or not (data_dir / 'features_weekly.csv').exists():
        generate(cfg, data_dir)

    features, outcomes, comments = load_run(data_dir)
    features, sentiment_report = with_model_sentiment(features, comments)

    split = {name: [r for r in features if r['split'] == name] for name in ('train', 'val', 'test')}
    outcome_split = {name: [o for o in outcomes if o['split'] == name] for name in ('train', 'val', 'test')}
    y = {name: labels(rows) for name, rows in split.items()}

    # Rule baselines: no training. The strict rule's false alarm rate on val is the target for the models.
    results = []
    target_far = None
    for name, rule in BASELINES.items():
        test_metrics = evaluate(split['test'], outcome_split['test'], rule)
        results.append({'preset': preset_name, 'seed': seed, 'signals': 'rules', 'model': name.split(' ')[0],
                        'roc_auc': None, 'pr_auc': None,
                        **{k: test_metrics[k] for k in NUMERIC if k in test_metrics}})
        if name == STRICT:
            target_far = evaluate(split['val'], outcome_split['val'], rule)['false_alarm_rate']

    for group, columns in SIGNAL_GROUPS.items():
        x = {name: matrix(rows, columns) for name, rows in split.items()}
        for kind in MODEL_KINDS:
            model = make_model(kind, seed).fit(x['train'], y['train'])
            score = {name: model.predict_proba(x[name])[:, 1] for name in ('val', 'test')}
            thr = threshold_for_false_alarm_rate(score['val'], y['val'], target_far)
            warned = [dict(r, _warn=bool(s > thr)) for r, s in zip(split['test'], score['test'])]
            m = evaluate(warned, outcome_split['test'], lambda row: row['_warn'])
            results.append({
                'preset': preset_name, 'seed': seed, 'signals': group, 'model': kind,
                'roc_auc': round(float(roc_auc_score(y['test'], score['test'])), 4),
                'pr_auc': round(float(average_precision_score(y['test'], score['test'])), 4),
                **{k: m[k] for k in NUMERIC if k in m},
            })
    info = {'preset': preset_name, 'seed': seed, 'sentiment': sentiment_report,
            'target_false_alarm_rate': target_far,
            'test_positive_share': round(float(y['test'].mean()), 4)}
    return results, info


def summarise(rows: list[dict]) -> list[dict]:
    """Average over seeds. Keeps the standard deviation of the two AUCs."""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r['preset'], r['signals'], r['model']), []).append(r)
    out = []
    for (pset, signals, model), items in groups.items():
        row = {'preset': pset, 'signals': signals, 'model': model, 'seeds': len(items)}
        for k in NUMERIC:
            vals = [i[k] for i in items if i.get(k) is not None]
            row[k] = round(statistics.mean(vals), 3) if vals else None
            if k in ('roc_auc', 'pr_auc'):
                row[k + '_sd'] = round(statistics.pstdev(vals), 3) if len(vals) > 1 else None
        out.append(row)
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys())
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def markdown(summary: list[dict], infos: list[dict], seeds: list[int], projects: int | None) -> str:
    def fmt(v):
        return '-' if v is None else f'{v:.3f}' if isinstance(v, float) else str(v)

    lines = ['# Phase 2 results: which signals predict trouble within 4 weeks (RQ1)', '',
             f'Test split only. Mean over seeds {seeds}. Projects per run: {projects or 1500}.',
             'Model thresholds are set on val so that false alarm rate matches the strict rule. '
             'Precision, recall, caught and lead time are at that operating point. AUCs need no threshold.', '']
    for pset in dict.fromkeys(r['preset'] for r in summary):
        lines += [f'## {pset}', '',
                  '| signals | model | ROC-AUC | PR-AUC | precision | recall | false alarm | projects caught | lead (weeks) |',
                  '|---|---|---|---|---|---|---|---|---|']
        for r in (r for r in summary if r['preset'] == pset):
            auc = lambda k: fmt(r[k]) if r[k] is None or r.get(k + '_sd') is None else f"{r[k]:.3f} ± {r[k + '_sd']:.3f}"
            lines.append(f"| {r['signals']} | {r['model']} | {auc('roc_auc')} | {auc('pr_auc')} | {fmt(r['precision'])} | "
                         f"{fmt(r['recall'])} | {fmt(r['false_alarm_rate'])} | {fmt(r['projects_caught'])} | {fmt(r['mean_lead_weeks'])} |")
        lines.append('')
    lines += ['## Sentiment model quality (correlation with the true tone of the comment)', '',
              '| preset | seed | model train* | model val | model test | stand-in test |', '|---|---|---|---|---|---|']
    for i in infos:
        s = i['sentiment']
        lines.append(f"| {i['preset']} | {i['seed']} | {s['train']['model_corr']} | {s['val']['model_corr']} | "
                     f"{s['test']['model_corr']} | {s['test']['standin_corr']} |")
    lines += ['', '*train scores are cross-fitted by project.', '',
              'Reading notes: the data is synthetic and comment text is generated from templates by tone, so these '
              'numbers show how much each signal group can add when the signal is present, not how well it would do on '
              'real MyPrism data. Compare groups within a preset; compare presets to see how results move when the '
              'signal gets weaker (hard) or the generator changes (alt_generator).', '']
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog='python -m generator.study.experiment', description=__doc__)
    ap.add_argument('--presets', nargs='+', default=['easy', 'default', 'hard', 'alt_generator'])
    ap.add_argument('--seeds', nargs='+', type=int, default=[42, 43, 44])
    ap.add_argument('--projects', type=int, default=None, help='projects per run (default 1500)')
    ap.add_argument('--data-root', type=Path, default=Path('data/study'))
    ap.add_argument('--out', type=Path, default=Path('docs/results'))
    ap.add_argument('--regenerate', action='store_true')
    args = ap.parse_args(argv)

    runs, infos = [], []
    for pset in args.presets:
        for seed in args.seeds:
            print(f'running {pset} seed {seed} ...', flush=True)
            rows, info = run_one(pset, seed, args.projects, args.data_root, args.regenerate)
            runs += rows
            infos.append(info)

    summary = summarise(runs)
    write_csv(args.out / 'phase2_runs.csv', runs)
    write_csv(args.out / 'phase2_summary.csv', summary)
    (args.out / 'phase2_results.md').write_text(markdown(summary, infos, args.seeds, args.projects), encoding='utf-8')
    (args.out / 'phase2_info.json').write_text(json.dumps(infos, indent=2), encoding='utf-8')
    print(f'wrote {args.out}/phase2_results.md')


if __name__ == '__main__':
    main()
