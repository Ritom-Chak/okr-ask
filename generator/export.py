"""Writes the ground-truth files used for evaluation (not loaded into MySQL)."""

from __future__ import annotations

import csv
from pathlib import Path

from .model import Dataset


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def export_ground_truth(ds: Dataset, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        'project_scenarios.csv': ds.project_scenarios,
        'health_timeline.csv': ds.health_timeline,
        'comment_truth.csv': ds.comment_truth,
    }
    written = []
    for name, rows in files.items():
        write_csv(out_dir / name, rows)
        written.append(out_dir / name)
    return written
