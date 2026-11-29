"""Writes the study files and runs the command line.

python -m generator.study [--preset default] [--projects 1500] [--seed 42] [--out data/study]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from pathlib import Path

from .defs import CAUSES, FEATURES, PRESETS, StudyConfig, preset
from .simulate import ProjectSim, simulate_project, snapshots


def assign_splits(cfg: StudyConfig) -> dict[int, str]:
    """Train, validation and test by PROJECT, so a project never appears in two splits."""
    rng = random.Random(f'{cfg.seed}-split')
    splits = {}
    for pid in range(1, cfg.n_projects + 1):
        u = rng.random()
        splits[pid] = 'train' if u < 0.6 else 'val' if u < 0.8 else 'test'
    return splits


def build_hierarchy(cfg: StudyConfig) -> list[dict]:
    """Project to initiative to key result to objective (used for the roll-up study)."""
    rng = random.Random(f'{cfg.seed}-hierarchy')
    n_init = max(1, math.ceil(cfg.n_projects / 3.5))
    n_kr = max(1, math.ceil(n_init / 2))
    n_obj = max(1, math.ceil(n_kr / 3.5))
    rows = []
    for pid in range(1, cfg.n_projects + 1):
        init = rng.randrange(n_init)
        kr = init % n_kr
        rows.append({
            'project_id': pid,
            'initiative_id': init + 1,
            'key_result_id': kr + 1,
            'objective_id': kr % n_obj + 1,
        })
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def latent_row(sim: ProjectSim) -> dict:
    row = {'project_id': sim.project_id}
    for name in CAUSES:
        cause = sim.causes.get(name)
        row[f'{name}_strength'] = round(cause.strength, 3) if cause else 0
        row[f'{name}_onset_week'] = cause.onset_week if cause else ''
        row[f'{name}_recover_week'] = cause.recover_week if cause and cause.recover_week is not None else ''
    return row


def outcome_row(sim: ProjectSim, split: str) -> dict:
    return {
        'project_id': sim.project_id,
        'start_date': sim.start.isoformat(),
        'duration_weeks': sim.duration_weeks,
        'team_size': sim.team_size,
        'planned_end_date': sim.planned_end.isoformat(),
        'final_end_date': sim.final_end.isoformat(),
        'planned_budget': sim.planned_budget,
        'final_spend': sim.final_spend,
        'went_wrong': int(sim.went_wrong),
        'late': int(sim.late),
        'over_budget': int(sim.over_budget),
        'surprise': int(sim.surprise),
        'trouble_start_week': '' if sim.trouble_week is None else sim.trouble_week,
        'trouble_start_date': '' if sim.trouble_date is None else sim.trouble_date.isoformat(),
        'split': split,
    }


def generate(cfg: StudyConfig, out_dir: Path) -> dict:
    """Simulate every project and write all study files. Returns a summary built from the data."""
    out_dir.mkdir(parents=True, exist_ok=True)
    splits = assign_splits(cfg)
    latent, outcomes, features, comments = [], [], [], []
    for pid in range(1, cfg.n_projects + 1):
        sim = simulate_project(cfg, pid)
        latent.append(latent_row(sim))
        outcomes.append(outcome_row(sim, splits[pid]))
        for row in snapshots(sim):
            row['split'] = splits[pid]
            features.append(row)
        for c in sim.comments:
            comments.append({
                'project_id': pid, 'week': c.week, 'created_date': c.created.isoformat(),
                'message': c.message, 'topic': c.topic,
                'intended_score': c.intended, 'observed_score': c.observed, 'split': splits[pid],
            })

    write_csv(out_dir / 'project_latent.csv', latent)      # analysis only, never a feature
    write_csv(out_dir / 'project_outcome.csv', outcomes)
    write_csv(out_dir / 'features_weekly.csv', features)
    write_csv(out_dir / 'comments.csv', comments)
    write_csv(out_dir / 'hierarchy.csv', build_hierarchy(cfg))

    n_wrong = sum(o['went_wrong'] for o in outcomes)
    summary = {
        'config': {k: (list(v) if isinstance(v, tuple) else str(v) if hasattr(v, 'isoformat') else v)
                   for k, v in cfg.__dict__.items()},
        'projects': len(outcomes),
        'went_wrong': n_wrong,
        'went_wrong_share': round(n_wrong / len(outcomes), 3),
        'snapshots': len(features),
        'positive_snapshots': sum(r['y_4w'] for r in features),
        'comments': len(comments),
        'features': list(FEATURES),
    }
    (out_dir / 'run_info.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    return summary


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog='python -m generator.study', description=__doc__)
    ap.add_argument('--preset', default='default', choices=sorted(PRESETS))
    ap.add_argument('--projects', type=int, default=None)
    ap.add_argument('--seed', type=int, default=None)
    ap.add_argument('--out', type=Path, default=Path('data/study'))
    args = ap.parse_args(argv)

    overrides = {}
    if args.projects is not None:
        overrides['n_projects'] = args.projects
    if args.seed is not None:
        overrides['seed'] = args.seed
    cfg = preset(args.preset, **overrides)
    summary = generate(cfg, args.out)
    for key in ('projects', 'went_wrong', 'went_wrong_share', 'snapshots', 'positive_snapshots', 'comments'):
        print(f'{key:20s}{summary[key]}')
    print('wrote files to', args.out)


if __name__ == '__main__':
    main()
