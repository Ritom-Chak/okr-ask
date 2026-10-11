"""Command line: python -m generator [--load] [--truncate] [--seed N] ..."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from .build import build
from .config import GenConfig
from .export import export_ground_truth


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog='python -m generator', description=__doc__)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--users', type=int, default=800)
    ap.add_argument('--projects', type=int, default=100)
    ap.add_argument('--as-of', type=date.fromisoformat, default=GenConfig.as_of,
                    help='"today" inside the fictional org (YYYY-MM-DD)')
    ap.add_argument('--out', type=Path, default=Path('data/generated'),
                    help='folder for the ground-truth CSV files')
    ap.add_argument('--load', action='store_true', help='insert into MySQL (reads .env)')
    ap.add_argument('--truncate', action='store_true',
                    help='with --load: empty the tables first (deletes existing rows)')
    args = ap.parse_args(argv)

    cfg = GenConfig(seed=args.seed, n_users=args.users, n_projects=args.projects, as_of=args.as_of)
    ds = build(cfg)

    for name, n in ds.summary().items():
        print(f'{name:36s}{n:>7d}')
    for path in export_ground_truth(ds, args.out):
        print('wrote', path)

    if args.load:
        from .load import database_url, load

        loaded = load(ds, database_url(), truncate=args.truncate)
        print(f'loaded {sum(loaded.values())} rows into MySQL')
    else:
        print('Dry run: nothing written to MySQL. Add --load to insert.')


if __name__ == '__main__':
    main()
