"""python -m risk [--as-of YYYY-MM-DD] [--out DIR]   (reads the database named in .env)"""
import argparse

from . import ROOT
from .db import make_engine
from .pipeline import run, save, summary_markdown


def main():
    ap = argparse.ArgumentParser(description='Run Phases 1-3 and today\'s scoring on the database.')
    ap.add_argument('--as-of', help='treat this date as today (default: today, or AS_OF_DATE)')
    ap.add_argument('--out', default=str(ROOT / 'data' / 'risk-runs' / 'latest'), help='where to write the CSV files and summary')
    args = ap.parse_args()
    res = run(make_engine(), args.as_of)
    out = save(res, args.out)
    print(summary_markdown(res)); print(f'Files written to {out}')


if __name__ == '__main__':
    main()
