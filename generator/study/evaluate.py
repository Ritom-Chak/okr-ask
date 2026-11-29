"""Rule baseline and the metrics every later model is judged by.

python -m generator.study.evaluate --data data/study --split val

A warning is a yes/no per snapshot. Metrics:
- precision, recall, false alarm rate: counted over snapshots
- projects caught: share of projects that went wrong and got at least one warning
  in the 4 weeks before trouble started
- mean lead weeks: how early the first warning in that window came
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Callable

from .defs import HORIZON_WEEKS


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


def rule_any_overdue_or_pending(row: dict) -> bool:
    """Baseline: warn if anything is overdue or an approval is waiting."""
    return (
        int(row['overdue_milestones']) > 0
        or int(row['overdue_deliverables']) > 0
        or int(row['overdue_actions']) > 0
        or int(row['pending_approvals']) > 0
    )


def rule_strict(row: dict) -> bool:
    """Baseline: warn on an overdue milestone or deliverable, or an approval waiting over 7 days."""
    return (
        int(row['overdue_milestones']) > 0
        or int(row['overdue_deliverables']) > 0
        or int(row['oldest_pending_approval_days']) > 7
    )


BASELINES = {
    'rule_any (any overdue item or pending approval)': rule_any_overdue_or_pending,
    'rule_strict (overdue milestone or deliverable, or approval over 7 days)': rule_strict,
}


def evaluate(features: list[dict], outcomes: list[dict], warn: Callable[[dict], bool]) -> dict:
    """Score a warning function on the given snapshots and project outcomes."""
    tp = fp = fn = tn = 0
    first_warning: dict[int, int] = {}
    for row in features:
        warned = warn(row)
        positive = int(row['y_4w']) == 1
        if warned and positive:
            tp += 1
            pid = int(row['project_id'])
            first_warning[pid] = min(first_warning.get(pid, 10 ** 6), int(row['week']))
        elif warned:
            fp += 1
        elif positive:
            fn += 1
        else:
            tn += 1

    trouble_week = {
        int(o['project_id']): int(o['trouble_start_week'])
        for o in outcomes if o['went_wrong'] == '1' and o['trouble_start_week'] != ''
    }
    in_scope = {int(r['project_id']) for r in features}
    wrong = [p for p in trouble_week if p in in_scope]
    caught = [p for p in wrong if p in first_warning]
    leads = [trouble_week[p] - first_warning[p] for p in caught]

    def ratio(a, b):
        return round(a / b, 3) if b else None

    return {
        'snapshots': len(features),
        'precision': ratio(tp, tp + fp),
        'recall': ratio(tp, tp + fn),
        'false_alarm_rate': ratio(fp, fp + tn),
        'projects_went_wrong': len(wrong),
        'projects_caught': ratio(len(caught), len(wrong)),
        'mean_lead_weeks': round(sum(leads) / len(leads), 2) if leads else None,
        'horizon_weeks': HORIZON_WEEKS,
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog='python -m generator.study.evaluate', description=__doc__)
    ap.add_argument('--data', type=Path, default=Path('data/study'))
    ap.add_argument('--split', default='val', choices=['train', 'val', 'test'])
    args = ap.parse_args(argv)

    features = [r for r in read_csv(args.data / 'features_weekly.csv') if r['split'] == args.split]
    outcomes = [o for o in read_csv(args.data / 'project_outcome.csv') if o['split'] == args.split]
    print(f'Rule baselines on the {args.split} split (preliminary):')
    for name, rule in BASELINES.items():
        print(f'\n{name}')
        for key, value in evaluate(features, outcomes, rule).items():
            print(f'  {key:22s}{value}')


if __name__ == '__main__':
    main()
